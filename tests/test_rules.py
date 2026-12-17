"""The ten lessons from live use stay written where the kit's rule lives (SKILL.md, modes, templates). Static text checks."""
import os, re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def read(*p):
    return re.sub(r"\s+", " ", open(os.path.join(REPO, *p), encoding="utf-8").read())
skill, scan, evaluate, integrity = (read("skills", "job-search-ops", "SKILL.md"), read("modes", "scan.md"),
                                    read("modes", "evaluate.md"), read("modes", "integrity.md"))
fails = 0
def check(name, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"\n      {detail}"))
    fails += not ok
def rule(n):  # the text of numbered rule n in SKILL.md
    m = re.search(rf"(?<!\d){n}\. \*\*.*?(?= \d+\. \*\*|## Files)", skill)
    return m.group(0) if m else ""

check("1 a blocking rule: try once, name file and line, list accepted answers, queue the change, never ask twice",
      all(x in rule(12) for x in ("try once", "(file and line)", "list the answers it accepts", "doesn't qualify",
                                  "do the allowed part", "unticked `TASKS.md` item", "Never ask the same thing twice")))
check("2 facts: one file, five columns, three scopes, applied by code, never re-asked, employer wording is a source",
      "`09-facts.csv`" in skill and "date,scope,fact,value,source" in skill and "company:<name>\\|title:<pattern>" in skill
      and "no session asks for a stored fact" in rule(12) and "employer's own application or posting wording" in rule(10)
      and os.path.exists(os.path.join(REPO, "templates", "09-facts.csv")))
check("3 a range line, a resolve step that appends one line, no re-evaluation, rule 9 exception",
      "`Range: X if fact=value; Y otherwise`" in skill and "Resolved <date>: fact = value (source) → score" in skill
      and "No re-evaluation" in skill and "tracker_io.py resolve" in rule(9) and "Range: X if fact=value; Y otherwise" in evaluate)
check("4 pasted rows are confirmed except the score, which is ignored silently",
      "confirmed in every field except the score" in rule(10) and "ignored: not written, not noted, not reported" in rule(10))
check("5 reverts are field-level; a stated status is committed as data; integrity says the same",
      "Reverts are field-level" in rule(10) and "a failing score reverts only the score" in rule(10)
      and "committed as data right away" in skill and "Reverts are field-level" in integrity and "restore the row" in integrity)
check("6 agent-facing output rules live in files; questions say what, an example, and what the answer changes",
      "any output rule the agents must follow" in rule(16) and "only points to them" in rule(16)
      and "what the thing is, gives an example from their own data, and says what their answer changes" in rule(12))
check("7 the three headings apply to every end-of-run report; the short-run exemption is gone",
      "Every report to the user at the end of a session or run" in rule(13) and "however short" in rule(13)
      and "Short runs and plain answers don't need the headings" not in skill and "For long runs" not in skill)
check("8 a shortfall with full coverage is supply, with the exact report line",
      "boards read < boards listed or searches run < searches listed" in scan
      and "not enough roles: 0 (supply: N delivered, coverage complete)" in scan)
check("9 below 3.5: five-field short report the integrity check accepts; unreadable postings go on one line",
      "five fields" in evaluate and "quoted with `file:line`" in evaluate and "five-field short report" in integrity
      and "You open these yourself:" in skill and "You open these yourself:" in scan and "not counted as an issue" in skill)
check("10 location keep-list: country line, keep-list wording, code collisions, N Locations checked by the scout",
      "country:" in scan and "N Locations" in scan and "CA, DE, IN" in read("templates", "01-target-roles.md")
      and "country: [US" in read("templates", "01-target-roles.md"))
neg = read("modes", "negotiate.md")
check("negotiate: offers tested on total annual pay (base + annual bonus, never sign-on); postings stay on base",
      "total annual pay: base plus annual bonus, never a one-time sign-on" in neg and "Postings are still tested on base" in neg
      and "Assume base salary" not in neg)
check("negotiate: Facts first comes before Research, takes the numbers, asks once for the six missing items",
      0 < neg.find("## Facts first") < neg.find("## Research") and "Take the user's numbers as the offer" in neg
      and "don't ask again" in neg and "once, in one message" in neg
      and all(x in neg for x in ("bonus annual or sign-on", "office days and which office", "title", "start date",
                                 "written or verbal", "deadline")))
