#!/usr/bin/env python3
"""
GitHub Repository Activity Analyzer

Analyzes commit frequency and line changes over time for any GitHub repository.
Uses the gh CLI tool to fetch commit data and git to analyze line changes.

Usage:
    python3 repo_activity_analyzer.py [--months N] [--repo owner/repo]
    
Examples:
    python3 repo_activity_analyzer.py --months 3
    python3 repo_activity_analyzer.py --months 6 --repo microsoft/vscode
"""

import argparse
import subprocess
import sys
import json
import re
from datetime import datetime, timedelta
from collections import defaultdict
import tempfile
import os

def run_command(cmd, shell=False):
    """Run a command and return its output"""
    try:
        if shell:
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, check=True)
        else:
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        print(f"Error running command: {' '.join(cmd) if not shell else cmd}")
        print(f"Error: {e.stderr}")
        sys.exit(1)

def get_repo_info():
    """Get current repository owner/name from gh CLI"""
    try:
        output = run_command(['gh', 'repo', 'view', '--json', 'owner,name'])
        data = json.loads(output)
        return f"{data['owner']['login']}/{data['name']}"
    except:
        print("Could not determine repository. Make sure you're in a git repo with gh CLI configured.")
        sys.exit(1)

def analyze_commits_and_changes(from_date=None, to_date=None, months=None, repo=None):
    """Analyze commits and line changes over the specified time period"""
    
    if months is not None:
        # Legacy support for months parameter
        start_date = datetime.now() - timedelta(days=months * 30)
        since_date = start_date.strftime("%Y-%m-%d")
        until_date = datetime.now().strftime("%Y-%m-%d")
        print(f"Analyzing repository activity for the last {months} months (since {since_date})")
    else:
        # Use from_date and to_date
        since_date = from_date
        until_date = to_date
        
        # Calculate time span for display
        from_dt = datetime.fromisoformat(from_date)
        to_dt = datetime.fromisoformat(to_date)
        days_diff = (to_dt - from_dt).days
        
        print(f"Analyzing repository activity from {from_date} to {to_date} ({days_diff} days)")
    
    if repo:
        print(f"Repository: {repo}")
    else:
        repo = get_repo_info()
        print(f"Repository: {repo}")
    
    # Get commit data with line statistics using git
    print("\nFetching commit data...")
    
    # Create temporary file for commit statistics
    with tempfile.NamedTemporaryFile(mode='w+', suffix='.txt', delete=False) as temp_file:
        temp_filename = temp_file.name
    
    try:
        # Get commits with numstat (line changes) using date range
        git_cmd = f'git log --since="{since_date}" --until="{until_date}" --numstat --pretty=format:"COMMIT:%H|%ad|%s|%an" --date=iso'
        output = run_command(git_cmd, shell=True)
        
        with open(temp_filename, 'w') as f:
            f.write(output)
        
        # Parse the data
        monthly_data = defaultdict(lambda: {'commits': 0, 'added': 0, 'deleted': 0})
        current_month = None
        current_added = 0
        current_deleted = 0
        
        with open(temp_filename, 'r') as f:
            for line in f:
                line = line.strip()
                if line.startswith('COMMIT:'):
                    # Save previous commit data
                    if current_month:
                        monthly_data[current_month]['commits'] += 1
                        monthly_data[current_month]['added'] += current_added
                        monthly_data[current_month]['deleted'] += current_deleted
                    
                    # Parse new commit
                    parts = line.split('|')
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
        
    finally:
        # Clean up temporary file
        os.unlink(temp_filename)
    
    return dict(monthly_data)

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

