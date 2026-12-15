#!/usr/bin/env python3
"""The exact checks an audit needs, as code. Read-only except `baseline`, which writes one small file.

An auditor model should spend its tokens on rule changes, where judgment is needed. Whether a diff touched only data
files, and whether a coverage line is present and adds up, are exact matches: this script answers them.

Usage (run from the project folder, or from the kit when auditing the kit):
    python3 audit_checks.py diff               what changed since HEAD, plus untracked files
    python3 audit_checks.py diff --staged      the staged change only
    python3 audit_checks.py diff <rev-range>   e.g. HEAD~1..HEAD
    python3 audit_checks.py baseline           record the hashes of the ignored rule files (after an audit passes)
    python3 audit_checks.py coverage <file>    the scout's coverage line (modes/scan.md, Reporting) in a report

diff: every changed file is data (exit 0 if all are) or needs the model (exit 1). Data is the project's own record:
the tracker, the facts file, reports, inbound postings, tailored and sent files, and the notes files. The test for any
file: does changing it change what is found or how it scores? Then it is a rule file and needs the model. That makes
config.md (comp floors, location, specialty path, domain keywords, barred sources, alert label), 03-portals.md (the
watchlist the scout checks and the ATS registry scan.py reads) and 04-queries.md (what the scout searches for) rule
files, alongside SKILL.md, 01-target-roles.md, 06-proof-points.md, modes, scripts, hooks and templates. Any file this
script does not recognize needs the model: an unknown file is never called data.

Ignored rule files: in a project folder config.md, 01-target-roles.md, 03-portals.md, 04-queries.md and
06-proof-points.md are gitignored, so git cannot show a change to them. Plain `diff` (no argument) therefore compares
their hashes with `.audit-baseline.json`, written by `baseline`. A changed one is listed as needs-model; one with no
baseline cannot be compared and is listed as needs-model too: never "NO CHANGES". `--staged` and a rev-range read
git only, and ignored files are never in a commit.

coverage: the line must exist in the form `Queries run: A of B (not run: ...). Sources: ... Candidates: N. Verified live:
V. Dead or unverifiable: D. Above threshold: T.` and it must add up: A <= B, a "(not run: ...)" part exactly when A < B,
V + D = N, T <= V, and every source (LinkedIn, scan.py, Workday site:, watchlist) named. Markdown bold marks (**) are
stripped before matching; formatting alone does not fail the check.

Exit codes: 0 pass · 1 fail · 2 usage or git error.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

DATA_FILES = {
    "02-tracker.csv", "09-facts.csv", "needs-evaluation.md", "TASKS.md", "00-master-resume.md",
    "05-story-bank.md", "07-network.md", "08-application-answers.md", "application-profile.md",
    ".audit-baseline.json",
}
IGNORED_RULE_FILES = ("config.md", "01-target-roles.md", "03-portals.md", "04-queries.md", "06-proof-points.md")
BASELINE = ".audit-baseline.json"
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


def _hash(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def ignored_rule_changes(files):
    """Ignored rule files that git cannot show: changed since the baseline, or present with no baseline to compare."""
    try:
        base = json.load(open(BASELINE, encoding="utf-8"))
    except (OSError, ValueError):
        base = {}
    out = []
    for f in IGNORED_RULE_FILES:
        if f in files or not os.path.isfile(f):
            continue
        r = subprocess.run(["git", "check-ignore", "-q", f])
        if r.returncode != 0:
            continue  # tracked (the kit itself): git already shows it
        if f not in base:
            out.append((f, "no baseline"))
        elif base[f] != _hash(f):
            out.append((f, "changed since baseline"))
    return out


def cmd_baseline():
    base = {f: _hash(f) for f in IGNORED_RULE_FILES if os.path.isfile(f)}
    with open(BASELINE, "w", encoding="utf-8") as f:
        json.dump(base, f, indent=1, sort_keys=True)
    print(f"baseline written: {len(base)} ignored rule file(s) in {BASELINE}")
    return 0


def cmd_diff(args):
    try:
        files = changed_files(args)
    except (RuntimeError, ValueError) as e:
        print(f"STOP: {e}")
        return 2
    hidden = ignored_rule_changes(files) if not args else []
    if not files and not hidden:
        print("NO CHANGES")
        return 0
    need = [f for f in files if not is_data(f)]
    for f in files:
        print(f"{'data' if is_data(f) else 'needs-model':12} {f}")
    for f, why in hidden:
        print(f"{'needs-model':12} {f} (gitignored, {why})")
    if need or hidden:
        print(f"NEEDS MODEL AUDIT: {len(need) + len(hidden)} of {len(files) + len(hidden)} file(s) are not data")
        return 1
    print(f"DATA-ONLY: {len(files)} file(s)")
    return 0


def check_coverage(text):
    """Return a list of failures (empty = pass) for the coverage line in text."""
    m = COVERAGE.search(text.replace("**", ""))  # bold marks are formatting, not content; any other difference fails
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
    if argv == ["baseline"]:
        return cmd_baseline()
    if len(argv) == 2 and argv[0] == "coverage":
        return cmd_coverage(argv[1])
    print("Usage: audit_checks.py diff [--staged | <rev-range>] | baseline | coverage <file>")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
