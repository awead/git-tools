# Git Tools

Collection of random tools for doing things with Git.

## Tools

### 📊 Repository Activity Analyzer 

Analyzes commit frequency and line changes for a specific GitHub repository over time.

**Features:**
- Monthly breakdown of commits and line changes
- Growth analysis with percentage changes
- Peak activity detection
- Acceleration metrics for rapid growth periods

**Usage:**
```bash
# Analyze current repository for the last 30 days (default)
uv run repo_activity_analyzer.py

# Analyze specific date range
uv run repo_activity_analyzer.py --from 2025-06-01 --to 2025-09-01

# Analyze last 3 months (legacy option)
uv run repo_activity_analyzer.py --months 3

# Analyze a different repository
uv run repo_activity_analyzer.py --repo microsoft/vscode --from 2025-01-01 --to 2025-09-01
```

**Requirements:**
- Must be run from within a git repository (unless using `--repo`)
- Requires `gh` CLI to be installed and authenticated

### 👤 User Activity Analyzer 

Analyzes commit activity across all repositories for a specific GitHub user, including owned repos, contributed repos, and organization repos.

**Features:**
- Discovers all repositories where user has commits
- Parallel analysis of multiple repositories
- Comprehensive commit attribution (username, display name, email)
- Cross-repository activity aggregation

**Usage:**
```bash
# Analyze user activity for the last 30 days
uv run user_activity_analyzer.py --user octocat

# Analyze specific date range
uv run user_activity_analyzer.py --user octocat --from 2025-06-01 --to 2025-09-01

# Include specific additional repositories
uv run user_activity_analyzer.py --user awead --include-repos awead/stuff otherorg/morestuff

# Analyze for GitHub Enterprise
uv run user_activity_analyzer.py --user john-doe --hostname github.enterprise.com

# Legacy months option
uv run user_activity_analyzer.py --user octocat --months 6
```

**Repository Discovery:**
The user analyzer automatically finds:
1. **Owned repositories** - Non-fork repos owned by the user
2. **Contributed repositories** - Repos where user has commits (via GitHub search API)
3. **Organization repositories** - Repos from organizations the user belongs to

## Prerequisites

### Required Tools
- **uv** - Fast Python package installer and runner (https://github.com/astral-sh/uv)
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

Clone repo and run `uv sync`