def analyze_peak_activity(monthly_data):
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
        
        print(f"\nOverall trend ({sorted_months[0]} → {sorted_months[-1]}):")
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
    parser = argparse.ArgumentParser(description='Analyze GitHub repository activity over time')
    
    # Date range arguments
    parser.add_argument('--from', dest='from_date', type=str,
                       help='Start date in ISO 8601 format (YYYY-MM-DD)')
    parser.add_argument('--to', dest='to_date', type=str,
                       help='End date in ISO 8601 format (YYYY-MM-DD)')
    
    # Legacy months argument (for backwards compatibility)
    parser.add_argument('--months', type=int, 
                       help='Number of months to analyze (legacy option)')
    
    parser.add_argument('--repo', type=str, 
                       help='Repository in format owner/repo (default: current repo)')
    
    args = parser.parse_args()
    
    # Validate arguments
    if args.months is not None and (args.from_date is not None or args.to_date is not None):
        print("Error: Cannot use --months with --from/--to date arguments")
        sys.exit(1)
    
    if args.months is not None and args.months < 1:
        print("Error: months must be >= 1")
        sys.exit(1)
    
    # Set defaults for date range if not using months
    if args.months is None:
        if args.to_date is None:
            args.to_date = datetime.now().strftime("%Y-%m-%d")
        
        if args.from_date is None:
            # Default to 1 month ago
            to_dt = datetime.fromisoformat(args.to_date)
            from_dt = to_dt - timedelta(days=30)  # Approximate 1 month
            args.from_date = from_dt.strftime("%Y-%m-%d")
    
    # Validate date formats
    def validate_date(date_str, param_name):
        try:
            datetime.fromisoformat(date_str)
        except ValueError:
            print(f"Error: {param_name} must be in ISO 8601 format (YYYY-MM-DD)")
            sys.exit(1)
    
    if args.from_date:
        validate_date(args.from_date, "--from")
    if args.to_date:
        validate_date(args.to_date, "--to")
    
    # Check date order
    if args.from_date and args.to_date:
        if args.from_date > args.to_date:
            print(f"Error: --from date ({args.from_date}) must be before --to date ({args.to_date})")
            sys.exit(1)
    
    # Check if gh CLI is available
    try:
        run_command(['gh', '--version'])
    except:
        print("Error: gh CLI is not installed or not in PATH")
        print("Please install GitHub CLI: https://cli.github.com/")
        sys.exit(1)
    
    # Check if git is available
    try:
        run_command(['git', '--version'])
    except:
        print("Error: git is not installed or not in PATH")
        sys.exit(1)
    
    # Check if we're in a git repository
    try:
        run_command(['git', 'rev-parse', '--git-dir'])
    except:
        print("Error: not in a git repository")
        sys.exit(1)
    
    try:
        if args.months is not None:
            monthly_data = analyze_commits_and_changes(months=args.months, repo=args.repo)
            time_desc = f"{args.months} months"
        else:
            monthly_data = analyze_commits_and_changes(from_date=args.from_date, to_date=args.to_date, repo=args.repo)
            # Calculate time span description
            from_dt = datetime.fromisoformat(args.from_date)
            to_dt = datetime.fromisoformat(args.to_date)
            days_diff = (to_dt - from_dt).days
            if days_diff < 60:
                time_desc = f"{days_diff} days"
            else:
                months_approx = days_diff / 30
                time_desc = f"{months_approx:.1f} months"
        
        if not monthly_data:
            print("No commit data found for the specified time period.")
            return
        
        calculate_trends(monthly_data)
        analyze_peak_activity(monthly_data)
        
        print(f"\n{'='*60}")
        print("SUMMARY")
        print("="*60)
        total_commits = sum(data['commits'] for data in monthly_data.values())
        total_changes = sum(data['added'] + data['deleted'] for data in monthly_data.values())
        print(f"Total commits in {time_desc}: {total_commits}")
        print(f"Total line changes: {total_changes:,}")
        if len(monthly_data) > 0:
            print(f"Average commits per month: {total_commits / len(monthly_data):.1f}")
            print(f"Average line changes per month: {total_changes / len(monthly_data):,.0f}")
        
    except Exception as e:
        print(f"Error analyzing repository: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()