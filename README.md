# ChangeLens – Git History Analysis Tool

## 1. Project Overview

ChangeLens is a Python-based command-line tool developed to analyze the Git history of software repositories. It examines file-level changes and generates metrics that help identify files with frequent modifications and high code churn.

The tool produces two output files:

- `file_metrics.csv` – Contains file-level change metrics.
- `report.md` – Contains a summary of repository activity and the top files ranked by change frequency, code churn, and heuristic bug-fix activity.

## 2. Requirements

Before running ChangeLens, make sure the following software is installed:

| Software | Requirement |
|---|---|
| Python | Python 3.10 or later recommended |
| Git | Git command-line tools |
| pip | Not required for this version |

### Python libraries

ChangeLens uses Python's built-in standard library. It does not require any external Python packages.

The following modules are already included with Python:

- `argparse` – Handles command-line arguments.
- `csv` – Writes file metrics to CSV.
- `subprocess` – Executes Git commands.
- `sys` – Handles command-line output and errors.
- `collections` – Aggregates file-level metrics.
- `datetime` – Processes commit timestamps.
- `pathlib` – Handles repository and output paths.

**No additional pip installations are necessary.**

## 3. Install Python

1. Download Python from https://www.python.org/downloads/
2. Run the installer.
3. On Windows, select **Add Python to PATH** during installation.
4. Complete the installation.

Verify the installation:

```bash
python --version
```

## 4. Install Git

1. Download Git from https://git-scm.com/downloads
2. Install Git using the recommended settings.
3. Open a terminal and verify the installation:

```bash
git --version
```

## 5. Download or Clone This Project

Clone the ChangeLens GitHub repository:

```bash
git clone YOUR_REPOSITORY_URL
```

Navigate to the project directory:

```bash
cd YOUR_PROJECT_FOLDER
```

Alternatively, download the repository as a ZIP file from GitHub and extract it.

Make sure the `ChangeLensTool_Commented.py` file is available in the project directory.

## 6. Prepare a Git Repository for Analysis

ChangeLens analyzes the Git history of an existing local repository.

For example, to analyze the Django project:

```bash
git clone https://github.com/django/django.git
```

This downloads the repository and its available Git history.

You can also use another local Git repository.

## 7. Run ChangeLens

Open a terminal in the directory containing the ChangeLens Python file.

Run the following command:

```bash
python ChangeLensTool_Commented.py PATH_TO_REPOSITORY --out PATH_TO_OUTPUT
```

### Example: Analyze Django

```bash
python ChangeLensTool_Commented.py ./django --out ./results/django
```

### Example: Analyze Flask

```bash
python ChangeLensTool_Commented.py ./flask --out ./results/flask
```

Replace the repository path with the location of the Git repository you want to analyze.

## 8. Optional: Limit the Number of Commits

By default, ChangeLens analyzes all available commits in the repository history.

To analyze only the newest 1,000 commits, use:

```bash
python ChangeLensTool_Commented.py ./django --max-commits 1000 --out ./results/django
```

This option is useful for testing the tool on a smaller portion of repository history.

## 9. Generated Output Files

After a successful execution, ChangeLens creates the specified output directory and generates two files.

### file_metrics.csv

This file contains the following metrics:

| Metric | Description |
|---|---|
| `file` | File path within the repository |
| `change_frequency_commits` | Number of analyzed commits that modified the file |
| `lines_added` | Total lines added to the file |
| `lines_deleted` | Total lines deleted from the file |
| `total_file_churn` | Total additions and deletions |
| `average_whole_commit_size` | Average total line churn of commits that touched the file |
| `heuristic_bugfix_commit_count` | Number of commits with possible bug-fix keywords in their messages |
| `days_since_last_change` | Days since the file was last modified |
| `last_changed_utc` | Timestamp of the most recent recorded change |
| `sample_commit_messages` | Up to five example commit messages |

### report.md

The Markdown report provides:

- Total number of commits analyzed.
- Number of observed file paths.
- Top 10 files by change frequency.
- Top 10 files by total line churn.
- Top 10 files most frequently touched by keyword-flagged bug-fix commits.
- Notes explaining how to interpret the results.

## 10. Understanding the Results

ChangeLens provides descriptive metrics to help investigate software change patterns.

A file with high change frequency is modified in many commits, while a file with high code churn has accumulated a large number of added and deleted lines.

The heuristic bug-fix metric is based on commit-message keywords. It does not confirm that a commit actually fixed a software defect.

These measurements identify potential maintenance hotspots; they do not prove that a file contains bugs or is defective.

## 11. Troubleshooting

**Problem: Python is not recognized.**

Make sure Python is installed and added to the system PATH. Restart the terminal after installation.

**Problem: Git is not installed or available on PATH.**

Install Git and verify it using:

```bash
git --version
```

**Problem: Repository path does not exist.**

Check that the repository has been cloned and that the path supplied to ChangeLens is correct.

**Problem: No commits found.**

Make sure the selected directory is a Git repository containing commit history.

## 12. Example Successful Execution

```text
ChangeLens analysis complete.
Commits analyzed: 5566
Files observed:   643
CSV results:      results/flask/file_metrics.csv
Research report:  results/flask/report.md

Top 5 files by change frequency:
...
```

The numbers above are an illustrative example from the Flask analysis, not expected results for every repository.

## 13. Project Purpose

ChangeLens was developed as part of an empirical study titled **"An Empirical Study of Change Patterns in Open-Source Web Applications."**

The tool supports the investigation of file-level change frequency, code churn, and potential maintenance hotspots across open-source web applications.

The objective is to help developers better understand repository evolution and identify files that may require additional attention during software maintenance, testing, and code reviews.
