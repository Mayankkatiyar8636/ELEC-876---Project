

# Allow modern type-annotation syntax while keeping annotations flexible.
from __future__ import annotations

# Standard-library modules used for command-line arguments, CSV output,
# running Git commands, error messages, aggregating data, dates, and file paths.
import argparse
import csv
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

# Keywords used to flag commit messages that may describe bug fixes.
# This is only a text-based heuristic; it does not verify that a commit fixed a defect.
BUG_WORDS = (
    "bug", "fix", "defect", "issue", "regression", "crash",
    "broken", "hotfix", "repair", "correct"
)


# Run a Git command against the supplied repository and return its standard output.
# Git is called with "-C" so the user does not need to change the current directory.
# Errors are converted into readable RuntimeError messages for the command-line interface.
def git(repo: Path, *args: str) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(repo), *args],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return result.stdout
    except FileNotFoundError:
        raise RuntimeError("Git is not installed or is not available on PATH.")
    except subprocess.CalledProcessError as exc:
        message = exc.stderr.strip() or "Git command failed."
        raise RuntimeError(message)


# Extract commit metadata and per-file line changes from the repository history.
# Each commit record stores its hash, Unix timestamp, subject, and changed files.
# --no-renames makes Git report renamed paths as separate delete/add operations.
def parse_commits(repo: Path, max_commits: int | None):
    # Use a record separator and a field separator that are unlikely to
    # appear in ordinary commit subjects.
    fmt = "%x1e%H%x1f%ct%x1f%s"
    args = ["log", "--no-renames", f"--format={fmt}", "--numstat"]
    if max_commits:
        args.insert(1, f"-{max_commits}")

    # Retrieve the formatted commit log and its per-file numstat information.
    output = git(repo, *args)
    commits = []
    current = None

    # Parse Git's output line by line. A record-separator character marks
    # the start of a new commit; tab-separated numstat lines describe file changes.
    for line in output.split("\n"):
        if line.startswith("\x1e"):
            if current:
                commits.append(current)
            parts = line[1:].split("\x1f", 2)
            if len(parts) == 3:
                current = {
                    "hash": parts[0],
                    "timestamp": int(parts[1]),
                    "subject": parts[2],
                    "files": [],
                }
            else:
                current = None
            continue

        if current is None or not line.strip():
            continue

        # Parse the additions, deletions, and file path for this commit.
        parts = line.split("\t", 2)
        if len(parts) != 3:
            continue

        added_s, deleted_s, filename = parts
        # Binary files use '-' instead of numeric line counts.
        if added_s == "-" or deleted_s == "-":
            added = deleted = 0
            binary = True
        else:
            try:
                added, deleted = int(added_s), int(deleted_s)
            except ValueError:
                continue
            binary = False

        current["files"].append({
            "path": filename,
            "added": added,
            "deleted": deleted,
            "binary": binary,
        })

    # Save the final commit because no following separator may have closed it.
    if current:
        commits.append(current)
    return commits




