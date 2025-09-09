#!/usr/bin/env python3
"""
GitHub User Activity Analyzer

Analyzes commit frequency and line changes over time for a GitHub user across all their repositories.
Uses the gh CLI tool to fetch repository data and git to analyze line changes.

Usage:
    python3 user_activity_analyzer.py --user USERNAME [--include-repos REPO1 REPO2 ...] [--from DATE] [--to DATE]
    
Examples:
    python3 user_activity_analyzer.py --user octocat
    python3 user_activity_analyzer.py --user octocat --from 2025-06-01 --to 2025-09-01
    python3 user_activity_analyzer.py --user awead --include-repos awead/stuff otherorg/morestuff 
    python3 user_activity_analyzer.py --user octocat --months 6  # Legacy support
"""

import argparse
import subprocess
import sys
import json
import tempfile
import os
from datetime import datetime, timedelta
from collections import defaultdict
import concurrent.futures
from threading import Lock

class UserActivityAnalyzer:
    def __init__(self, username, hostname=None):
        self.username = username
        self.hostname = hostname or "github.com"
        self.repos = []
        self.lock = Lock()
        self.combined_data = defaultdict(lambda: {'commits': 0, 'added': 0, 'deleted': 0})
        self.user_info = None
        
    def run_command(self, cmd, shell=False):
        """Run a command and return its output"""
        try:
            if shell:
                result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
            else:
                result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            return result.stdout.strip()
        except subprocess.CalledProcessError as e:
            # Don't exit on individual repo failures - some repos might be inaccessible
            return None

    def fetch_user_info(self):
        """Fetch user profile information"""
        try:
            cmd = ['gh', 'api', f'users/{self.username}', '--hostname', self.hostname, 
                   '--jq', '{login: .login, name: .name, email: .email}']
            output = self.run_command(cmd)
            if output:
                import json
                self.user_info = json.loads(output)
                print(f"User profile: {self.user_info['name']} ({self.user_info['login']}) - {self.user_info.get('email', 'no email')}")
        except Exception as e:
            print(f"Warning: Could not fetch user profile info: {e}")

    def fetch_user_repos(self):
        """Fetch all repositories for the user using gh CLI"""
        print(f"Fetching repositories for user: {self.username} on {self.hostname}")
        
        # Fetch user profile info for better commit matching
        self.fetch_user_info()
        
        all_repos = []
        
        try:
            # 1. Get repositories owned by the user
            print("  Fetching owned repositories...")
            cmd = ['gh', 'api', f'users/{self.username}/repos', '--paginate', 
                   '--hostname', self.hostname,
                   '--jq', '.[] | select(.fork == false) | {name: .name, full_name: .full_name, clone_url: .clone_url, type: "owned"}']
            output = self.run_command(cmd)
            
            if output:
                for line in output.split('\n'):
                    if line.strip():
                        try:
                            repo_data = json.loads(line)
                            all_repos.append(repo_data)
                        except json.JSONDecodeError:
                            continue
            
            print(f"  Found {len(all_repos)} owned repositories")
            
            # 2. Search for repositories where user has commits (using GitHub search API)
            print("  Searching for repositories with contributions...")
            try:
                # GitHub search for commits by this user
                search_cmd = ['gh', 'api', 'search/commits', '--paginate',
                             '--hostname', self.hostname,
                             '-f', f'q=author:{self.username}',
                             '--jq', '.items[].repository | select(.fork == false) | {name: .name, full_name: .full_name, clone_url: .clone_url, type: "contributed"}']
                search_output = self.run_command(search_cmd)
                
                contributed_repos = []
                if search_output:
                    for line in search_output.split('\n'):
                        if line.strip():
                            try:
                                repo_data = json.loads(line)
                                # Check if we already have this repo from owned repos
                                if not any(r['full_name'] == repo_data['full_name'] for r in all_repos):
                                    contributed_repos.append(repo_data)
                            except json.JSONDecodeError:
                                continue
                
                print(f"  Found {len(contributed_repos)} additional repositories with contributions")
                all_repos.extend(contributed_repos)
                
            except Exception as e:
                print(f"  Warning: Could not search for contributed repositories: {e}")
                print("  Continuing with owned repositories only...")
            
            # 3. Try alternative approach: look for common organization repos if user is in orgs
            print("  Checking organization repositories...")
            try:
                orgs_cmd = ['gh', 'api', f'users/{self.username}/orgs', '--hostname', self.hostname, '--jq', '.[].login']
                orgs_output = self.run_command(orgs_cmd)
                
                if orgs_output:
                    for org in orgs_output.split('\n'):
                        if org.strip():
                            try:
                                org_repos_cmd = ['gh', 'api', f'orgs/{org.strip()}/repos', '--paginate',
                                               '--hostname', self.hostname,
                                               '--jq', '.[] | select(.fork == false) | {name: .name, full_name: .full_name, clone_url: .clone_url, type: "org"}']
                                org_output = self.run_command(org_repos_cmd)
                                
                                if org_output:
                                    org_repos_count = 0
                                    for line in org_output.split('\n'):
                                        if line.strip():
                                            try:
                                                repo_data = json.loads(line)
                                                # Check if we already have this repo
                                                if not any(r['full_name'] == repo_data['full_name'] for r in all_repos):
                                                    all_repos.append(repo_data)
                                                    org_repos_count += 1
                                            except json.JSONDecodeError:
                                                continue
                                    
                                    if org_repos_count > 0:
                                        print(f"  Found {org_repos_count} repositories from organization {org.strip()}")
                                        
                            except Exception as e:
                                print(f"  Warning: Could not fetch repos from org {org.strip()}: {e}")
                
            except Exception as e:
                print(f"  Warning: Could not fetch user organizations: {e}")
            
            print(f"Found {len(all_repos)} total repositories to analyze")
            return all_repos
            
        except Exception as e:
            print(f"Error fetching repositories for {self.username}: {e}")
            return []

    def analyze_repo_locally(self, repo_info, from_date, to_date, temp_dir):
        """Analyze a single repository by cloning it locally"""
        repo_name = repo_info['name']
        full_name = repo_info['full_name']
        clone_url = repo_info['clone_url']
        
        repo_type = repo_info.get('type', 'unknown')
        print(f"  Analyzing {full_name} ({repo_type})...")
        
        repo_path = os.path.join(temp_dir, repo_name)
        monthly_data = defaultdict(lambda: {'commits': 0, 'added': 0, 'deleted': 0})
        
        try:
            # Clone the repository
            clone_cmd = f'git clone --depth=1000 "{clone_url}" "{repo_path}" 2>/dev/null'
            result = self.run_command(clone_cmd, shell=True)
            
            if result is None:
                print(f"    Skipped {full_name} (clone failed)")
                return monthly_data
            
            # Change to repo directory and analyze
            original_dir = os.getcwd()
            os.chdir(repo_path)
            
            try:
                # Build author search patterns - try username, display name, and email
                author_patterns = [self.username]
                if self.user_info:
                    if self.user_info.get('name') and self.user_info['name'] != self.username:
                        author_patterns.append(self.user_info['name'])
                    if self.user_info.get('email'):
                        author_patterns.append(self.user_info['email'])
                
                # Try each author pattern until we find commits
                output = None
                for pattern in author_patterns:
                    git_cmd = f'git log --author="{pattern}" --since="{from_date}" --until="{to_date}" --numstat --pretty=format:"COMMIT:%H|%ad|%s|%an" --date=iso'
                    output = self.run_command(git_cmd, shell=True)
                    if output and output.strip():
                        break
                
                if not output:
                    return monthly_data
                
                # Parse the commit data
                current_month = None
                current_added = 0
                current_deleted = 0
                
                for line in output.split('\n'):
                    line = line.strip()
                    if line.startswith('COMMIT:'):
                        # Save previous commit data
                        if current_month:
                            monthly_data[current_month]['commits'] += 1
                            monthly_data[current_month]['added'] += current_added
                            monthly_data[current_month]['deleted'] += current_deleted
                        
                        # Parse new commit
                        parts = line.split('|')
                        if len(parts) >= 2:
                            date_str = parts[1]
                            current_month = date_str[:7]  # YYYY-MM
                            current_added = 0
                            current_deleted = 0
                        
                    elif line and not line.startswith('COMMIT:'):
                        # Parse line changes
                        parts = line.split('\t')
                        if len(parts) >= 2:
                            try:
                                added = int(parts[0]) if parts[0] != '-' else 0
                                deleted = int(parts[1]) if parts[1] != '-' else 0
                                current_added += added
                                current_deleted += deleted
                            except ValueError:
                                continue
                
                # Save last commit data
                if current_month:
                    monthly_data[current_month]['commits'] += 1
                    monthly_data[current_month]['added'] += current_added
                    monthly_data[current_month]['deleted'] += current_deleted
                
                commit_count = sum(data['commits'] for data in monthly_data.values())
                if commit_count > 0:
                    print(f"    Found {commit_count} commits in {full_name}")
                
            finally:
                os.chdir(original_dir)
                
        except Exception as e:
            print(f"    Error analyzing {full_name}: {e}")
        
        return dict(monthly_data)

    def combine_repo_data(self, repo_data):
        """Combine data from a single repo into the overall dataset"""
        with self.lock:
            for month, data in repo_data.items():
                self.combined_data[month]['commits'] += data['commits']
                self.combined_data[month]['added'] += data['added']
                self.combined_data[month]['deleted'] += data['deleted']

    def add_specific_repos(self, include_repos):
        """Add specific repositories to the analysis list"""
        if not include_repos:
            return []
        
        additional_repos = []
        print(f"  Adding {len(include_repos)} specified repositories...")
        
        for repo_spec in include_repos:
            if '/' not in repo_spec:
                print(f"    Warning: Invalid repository format '{repo_spec}', expected 'owner/repo'")
                continue
                
            try:
                # Get repository info
                cmd = ['gh', 'api', f'repos/{repo_spec}', '--hostname', self.hostname,
                       '--jq', '{name: .name, full_name: .full_name, clone_url: .clone_url, type: "specified"}']
                output = self.run_command(cmd)
                
                if output:
                    repo_data = json.loads(output)
                    additional_repos.append(repo_data)
                    print(f"    Added {repo_spec}")
                else:
                    print(f"    Warning: Could not access repository {repo_spec}")
                    
            except Exception as e:
                print(f"    Warning: Error fetching {repo_spec}: {e}")
        
        return additional_repos

    def analyze_user_activity(self, from_date, to_date, include_repos=None):
        """Analyze activity across all user repositories"""
        # Fetch user repositories
        repos = self.fetch_user_repos()
        
        # Add any specifically requested repositories
        if include_repos:
            additional_repos = self.add_specific_repos(include_repos)
            # Remove duplicates
            for additional_repo in additional_repos:
                if not any(r['full_name'] == additional_repo['full_name'] for r in repos):
                    repos.append(additional_repo)
        
        if not repos:
            return {}
        
        # Create temporary directory for cloning repos
        with tempfile.TemporaryDirectory() as temp_dir:
            print(f"\nAnalyzing {len(repos)} repositories...")
            
            # Use threading to analyze repositories in parallel (but limit concurrent clones)
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                futures = []
                for repo_info in repos:
                    future = executor.submit(self.analyze_repo_locally, repo_info, from_date, to_date, temp_dir)
                    futures.append(future)
                
                # Collect results as they complete
                for future in concurrent.futures.as_completed(futures):
                    try:
                        repo_data = future.result()
                        self.combine_repo_data(repo_data)
                    except Exception as e:
                        print(f"    Error processing repository: {e}")
        
        return dict(self.combined_data)