check("negotiate: first-year bonus timing bullet in Prep", "**First-year bonus timing**" in neg
      and neg.find("## Prep") < neg.find("**First-year bonus timing**") < neg.find("## Rules"))
check("negotiate: Output saves to tailored/, runs the claims check, no commit carve-out anywhere (rule 12 governs)",
      "## Output" in neg and "tailored/YYYY-MM-DD-company-slug-negotiate.md" in neg and "claims check" in neg
      and "reports/YYYY-MM-DD" not in neg and "commit it locally" not in neg and "negotiate file" not in rule(12)
      and "-negotiate` file in `reports/`" not in integrity and "except the local data commit" not in skill)
check("a refusal is not a closure: one home (integrity step 5) defines it; scan, evaluate and discover point there",
      "Gone means" in integrity and "`not verified: refused`, never gone" in integrity and "one home for what \"closed\" means" in integrity
      and "integrity` step 5" in scan and "integrity` step 5" in evaluate and "integrity` step 5" in read("modes", "discover.md")
      and "Gone means" not in scan + evaluate + read("modes", "discover.md")
      and skill.count("a refused fetch is not that") == 2 and "Gone means" not in skill)
check("Workday blocks: scan.md holds the rule (no workarounds, paste the page, never retry); 03-portals points to it",
      "blocked to scripts" in scan and "no copied browser cookies" in scan and "never retry, never try another client" in scan
      and "ask the user to open the link and paste the page" in scan and "blocked to scripts" in read("templates", "03-portals.md")
      and "`modes/scan.md`" in read("templates", "03-portals.md") and "copied browser cookies" not in read("templates", "03-portals.md"))
check("Workday refusals are two steps in order: honest name first, then block (no workarounds)",
      0 < scan.find("Name the scanner honestly first") < scan.find("Still refused under an honest name")
      < scan.find("no copied browser cookies") and "names itself honestly" in read("templates", "03-portals.md"))
check("routing: a refused script request routes to the Workday rule in scan.md; SKILL.md holds no copy of it",
      "refused a script (HTTP 429, 403, a challenge page)" in skill and "(the Workday rule)" in skill
      and "no copied browser cookies" not in skill and "Retry-After" not in skill)
discover = read("modes", "discover.md")
check("discover: the mail calls are given exactly, nothing added; a refusal is retried once as written, then reported",
      "exactly these arguments and nothing else added: no `view` or other option" in discover
      and "retry once exactly as written, then report the refusal" in discover and "never reword the query" in discover
      and discover.count("exactly these arguments") == 1 and "`label_guard.py`" in discover)
check("headless runs: no kit mode, script or template names a path under .claude/ (a headless Write there is refused)",
      not any(".claude/" in open(os.path.join(REPO, *p), encoding="utf-8").read() for p in
              [("modes", f) for f in os.listdir(os.path.join(REPO, "modes"))]
              + [("commands", f) for f in os.listdir(os.path.join(REPO, "commands"))]
              + [("templates", f) for f in os.listdir(os.path.join(REPO, "templates"))]
              + [(f,) for f in ("setup.py", "scan.py", "tracker_io.py", "triage.py", "kit_paths.py")]
              + [("hooks", "label_guard.py"), ("hooks", "session_start.py"), ("skills", "job-search-ops", "SKILL.md")]))
check("audits: rule 18 sends exact checks to audit_checks.py and leaves the model the rule changes",
      "`audit_checks.py`" in rule(18) and "only rule changes" in rule(18) and "audit_checks.py" in integrity
      and "audit_checks.py" in scan and "| `audit_checks.py` |" in skill)
check("one home: the old paraphrases are not left behind as parallel rules",
      skill.count("however short") == 1 and skill.count("try once") == 1 and skill.count("Range: X if fact=value") == 1,
      (skill.count("however short"), skill.count("try once"), skill.count("Range: X if fact=value")))
print(f"{'FAILED' if fails else 'passed'}: {fails} failure(s)"); import sys; sys.exit(1 if fails else 0)