# Aggregate commit-level records into one metrics row per observed file path.
# The output includes change frequency, additions, deletions, churn, last-change
# information, sample messages, and a heuristic count of possible bug-fix commits.
def analyze(commits):
    by_file = defaultdict(lambda: {
        "commits": 0,
        "lines_added": 0,
        "lines_deleted": 0,
        "bugfix_commits": 0,
        "authors_not_available": True,
        "last_timestamp": 0,
        "commit_sizes": [],
        "subjects": [],
    })

    # Visit every commit and calculate its total line churn.
    # The same commit-level total is associated with each file changed by that commit.
    for commit in commits:
        subject_lower = commit["subject"].lower()
        looks_like_bugfix = any(word in subject_lower for word in BUG_WORDS)
        total_commit_churn = sum(
            item["added"] + item["deleted"] for item in commit["files"]
        )

        # Update the accumulated metrics for each file touched by this commit.
        for item in commit["files"]:
            row = by_file[item["path"]]
            row["commits"] += 1
            row["lines_added"] += item["added"]
            row["lines_deleted"] += item["deleted"]
            # Note: this stores the size of the entire commit, not just this file.     
            # The exported average_whole_commit_size is therefore a commit-context metric.
            row["last_timestamp"] = max(row["last_timestamp"], commit["timestamp"])
            if looks_like_bugfix:
                row["bugfix_commits"] += 1
            if len(row["subjects"]) < 5:
                row["subjects"].append(commit["subject"])

    # Convert accumulated file metrics into the final output rows.
    # The current UTC time is used to calculate how many days have passed
    # since each file was last changed.
    now = datetime.now(timezone.utc).timestamp()
    rows = []
    for filename, item in by_file.items():
        churn = item["lines_added"] + item["lines_deleted"]
        avg_size = (
            sum(item["commit_sizes"]) / len(item["commit_sizes"])
            if item["commit_sizes"] else 0.0
        )
        age_days = max(0.0, (now - item["last_timestamp"]) / 86400)
        rows.append({
            "file": filename,
            "change_frequency_commits": item["commits"],
            "lines_added": item["lines_added"],
            "lines_deleted": item["lines_deleted"],
            "total_file_churn": churn,
            "average_whole_commit_size": round(avg_size, 2),
            "heuristic_bugfix_commit_count": item["bugfix_commits"],
            "days_since_last_change": round(age_days, 1),
            "last_changed_utc": datetime.fromtimestamp(
                item["last_timestamp"], timezone.utc
            ).isoformat() if item["last_timestamp"] else "",
            "sample_commit_messages": " | ".join(item["subjects"]),
        })

    # Sort files primarily by number of commits, then by total line churn.
    # This ordering is used for the top-five summary printed by the CLI.
    rows.sort(
        key=lambda row: (
            row["change_frequency_commits"],
            row["total_file_churn"],
        ),
        reverse=True,
    )
    return rows


# Save the per-file metrics as a CSV file so they can be inspected or analyzed
# later in spreadsheet software or Python data-analysis libraries.
def write_csv(rows, output_path: Path):
    fields = [
        "file",
        "change_frequency_commits",
        "lines_added",
        "lines_deleted",
        "total_file_churn",
        "average_whole_commit_size",
        "heuristic_bugfix_commit_count",
        "days_since_last_change",
        "last_changed_utc",
        "sample_commit_messages",
    ]
    # Write the column headings followed by one row for each observed file.
    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


# Create a human-readable Markdown report containing repository totals
# and three ranked lists: frequently changed files, high-churn files,
# and files touched by the largest number of keyword-flagged commits.
def write_report(rows, commit_count: int, report_path: Path):
    # Rank the files independently for each metric and keep the first ten.
    high_frequency = sorted(
        rows, key=lambda r: r["change_frequency_commits"], reverse=True
    )[:10]
    high_churn = sorted(
        rows, key=lambda r: r["total_file_churn"], reverse=True
    )[:10]
    high_bugfix = sorted(
        rows, key=lambda r: r["heuristic_bugfix_commit_count"], reverse=True
    )[:10]

    # Build the report as Markdown text. The interpretation note explicitly
    # warns readers that the keyword-based bug-fix metric is not ground truth.
    lines = [
        "# ChangeLens Git History Report",
        "",
        f"- Commits analyzed: **{commit_count}**",
        f"- Files observed in history: **{len(rows)}**",
        "",
        "## How to interpret this report",
        "",
        "These are descriptive indicators, not proof of defects. A frequently changed "
        "file may be actively developed and healthy. Bug-fix counts are a rough "
        "heuristic based on commit-message keywords, not verified bug labels.",
        "",
        "## Top files by change frequency",
        "",
        "| File | Commits touching file | File churn | Heuristic bug-fix commits |",
        "|---|---:|---:|---:|",
    ]
    # Add a Markdown table row for each of the ten most frequently changed files.
    for r in high_frequency:
        lines.append(
            f"| `{r['file']}` | "
            f"{r['change_frequency_commits']} | {r['total_file_churn']} | "
            f"{r['heuristic_bugfix_commit_count']} |"
        )

    lines += [
        "",
        "## Top files by total line churn",
        "",
        "| File | Total file churn | Commits touching file | Average whole-commit size |",
        "|---|---:|---:|---:|",
    ]
    # Add a Markdown table row for each of the ten files with the most line churn.
    for r in high_churn:
        lines.append(
            f"| `{r['file']}` | {r['total_file_churn']} | "
            f"{r['change_frequency_commits']} | {r['average_whole_commit_size']} |"
        )

    lines += [
        "",
        "## Files most often touched by suspected bug-fix commits",
        "",
        "| File | Heuristic bug-fix commits | Commits touching file |",
        "|---|---:|---:|",
    ]
    # Add a Markdown table row for files most often touched by keyword-flagged commits.
    for r in high_bugfix:
        lines.append(
            f"| `{r['file']}` | "
            f"{r['heuristic_bugfix_commit_count']} | {r['change_frequency_commits']} |"
        )

    lines += [
        "",
        "## Research next step",
        "",
        "To test whether commit size predicts defects, use a repository with validated "
        "bug-introducing commit labels or issue-linked fixes. Compare a size-only "
        "baseline against frequency-only and combined models using a time-based "
        "train/test split. Report precision, recall, F1, and PR-AUC where appropriate. "
        "Do not treat keyword-based bug-fix counts as ground truth.",
        "",
    ]
    # Write the assembled Markdown report to disk.
    report_path.write_text("\n".join(lines), encoding="utf-8")