def calculate_trends(monthly_data):
    """Calculate growth rates and acceleration metrics"""
    sorted_months = sorted(monthly_data.keys())
    
    if len(sorted_months) < 2:
        print("Not enough data to calculate trends (need at least 2 months)")
        return
    
    print("\n" + "="*60)
    print("MONTHLY BREAKDOWN")
    print("="*60)
    
    for month in sorted_months:
        data = monthly_data[month]
        total_changes = data['added'] + data['deleted']
        print(f"{month}: {data['commits']:3d} commits, {total_changes:8,} line changes "
              f"(+{data['added']:,} -{data['deleted']:,})")
    
    print("\n" + "="*60)
    print("GROWTH ANALYSIS")
    print("="*60)
    
    # Calculate month-to-month growth
    for i in range(1, len(sorted_months)):
        prev_month = sorted_months[i-1]
        curr_month = sorted_months[i]
        
        prev_data = monthly_data[prev_month]
        curr_data = monthly_data[curr_month]
        
        # Commit growth
        commit_growth = 0
        if prev_data['commits'] > 0:
            commit_growth = ((curr_data['commits'] - prev_data['commits']) / prev_data['commits']) * 100
        
        # Line change growth
        prev_total = prev_data['added'] + prev_data['deleted']
        curr_total = curr_data['added'] + curr_data['deleted']
        line_growth = 0
        if prev_total > 0:
            line_growth = ((curr_total - prev_total) / prev_total) * 100
        
        print(f"\n{curr_month} vs {prev_month}:")
        print(f"  Commits: {curr_data['commits']:3d} vs {prev_data['commits']:3d} ({commit_growth:+7.1f}%)")
        print(f"  Lines:   {curr_total:,} vs {prev_total:,} ({line_growth:+7.1f}%)")
        
        if commit_growth > 100:
            acceleration_factor = curr_data['commits'] / max(prev_data['commits'], 1)
            print(f"  🚀 COMMIT ACCELERATION: {acceleration_factor:.1f}x increase")
        
        if line_growth > 100:
            acceleration_factor = curr_total / max(prev_total, 1)
            print(f"  📈 LINE CHANGE ACCELERATION: {acceleration_factor:.0f}x increase")

