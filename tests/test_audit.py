"""audit_checks.py: data-only diffs and the coverage line, as code. Fictional data only."""
import os, re, shutil, subprocess, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "audit_checks.py")
sys.path.insert(0, REPO)
import audit_checks as ac  # noqa: E402

fails = 0
def check(name, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"\n      {detail}"))
    fails += not ok

T = tempfile.mkdtemp()
def sh(*a, cwd=T):
    return subprocess.run(a, cwd=cwd, capture_output=True, text=True)
def audit(*a):
    return sh(sys.executable, SCRIPT, *a)
def write(rel, text="x\n"):
    p = os.path.join(T, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(text)

try:
    sh("git", "init", "-q"); sh("git", "config", "user.email", "t@example.com"); sh("git", "config", "user.name", "t")
    write("02-tracker.csv", "a\n"); write("01-target-roles.md", "a\n"); write("reports/r.md", "a\n")
    sh("git", "add", "-A"); sh("git", "commit", "-qm", "base")
    r = audit("diff")
    check("no changes: says so, exit 0", r.returncode == 0 and "NO CHANGES" in r.stdout, r.stdout)
    write("02-tracker.csv", "b\n"); write("reports/2026-11-19-acme-negotiate.md"); write("inbound/new.md"); write("09-facts.csv")
    r = audit("diff")
    check("data files only (tracker, facts, report, inbound, untracked too): DATA-ONLY, exit 0",
          r.returncode == 0 and "DATA-ONLY: 4 file(s)" in r.stdout, r.stdout)
    write("01-target-roles.md", "b\n")
    r = audit("diff")
    check("a rule file in the change: names it, exit 1", r.returncode == 1 and "needs-model  01-target-roles.md" in r.stdout
          and "NEEDS MODEL AUDIT: 1 of 5" in r.stdout, r.stdout)
    sh("git", "checkout", "01-target-roles.md"); write("mystery.txt")
    r = audit("diff")
    check("an unrecognized file is never called data", r.returncode == 1 and "needs-model  mystery.txt" in r.stdout, r.stdout)
    sh("git", "add", "-A"); sh("git", "commit", "-qm", "two")
    write("modes/x.md"); write("06-proof-points.md"); write("tool.py")
    sh("git", "add", "-A")
    r = audit("diff", "--staged")
    check("--staged: modes, proof points and scripts all need the model", r.returncode == 1 and "NEEDS MODEL AUDIT: 3 of 3" in r.stdout, r.stdout)
    r = audit("diff", "HEAD~1..HEAD")
    check("a rev-range is read: the tracker/report/inbound commit minus the stray file needs the model for it", "mystery.txt" in r.stdout, r.stdout)
    check("a bad rev-range exits 2", audit("diff", "nope..nope").returncode == 2)
    check("a bad option exits 2", audit("diff", "--bogus").returncode == 2 and audit().returncode == 2)
finally:
    shutil.rmtree(T)

# coverage line: the example in modes/scan.md passes, and each way of being wrong fails
scan = open(os.path.join(REPO, "modes", "scan.md"), encoding="utf-8").read()
ex = re.search(r"`(Queries run: .*?)`", scan, re.S).group(1)
check("the coverage example in modes/scan.md passes the check", ac.check_coverage(ex) == [], ac.check_coverage(ex))
check("a report with no coverage line fails", len(ac.check_coverage("Found: 3 roles")) == 1)
bad = lambda a, b: ac.check_coverage(ex.replace(a, b, 1))
check("verified + dead must equal candidates", any("= " in f and "not candidates" in f for f in bad("Candidates: 31", "Candidates: 30")))
check("above threshold cannot exceed verified live", any("above threshold" in f for f in bad("Above threshold: 4", "Above threshold: 13")))
check("fewer queries run than listed needs the not-run part", any("does not say" in f for f in bad(" (not run: Q10–Q13, geography)", "")))
check("all queries run with a not-run part fails", any("every query ran" in f for f in bad("12 of 16", "16 of 16")))
check("more run than listed fails", any("more than queries listed" in f for f in bad("12 of 16", "17 of 16")))
check("a source left out fails", any("source not named: watchlist" in f for f in bad("watchlist ✓", "")))
d = tempfile.mkdtemp()
try:
    open(os.path.join(d, "ok.md"), "w").write("# Run\n" + ex + "\n"); open(os.path.join(d, "bad.md"), "w").write("nothing\n")
    run = lambda f: subprocess.run([sys.executable, SCRIPT, "coverage", os.path.join(d, f)], capture_output=True, text=True)
    check("coverage CLI: pass exits 0, fail exits 1, unreadable exits 2",
          run("ok.md").returncode == 0 and run("bad.md").returncode == 1 and run("none.md").returncode == 2)
finally:
    shutil.rmtree(d)
print(f"{'FAILED' if fails else 'passed'}: {fails} failure(s)"); sys.exit(1 if fails else 0)