# Main command-line workflow:
# 1. Read arguments and resolve input/output paths.
# 2. Confirm the input is a Git repository and parse its history.
# 3. Calculate file metrics and write the CSV and Markdown report.
# 4. Print a short summary for the user.
def main():
    # Define the repository path and optional analysis/output settings.
    parser = argparse.ArgumentParser(
        description="Analyze Git history to identify change hotspots."
    )
    parser.add_argument("repo", help="Path to a local Git repository")
    parser.add_argument("--max-commits", type=int, default=None,
                        help="Analyze only the newest N commits (default: all history)")
    parser.add_argument("--out", default="changelens-output",
                        help="Output directory (default: changelens-output)")
    args = parser.parse_args()

    # Expand "~" and convert the supplied paths to absolute paths.
    repo = Path(args.repo).expanduser().resolve()
    out = Path(args.out).expanduser().resolve()

    # Stop early if the repository directory does not exist.
    if not repo.exists():
        print(f"Error: repository path does not exist: {repo}", file=sys.stderr)
        return 2

    # Confirm that Git recognizes the directory as a repository, then read its history.
    # Catch Git-related errors so the user receives a clear message instead of a traceback.
    try:
        git(repo, "rev-parse", "--show-toplevel")
        commits = parse_commits(repo, args.max_commits)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    # An empty history cannot produce meaningful file metrics.
    if not commits:
        print("No commits found. Check that the repository has Git history.")
        return 1

    # Aggregate the parsed history and create the output directory if necessary.
    rows = analyze(commits)
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / "file_metrics.csv"
    report_path = out / "report.md"
    write_csv(rows, csv_path)
    write_report(rows, len(commits), report_path)

    # Display the run summary, output locations, and the five highest-frequency files.
    print("ChangeLens analysis complete.")
    print(f"Commits analyzed: {len(commits)}")
    print(f"Files observed:   {len(rows)}")
    print(f"CSV results:      {csv_path}")
    print(f"Research report:  {report_path}")
    print("\nTop 5 files by change frequency:")
    for row in rows[:5]:
        print(
            f"  {row['file']}: {row['change_frequency_commits']} commits, "
            f"{row['total_file_churn']} changed lines"
        )
    print("\nReminder: hotspots are investigation leads, not proof of bugs.")
    return 0


# Run main() only when this file is executed directly, not when imported as a module.
if __name__ == "__main__":
    raise SystemExit(main())
