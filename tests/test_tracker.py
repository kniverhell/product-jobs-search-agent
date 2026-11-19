"""tracker_io.py: stored facts, resolving a ranged score, pasted rows, field-level reverts. Fictional data only."""
import csv, os, shutil, subprocess, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp()
os.environ["JOB_SEARCH_DIR"] = T
open(os.path.join(T, ".job-search"), "w").write("job-search project folder\nformat: 1\n")
sys.path.insert(0, REPO)
import tracker_io as tio  # noqa: E402

fails = 0
def check(name, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"\n      {detail}"))
    fails += not ok

FIELDS = ["date_found", "company", "title", "url", "score", "status", "next_action", "notes"]
def row(company, title, url, score="", status="Evaluated", **kw):
    r = dict.fromkeys(FIELDS, ""); r.update(date_found="2026-11-01", company=company, title=title, url=url, score=score, status=status)
    r.update(kw); return r
def raises(fn, *a, **k):
    try:
        fn(*a, **k)
    except tio.TrackerError as e:
        return str(e)
    return None

try:
    # ── facts: scope matching ────────────────────────────────────────────────
    A = row("Acme", "Director, Product", "https://example.com/a1", "3.7-4.1")
    B = row("Acme", "Director, Data", "https://example.com/a2", "3.7-4.1")
    C = row("Beta Co", "Director, Product", "https://example.com/b1", "3.7-4.1")
    f = lambda scope, fact, value, date="2026-11-02": {"date": date, "scope": scope, "fact": fact, "value": value, "source": "chat"}
    check("scope row: matches that url only", tio.scope_rank("row:https://example.com/a1", A) == 3 and not tio.scope_rank("row:https://example.com/a1", B))
    check("scope company: matches every row of the company, any case", tio.scope_rank("company:acme", A) == 1 and tio.scope_rank("company:ACME", B) == 1 and not tio.scope_rank("company:Acme", C))
    check("scope company + title pattern: only matching titles", tio.scope_rank("company:Acme|title:Product", A) == 2 and not tio.scope_rank("company:Acme|title:Product", B))
    check("a bad scope is refused", raises(tio.scope_rank, "everything", A) is not None and raises(tio.scope_rank, "company:Acme|title:(", A) is not None)
    facts = [f("company:Acme", "on-site days", "2"), f("row:https://example.com/a1", "on-site days", "4"), f("company:Acme", "on-site days", "3", "2026-11-09")]
    check("facts_for: the narrower scope wins over a later, wider one", tio.facts_for(A, facts)["on-site days"][0] == "4")
    check("facts_for: the later date wins at the same scope", tio.facts_for(B, facts)["on-site days"][0] == "3")
    check("facts_for: a fact for another company is not applied", tio.facts_for(C, facts) == {})

    # ── facts: add_fact ──────────────────────────────────────────────────────
    path = os.path.join(T, "09-facts.csv")
    tio.add_fact("company:Acme", "on-site days", "2", "chat 2026-11-02", date="2026-11-02", path=path)
    check("add_fact writes the five columns", tio.read_facts(path) == [f("company:Acme", "on-site days", "2")] or
          tio.read_facts(path)[0]["source"] == "chat 2026-11-02")
    check("add_fact refuses an empty source", raises(tio.add_fact, "company:Acme", "x", "y", "", path=path) is not None)
    check("an employer-wording source needs the wording and a URL",
          raises(tio.add_fact, "company:Acme", "x", "y", "employer posting", path=path) is not None
          and raises(tio.add_fact, "company:Acme", "x", "y", 'employer posting "up to 2 days in office"', path=path) is not None
          and raises(tio.add_fact, "company:Acme", "x", "y", 'employer posting "up to 2 days in office" https://example.com/a1', path=path) is None)
    check("a missing facts file reads as no facts", tio.read_facts(os.path.join(T, "none.csv")) == [])

    # ── resolve ──────────────────────────────────────────────────────────────
    reports = os.path.join(T, "reports"); os.makedirs(reports)
    def report(name, body):
        open(os.path.join(reports, name), "w").write(body)
    report("2026-11-01-acme-director-product.md", "# Acme\nURL https://example.com/a1\nRange: 4.1 if on-site days=2; 3.7 otherwise\n")
    report("2026-11-01-beta-co.md", "# Beta\nURL https://example.com/b1\nno range here\n")
    rows = [A, C, row("Gamma", "Director", "https://example.com/g1", "3.0-3.6"), row("Delta", "Director", "https://example.com/d1", "4.0")]
    report("2026-11-01-gamma.md", "# Gamma\nURL https://example.com/g1\nRange: 3.6 if remote=yes; 3.0 otherwise\n")
    FA = [f("company:Acme", "On-site days", "2")]
    changes, skipped = tio.resolve_ranges(rows, FA, reports, today="2026-11-10")
    check("resolve: a matching value takes the first end", len(changes) == 1 and changes[0]["new"] == "4.1", changes)
    check("resolve: the appended line has date, fact, value, source and score",
          changes[0]["text"] == "Resolved 2026-11-10: on-site days = 2 (chat) → 4.1", changes[0]["text"])
    why = {c: w for c, _, w in skipped}
    check("resolve: no Range line, or no stored fact, is left as-is and says why",
          "has no 'Range:" in why["Beta Co"] and "not stored" in why["Gamma"], why)
    check("resolve: a single score is not touched", all(c["row"]["company"] != "Delta" for c in changes))
    other, _ = tio.resolve_ranges(rows, [f("company:Acme", "on-site days", "4")], reports, today="2026-11-10")
    check("resolve: a different value takes the other end", other[0]["new"] == "3.7", other)
    drift = [row("Acme", "Director, Product", "https://example.com/a1", "3.5-4.1")]
    _, sk = tio.resolve_ranges(drift, FA, reports, today="2026-11-10")
    check("resolve: a report range that differs from the tracker's is left for a new evaluation", "differs" in sk[0][2], sk)
    # apply: through write_tracker, report line appended, other columns untouched
    with open(tio.TRACKER, "w", newline="") as fh:
        w = csv.writer(fh, quoting=csv.QUOTE_ALL); w.writerow(FIELDS); w.writerows([[r[k] for k in FIELDS] for r in rows])
    r2, fl = tio.read_tracker()
    ch, _ = tio.resolve_ranges(r2, FA, reports, today="2026-11-10")
    tio.apply_resolution(r2, fl, ch)
    after, _ = tio.read_tracker()
    body = open(os.path.join(reports, "2026-11-01-acme-director-product.md")).read()
    check("resolve --write: the score is set, other rows keep theirs, the report gains one line",
          after[0]["score"] == "4.1" and after[1]["score"] == "3.7-4.1" and body.endswith("→ 4.1\n") and body.count("Resolved") == 1)
    r = subprocess.run([sys.executable, os.path.join(REPO, "tracker_io.py"), "resolve"], cwd=T, capture_output=True, text=True)
    check("resolve (dry run) runs from the command line and changes nothing",
          r.returncode == 0 and "left as-is" in r.stdout and "resolved" not in r.stdout.replace("would resolve", "")
          and [x["score"] for x in tio.read_tracker()[0]] == ["4.1", "3.7-4.1", "3.0-3.6", "4.0"], r.stdout + r.stderr)

    # ── pasted rows ──────────────────────────────────────────────────────────
    rows = [row("Acme", "Director, Product", "https://example.com/a1", "3.7-4.1", notes="old")]
    kind, got = tio.apply_pasted_row(rows, {"company": "Acme", "title": "Director, Product", "url": "https://example.com/a1",
                                            "score": "5.0", "status": "Applied", "notes": "applied via employer site", "next_action": ""}, FIELDS)
    check("pasted row: every stated field is written, a pasted score is dropped, an empty cell changes nothing",
          kind == "updated" and got["status"] == "Applied" and got["notes"].startswith("applied") and got["score"] == "3.7-4.1")
    kind, got = tio.apply_pasted_row(rows, {"company": "Beta", "title": "VP", "url": "https://example.com/b9", "score": "4.9", "status": "New"}, FIELDS)
    check("pasted row: a new row is added with a blank score", kind == "added" and got["score"] == "" and len(rows) == 2)
    check("pasted row: a column not in the header is refused", raises(tio.apply_pasted_row, rows, {"company": "X", "bogus": "1"}, FIELDS) is not None)

    # ── field-level reverts ──────────────────────────────────────────────────
    backup = [row("Acme", "Director, Product", "https://example.com/a1", "3.7-4.1", status="Evaluated", notes="n0")]
    now = [row("Acme", "Director, Product", "https://example.com/a1", "5.0", status="Applied", notes="n1")]
    rv, rf = tio.revert_fields(now, backup, ["score"], confirmed=("status", "notes"))
    check("revert: a failing score reverts only the score; confirmed fields keep the user's values",
          now[0]["score"] == "3.7-4.1" and now[0]["status"] == "Applied" and now[0]["notes"] == "n1" and rv == [("https://example.com/a1", "score")])
    now = [row("Acme", "Director, Product", "https://example.com/a1", "5.0", status="Applied")]
    rv, rf = tio.revert_fields(now, backup, ["score", "status"], confirmed=("status",))
    check("revert: a named field the user confirmed is refused, never reverted", now[0]["status"] == "Applied" and rf == [("https://example.com/a1", "status")])
    check("revert: with no field named it stops and points to restore_row", "restore_row" in (raises(tio.revert_fields, now, backup, []) or ""))
    now = [row("Acme", "Director, Product", "https://example.com/a1", "5.0", status="Applied", notes="mangled")]
    ok = tio.restore_row(now, backup, "https://example.com/a1", {"status": "Applied"})
    check("restore_row: the whole row comes back from the backup, then the confirmed fields are re-applied",
          ok and now[0]["notes"] == "n0" and now[0]["score"] == "3.7-4.1" and now[0]["status"] == "Applied")
finally:
    shutil.rmtree(T)
print(f"{'FAILED' if fails else 'passed'}: {fails} failure(s)"); sys.exit(1 if fails else 0)