def analyze_peak_activity(monthly_data, username):
    """Analyze peak activity periods"""
    if not monthly_data:
        return
        
    sorted_months = sorted(monthly_data.keys())
    
    # Find peak months
    max_commits = max(data['commits'] for data in monthly_data.values())
    max_lines = max(data['added'] + data['deleted'] for data in monthly_data.values())
    
    peak_commit_months = [month for month, data in monthly_data.items() if data['commits'] == max_commits]
    peak_line_months = [month for month, data in monthly_data.items() 
                       if data['added'] + data['deleted'] == max_lines]
    
    print("\n" + "="*60)
    print("PEAK ACTIVITY ANALYSIS")
    print("="*60)
    
    print(f"Peak commit activity: {max_commits} commits in {', '.join(peak_commit_months)}")
    print(f"Peak line changes: {max_lines:,} lines in {', '.join(peak_line_months)}")
    
    # Calculate overall trend
    if len(sorted_months) >= 3:
        first_month = monthly_data[sorted_months[0]]
        last_month = monthly_data[sorted_months[-1]]
        
        first_total = first_month['added'] + first_month['deleted']
        last_total = last_month['added'] + last_month['deleted']
        
        print(f"\nOverall trend for @{username} ({sorted_months[0]} → {sorted_months[-1]}):")
        if last_month['commits'] > first_month['commits']:
            print("📈 Commit activity increased")
        elif last_month['commits'] < first_month['commits']:
            print("📉 Commit activity decreased")
        else:
            print("➡️  Commit activity stable")
            
        if last_total > first_total:
            print("📈 Line change activity increased")
        elif last_total < first_total:
            print("📉 Line change activity decreased")
        else:
            print("➡️  Line change activity stable")

