#!/usr/bin/env python3
"""The exact checks an audit needs, as code. Read-only: never writes a file.

An auditor model should spend its tokens on rule changes, where judgment is needed. Whether a diff touched only data
files, and whether a coverage line is present and adds up, are exact matches: this script answers them.

Usage (run from the project folder, or from the kit when auditing the kit):
    python3 audit_checks.py diff               what changed since HEAD, plus untracked files
    python3 audit_checks.py diff --staged      the staged change only
    python3 audit_checks.py diff <rev-range>   e.g. HEAD~1..HEAD
    python3 audit_checks.py coverage <file>    the scout's coverage line (modes/scan.md, Reporting) in a report

diff: every changed file is data (exit 0 if all are) or needs the model (exit 1). Data is the project's own record:
the tracker, the facts file, reports, inbound postings, tailored and sent files, and the notes files. Rule files
(SKILL.md, 01-target-roles.md, 06-proof-points.md, modes, scripts, hooks, templates) and any file this script does not
recognize need the model: an unknown file is never called data.

coverage: the line must exist in the form `Queries run: A of B (not run: ...). Sources: ... Candidates: N. Verified live:
V. Dead or unverifiable: D. Above threshold: T.` and it must add up: A <= B, a "(not run: ...)" part exactly when A < B,
V + D = N, T <= V, and every source (LinkedIn, scan.py, Workday site:, watchlist) named.

Exit codes: 0 pass · 1 fail · 2 usage or git error.
"""
import os
import re
import subprocess
import sys

DATA_FILES = {
    "02-tracker.csv", "09-facts.csv", "needs-evaluation.md", "TASKS.md", "config.md", "00-master-resume.md",
    "03-portals.md", "04-queries.md", "05-story-bank.md", "07-network.md", "08-application-answers.md",
    "application-profile.md",
}
DATA_DIRS = ("inbound/", "reports/", "tailored/", "sent/", "archive/", "resumes/")
SOURCES = ("LinkedIn", "scan.py", "Workday site:", "watchlist")
COVERAGE = re.compile(
    r"Queries run: (?P<a>\d+) of (?P<b>\d+)(?P<notrun> \(not run: [^)]+\))?\. "
    r"Sources: (?P<src>.+?)\. Candidates: (?P<n>\d+)\. Verified live: (?P<v>\d+)\. "
    r"Dead or unverifiable: (?P<d>\d+)\. Above threshold: (?P<t>\d+)\.")


def is_data(path):
    return path in DATA_FILES or path.startswith(DATA_DIRS)


def changed_files(args):
    def git(*a):
        r = subprocess.run(["git", *a], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr.strip() or "git failed")
        return [l for l in r.stdout.splitlines() if l]
    if args == ["--staged"]:
        return git("diff", "--name-only", "--no-renames", "--cached")
    if len(args) == 1 and not args[0].startswith("-"):
        return git("diff", "--name-only", "--no-renames", args[0])
    if not args:
        return sorted(set(git("diff", "--name-only", "--no-renames", "HEAD")
                          + git("ls-files", "--others", "--exclude-standard")))
    raise ValueError("diff takes --staged, one rev-range, or nothing")


def cmd_diff(args):
    try:
        files = changed_files(args)
    except (RuntimeError, ValueError) as e:
        print(f"STOP: {e}")
        return 2
    if not files:
        print("NO CHANGES")
        return 0
    need = [f for f in files if not is_data(f)]
    for f in files:
        print(f"{'data' if is_data(f) else 'needs-model':12} {f}")
    if need:
        print(f"NEEDS MODEL AUDIT: {len(need)} of {len(files)} file(s) are not data")
        return 1
    print(f"DATA-ONLY: {len(files)} file(s)")
    return 0


def check_coverage(text):
    """Return a list of failures (empty = pass) for the coverage line in text."""
    m = COVERAGE.search(text)
    if not m:
        return ["no coverage line of the form 'Queries run: A of B (...). Sources: ... Candidates: N. Verified live: "
                "V. Dead or unverifiable: D. Above threshold: T.'"]
    a, b, n, v, d, t = (int(m[k]) for k in ("a", "b", "n", "v", "d", "t"))
    fails = []
    if a > b:
        fails.append(f"queries run ({a}) is more than queries listed ({b})")
    if a < b and not m["notrun"]:
        fails.append(f"{a} of {b} queries ran but the line does not say which did not ('(not run: ...)')")
    if a == b and m["notrun"]:
        fails.append("every query ran but the line has a '(not run: ...)' part")
    if v + d != n:
        fails.append(f"verified live ({v}) + dead or unverifiable ({d}) = {v + d}, not candidates ({n})")
    if t > v:
        fails.append(f"above threshold ({t}) is more than verified live ({v})")
    fails += [f"source not named: {s}" for s in SOURCES if s not in m["src"]]
    return fails


def cmd_coverage(path):
    try:
        text = open(path, encoding="utf-8").read()
    except OSError as e:
        print(f"STOP: cannot read {path}: {e.strerror}")
        return 2
    fails = check_coverage(text)
    for f in fails:
        print(f"FAIL  {f}")
    if not fails:
        print("ok    coverage line present and adds up")
    return 1 if fails else 0


def main(argv):
    if argv[:1] == ["diff"]:
        return cmd_diff(argv[1:])
    if len(argv) == 2 and argv[0] == "coverage":
        return cmd_coverage(argv[1])
    print("Usage: audit_checks.py diff [--staged | <rev-range>] | audit_checks.py coverage <file>")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
