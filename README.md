# Git Tools

Collection of random tools for doing things with Git.

## Tools

### 📊 Repository Activity Analyzer (`repo_activity_analyzer.py`)

Analyzes commit frequency and line changes for a specific GitHub repository over time.

**Features:**
- Monthly breakdown of commits and line changes
- Growth analysis with percentage changes
- Peak activity detection
- Acceleration metrics for rapid growth periods

**Usage:**
```bash
# Analyze current repository for the last 30 days (default)
python3 repo_activity_analyzer.py

# Analyze specific date range
python3 repo_activity_analyzer.py --from 2025-06-01 --to 2025-09-01

# Analyze last 3 months (legacy option)
python3 repo_activity_analyzer.py --months 3

# Analyze a different repository
python3 repo_activity_analyzer.py --repo microsoft/vscode --from 2025-01-01 --to 2025-09-01
```

**Requirements:**
- Must be run from within a git repository (unless using `--repo`)
- Requires `gh` CLI to be installed and authenticated

### 👤 User Activity Analyzer (`user_activity_analyzer.py`)

Analyzes commit activity across all repositories for a specific GitHub user, including owned repos, contributed repos, and organization repos.

**Features:**
- Discovers all repositories where user has commits
- Parallel analysis of multiple repositories
- Comprehensive commit attribution (username, display name, email)
- Cross-repository activity aggregation

**Usage:**
```bash
# Analyze user activity for the last 30 days
python3 user_activity_analyzer.py --user octocat

# Analyze specific date range
python3 user_activity_analyzer.py --user octocat --from 2025-06-01 --to 2025-09-01

# Include specific additional repositories
python3 user_activity_analyzer.py --user awead --include-repos awead/stuff otherorg/morestuff 

# Analyze for GitHub Enterprise
python3 user_activity_analyzer.py --user john-doe --hostname github.enterprise.com

# Legacy months option
python3 user_activity_analyzer.py --user octocat --months 6
```

**Repository Discovery:**
The user analyzer automatically finds:
1. **Owned repositories** - Non-fork repos owned by the user
2. **Contributed repositories** - Repos where user has commits (via GitHub search API)
3. **Organization repositories** - Repos from organizations the user belongs to

## Prerequisites

### Required Tools
- **Python 3.11+** (as specified in `.tool-versions`)
- **Git** command line tool
- **GitHub CLI (`gh`)** - Install from https://cli.github.com/

### Authentication
Ensure `gh` CLI is authenticated:
```bash
gh auth login
```

For GitHub Enterprise, authenticate with your instance:
```bash
gh auth login --hostname github.enterprise.com
```

## Installation

1. Clone this repository:
```bash
git clone https://github.com/awead/git-tools.git
cd git-tools
```

2. Ensure Python 3.11+ is installed (using asdf or your preferred method):
```bash
asdf install  # if using asdf
```

3. Verify dependencies:
```bash
gh --version
git --version
python3 --version
```

## Output Format

Both tools provide structured output including:

### Monthly Breakdown
```
2025-07: 45 commits, 12,543 line changes (+8,234 -4,309)
2025-08: 67 commits, 18,792 line changes (+11,456 -7,336)
```

### Growth Analysis
```
2025-08 vs 2025-07:
  Commits:  67 vs  45 (+48.9%)
  Lines:   18,792 vs 12,543 (+49.8%)
```

### Peak Activity Analysis
```
Peak commit activity: 67 commits in 2025-08
Peak line changes: 18,792 lines in 2025-08
```

### Summary Statistics
```
Total commits in 2.0 months: 112
Total line changes: 31,335
Average commits per month: 56.0
Average line changes per month: 15,668
```

## Use Cases

- **Project Health Monitoring** - Track development velocity and activity patterns
- **Developer Productivity Analysis** - Understand individual contributor patterns across repositories
- **Sprint/Release Analysis** - Measure activity during specific time periods
- **Team Performance Metrics** - Aggregate activity across team members
- **Open Source Contribution Tracking** - Monitor contributions across multiple projects

## Limitations

- **Rate Limits** - GitHub API rate limits may affect large-scale analysis
- **Private Repositories** - Requires appropriate access permissions
- **Repository Size** - Very large repositories may take longer to analyze
- **Commit Attribution** - May miss commits if author information doesn't match exactly

## Contributing

This is a collection of analysis tools. Feel free to submit issues or pull requests for improvements.