def main():
    parser = argparse.ArgumentParser(description='Analyze GitHub user activity across all repositories')
    
    # Required user argument
    parser.add_argument('--user', type=str, required=True,
                       help='GitHub username to analyze')
    
    # GitHub server hostname
    parser.add_argument('--hostname', type=str, default='github.com',
                       help='GitHub server hostname (default: github.com)')
    
    # Additional repositories to check
    parser.add_argument('--include-repos', type=str, nargs='*',
                       help='Additional repositories to check (format: owner/repo owner/repo2 ...)')
    
    # Date range arguments
    parser.add_argument('--from', dest='from_date', type=str,
                       help='Start date in ISO 8601 format (YYYY-MM-DD)')
    parser.add_argument('--to', dest='to_date', type=str,
                       help='End date in ISO 8601 format (YYYY-MM-DD)')
    
    # Legacy months argument (for backwards compatibility)
    parser.add_argument('--months', type=int, 
                       help='Number of months to analyze (legacy option)')
    
    args = parser.parse_args()
    
    # Validate arguments
    if args.months is not None and (args.from_date is not None or args.to_date is not None):
        print("Error: Cannot use --months with --from/--to date arguments")
        sys.exit(1)
    
    if args.months is not None and args.months < 1:
        print("Error: months must be >= 1")
        sys.exit(1)
    
    # Set defaults for date range
    if args.months is not None:
        # Legacy support for months parameter
        start_date = datetime.now() - timedelta(days=args.months * 30)
        args.from_date = start_date.strftime("%Y-%m-%d")
        args.to_date = datetime.now().strftime("%Y-%m-%d")
        time_desc = f"{args.months} months"
    else:
        if args.to_date is None:
            args.to_date = datetime.now().strftime("%Y-%m-%d")
        
        if args.from_date is None:
            # Default to 1 month ago
            to_dt = datetime.fromisoformat(args.to_date)
            from_dt = to_dt - timedelta(days=30)  # Approximate 1 month
            args.from_date = from_dt.strftime("%Y-%m-%d")
        
        # Calculate time span description
        from_dt = datetime.fromisoformat(args.from_date)
        to_dt = datetime.fromisoformat(args.to_date)
        days_diff = (to_dt - from_dt).days
        if days_diff < 60:
            time_desc = f"{days_diff} days"
        else:
            months_approx = days_diff / 30
            time_desc = f"{months_approx:.1f} months"
    
    # Validate date formats
    def validate_date(date_str, param_name):
        try:
            datetime.fromisoformat(date_str)
        except ValueError:
            print(f"Error: {param_name} must be in ISO 8601 format (YYYY-MM-DD)")
            sys.exit(1)
    
    validate_date(args.from_date, "--from")
    validate_date(args.to_date, "--to")
    
    # Check date order
    if args.from_date > args.to_date:
        print(f"Error: --from date ({args.from_date}) must be before --to date ({args.to_date})")
        sys.exit(1)
    
    # Check if gh CLI is available
    try:
        subprocess.run(['gh', '--version'], capture_output=True, check=True)
    except:
        print("Error: gh CLI is not installed or not in PATH")
        print("Please install GitHub CLI: https://cli.github.com/")
        sys.exit(1)
    
    # Check if git is available
    try:
        subprocess.run(['git', '--version'], capture_output=True, check=True)
    except:
        print("Error: git is not installed or not in PATH")
        sys.exit(1)
    
    try:
        print(f"Analyzing GitHub user activity for @{args.user} on {args.hostname}")
        print(f"Date range: {args.from_date} to {args.to_date} ({time_desc})")
        
        # Create analyzer and run analysis
        analyzer = UserActivityAnalyzer(args.user, args.hostname)
        monthly_data = analyzer.analyze_user_activity(args.from_date, args.to_date, args.include_repos)
        
        if not monthly_data:
            print(f"\nNo commit data found for user @{args.user} in the specified time period.")
            return
        
        calculate_trends(monthly_data)
        analyze_peak_activity(monthly_data, args.user)
        
        print(f"\n{'='*60}")
        print("SUMMARY")
        print("="*60)
        total_commits = sum(data['commits'] for data in monthly_data.values())
        total_changes = sum(data['added'] + data['deleted'] for data in monthly_data.values())
        print(f"Total commits by @{args.user} in {time_desc}: {total_commits}")
        print(f"Total line changes: {total_changes:,}")
        if len(monthly_data) > 0:
            print(f"Average commits per month: {total_commits / len(monthly_data):.1f}")
            print(f"Average line changes per month: {total_changes / len(monthly_data):,.0f}")
        
    except KeyboardInterrupt:
        print("\n\nAnalysis interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"Error analyzing user activity: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
