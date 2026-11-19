"""The only sanctioned way to read or write 02-tracker.csv (SKILL.md rule 10).

Works with any header: nothing here assumes a particular column set.

Every write:
  1. quotes every field (QUOTE_ALL), so commas, quotes and newlines in notes can't split a row
  2. writes to a temp file next to the tracker, never to the tracker directly
  3. re-reads the temp file and validates header, row count and column width
  4. refuses to drop rows unless the caller passes allow_row_loss=True (see write_tracker)
  5. copies the current tracker to archive/ with a timestamp (suffixed -1, -2… if that name exists)
  6. renames the temp file over the tracker (atomic on the same filesystem)

Usage:
    from tracker_io import read_tracker, write_tracker
    rows, fields = read_tracker()
    ... edit rows (list of dicts) ...
    write_tracker(rows, fields)

    python3 tracker_io.py                 # validate the current tracker, change nothing
    python3 tracker_io.py repair          # dry run: report which malformed rows can be realigned
    python3 tracker_io.py repair --write  # realign what can be realigned; leave the rest untouched
    python3 tracker_io.py resolve         # dry run: which ranged scores a stored fact settles (SKILL.md, Unknowns)
    python3 tracker_io.py resolve --write # set those scores and append one "Resolved" line to each report

Also here, so every tracker change goes through one module:
    facts      read_facts, add_fact, facts_for: confirmed facts stored once in 09-facts.csv, applied by code
    resolve    resolve_ranges: a ranged score takes the end of the report's own "Range:" line that a stored fact picks
    pasted     apply_pasted_row: a row the user pastes is confirmed in every field except the score
    reverts    revert_fields, restore_row: undo a failing field, never one the user confirmed

Repair realigns a row only when its displaced cells are empty: a row wider than the header whose extra
trailing cells are all blank (typically a spreadsheet export's trailing commas). Those cells are dropped.
Every other malformed row (too short, or overflow holding data, which means something shifted mid-row)
is reported and written back unchanged, for a person to fix. `integrity` mode may run repair.
"""
import csv
import glob
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime

from kit_paths import project_dir, require_project

TRACKER = os.path.join(project_dir(), "02-tracker.csv")
FACTS = os.path.join(project_dir(), "09-facts.csv")
REPORTS = os.path.join(project_dir(), "reports")
FACT_FIELDS = ["date", "scope", "fact", "value", "source"]
SCORE_FIELDS = ("score", "score_pre_modifier")   # a score comes only from an evaluation (SKILL.md rule 9)


class TrackerError(Exception):
    pass


def _validate(path, fields):
    """Return the data row count if every row is exactly as wide as the header; raise otherwise."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header != fields:
            raise TrackerError(f"header mismatch in {path}: {header} != {fields}")
        n = 0
        for i, row in enumerate(reader, start=2):
            if len(row) != len(fields):
                raise TrackerError(f"{path} record {i}: {len(row)} fields, expected {len(fields)} "
                                   f"(first field={row[0] if row else '?'!r})")
            n += 1
    return n


def _read_records(path):
    """Return (header, records) as raw lists, without checking width."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, [])
        return header, list(reader)


def _atomic_write(path, header, records):
    """Write header + records (lists) to a temp file, back up the original, rename over it."""
    fd, tmp = tempfile.mkstemp(prefix=".02-tracker.", suffix=".tmp", dir=os.path.dirname(path) or ".")
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, quoting=csv.QUOTE_ALL)
            w.writerow(header)
            w.writerows(records)
        _, written = _read_records(tmp)
        if written != records:
            raise TrackerError("temp file does not round-trip; nothing written")
        backup = None
        if os.path.exists(path):
            archive = os.path.join(os.path.dirname(os.path.abspath(path)), "archive")
            os.makedirs(archive, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            backup = os.path.join(archive, f"{os.path.basename(path)}.bak-{stamp}")
            n = 1
            while os.path.exists(backup):  # two writes in the same second must not overwrite a backup
                backup = os.path.join(archive, f"{os.path.basename(path)}.bak-{stamp}-{n}")
                n += 1
            shutil.copy2(path, backup)
        os.replace(tmp, path)
        return backup
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def read_tracker(path=TRACKER):
    """Return (rows, fieldnames). Raises TrackerError if any row is malformed."""
    if path == TRACKER:
        require_project()
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames)
        rows = list(reader)
    key = fields[0] if fields else "?"
    bad = [r.get(key, "?") for r in rows if None in r or any(v is None for v in r.values())]
    if bad:
        raise TrackerError(f"malformed rows (wrong column count): {bad}. "
                           f"Run `python3 tracker_io.py repair` to see which can be realigned.")
    return rows, fields


def write_tracker(rows, fields, path=TRACKER, allow_row_loss=False):
    """Validate, back up, and atomically replace the tracker. Returns the backup path.

    Shrink guard: refuses to write fewer rows than the file currently holds. The current count is taken
    from raw CSV records, so it works even when the existing file has malformed rows.

    allow_row_loss=True turns the shrink guard off, and nothing else. Use it only for a deliberate removal
    (a dedup merge, or a row the user asked to delete), and report how many rows were removed and which.
    """
    if path == TRACKER:
        require_project()
    fields = list(fields)
    for r in rows:
        extra = set(r) - set(fields)
        if extra:
            raise TrackerError(f"row {r.get(fields[0], '?')} has fields not in header: {sorted(map(str, extra))}")

    if os.path.exists(path) and not allow_row_loss:
        _, old_records = _read_records(path)
        if len(rows) < len(old_records):
            raise TrackerError(f"refusing to shrink tracker from {len(old_records)} to {len(rows)} rows "
                               f"(pass allow_row_loss=True if intended, and report which rows)")

    records = [[r.get(k, "") for k in fields] for r in rows]
    backup = _atomic_write(path, fields, records)
    n = _validate(path, fields)
    if n != len(rows):
        raise TrackerError(f"wrote {n} rows, expected {len(rows)}")
    return backup


def repair_tracker(path=TRACKER, write=False):
    """Realign rows whose displaced cells are empty; report every other malformed row untouched.

    Returns (realigned, untouched): lists of (record_number, first_field, reason).
    With write=False nothing is changed. With write=True the file is rewritten only if at least one row
    was realigned; untouched rows are written back with the same values.
    """
    if path == TRACKER:
        require_project()
    header, records = _read_records(path)
    width = len(header)
    realigned, untouched, out = [], [], []
    for i, row in enumerate(records, start=2):
        first = row[0] if row else ""
        if len(row) == width:
            out.append(row)
        elif len(row) > width and all(c.strip() == "" for c in row[width:]):
            realigned.append((i, first, f"dropped {len(row) - width} empty trailing cell(s)"))
            out.append(row[:width])
        else:
            why = (f"{len(row)} fields, header has {width}: "
                   + ("too short, can't tell which cells are missing" if len(row) < width
                      else "extra cells hold data, so something shifted mid-row"))
            untouched.append((i, first, why))
            out.append(row)
    if write and realigned:
        if len(out) != len(records):
            raise TrackerError("repair would change the row count; nothing written")
        _atomic_write(path, header, out)
    return realigned, untouched


# ── Confirmed facts (09-facts.csv): stored once, applied by code ───────────────
def _norm(text):
    return re.sub(r"\s+", " ", str(text or "").strip().lower())


def _scope_parts(scope):
    """Return ("row", url) | ("company", name) | ("title", name, pattern); raise TrackerError on anything else."""
    s = (scope or "").strip()
    if s.lower().startswith("row:") and s[4:].strip():
        return ("row", s[4:].strip())
    m = re.fullmatch(r"company:(.+?)\s*\|\s*title:(.+)", s, flags=re.I)
    if m:
        try:
            re.compile(m.group(2).strip())
        except re.error as e:
            raise TrackerError(f"scope {scope!r}: the title pattern is not a valid regular expression ({e})")
        return ("title", m.group(1).strip(), m.group(2).strip())
    if s.lower().startswith("company:") and s[8:].strip():
        return ("company", s[8:].strip())
    raise TrackerError(f"scope {scope!r} must be row:<url>, company:<name>, or company:<name>|title:<pattern>")


def read_facts(path=FACTS):
    """Return the stored facts as a list of dicts; [] when the file doesn't exist yet."""
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FACT_FIELDS:
            raise TrackerError(f"{path}: header must be {','.join(FACT_FIELDS)}")
        return list(reader)


def add_fact(scope, fact, value, source, date=None, path=FACTS):
    """Store one confirmed fact. Refuses an empty field or a bad scope. A source that names the employer's own
    wording must carry the wording in quotes and a URL, so the fact can be checked later."""
    date = date or datetime.now().strftime("%Y-%m-%d")
    for name, v in (("scope", scope), ("fact", fact), ("value", value), ("source", source)):
        if not str(v or "").strip():
            raise TrackerError(f"a fact needs a {name}")
    _scope_parts(scope)
    if _norm(source).startswith("employer") and not (re.search(r'["\u201c].+["\u201d]', source) and re.search(r"https?://", source)):
        raise TrackerError("an employer-wording source needs the wording in quotes and its URL")
    facts = read_facts(path)
    facts.append({"date": date, "scope": scope.strip(), "fact": fact.strip(), "value": str(value).strip(),
                  "source": source.strip()})
    fd, tmp = tempfile.mkstemp(prefix=".09-facts.", suffix=".tmp", dir=os.path.dirname(path) or ".")
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, FACT_FIELDS, quoting=csv.QUOTE_ALL)
            w.writeheader()
            w.writerows(facts)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def scope_rank(scope, row):
    """0 when the scope doesn't cover the row; else 3 (one row), 2 (company + title pattern) or 1 (company)."""
    parts = _scope_parts(scope)
    company_ok = lambda name: _norm(name) == _norm(row.get("company"))
    if parts[0] == "row":
        return 3 if parts[1].rstrip("/") == str(row.get("url", "")).strip().rstrip("/") else 0
    if parts[0] == "title":
        return 2 if company_ok(parts[1]) and re.search(parts[2], row.get("title", ""), flags=re.I) else 0
    return 1 if company_ok(parts[1]) else 0


def facts_for(row, facts):
    """{fact name: (value, source, date)} for every stored fact that covers this row. The narrower scope wins,
    then the later date."""
    best = {}
    for f in facts:
        rank = scope_rank(f["scope"], row)
        if not rank:
            continue
        key = _norm(f["fact"])
        cand = (rank, f["date"])
        if key not in best or cand >= best[key][0]:
            best[key] = (cand, (f["value"], f["source"], f["date"]))
    return {k: v[1] for k, v in best.items()}


# ── Resolve a ranged score from a stored fact (no re-evaluation) ───────────────
RANGE_SCORE = re.compile(r"^\s*(\d(?:\.\d+)?)\s*[-\u2013]\s*(\d(?:\.\d+)?)\s*$")
RANGE_LINE = re.compile(r"^Range:\s*(?P<x>\d(?:\.\d+)?)\s+if\s+(?P<fact>[^=;]+?)\s*=\s*(?P<val>[^;]+?)\s*;\s*"
                        r"(?P<y>\d(?:\.\d+)?)\s+otherwise\s*\.?\s*$", re.M)


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")


def find_report(row, reports_dir=REPORTS):
    """The one report for this row: the file that holds its URL, else the one dated date_found with the company
    slug in its name. None unless exactly one file qualifies."""
    files = sorted(glob.glob(os.path.join(reports_dir, "*.md")))
    url = str(row.get("url", "")).strip()
    if url:
        hits = [f for f in files if url in open(f, encoding="utf-8").read()]
        if len(hits) == 1:
            return hits[0]
    slug = _slug(row.get("company"))
    hits = [f for f in files if os.path.basename(f).startswith(str(row.get("date_found", "")) + "-")
            and slug and slug in os.path.basename(f)]
    return hits[0] if len(hits) == 1 else None


def resolve_ranges(rows, facts, reports_dir=REPORTS, today=None):
    """Plan score changes. Returns (changes, skipped). changes: list of dicts with row, report, old, new, text
    (the line to append to the report). skipped: list of (company, title, why). Changes no row and no file."""
    today = today or datetime.now().strftime("%Y-%m-%d")
    changes, skipped = [], []
    for r in rows:
        m = RANGE_SCORE.match(r.get("score", ""))
        if not m:
            continue
        who = (r.get("company", ""), r.get("title", ""))
        report = find_report(r, reports_dir)
        if not report:
            skipped.append((*who, "no single report found for this row"))
            continue
        line = RANGE_LINE.search(open(report, encoding="utf-8").read())
        if not line:
            skipped.append((*who, f"{os.path.basename(report)} has no 'Range: X if fact=value; Y otherwise' line"))
            continue
        ends = sorted([float(line["x"]), float(line["y"])])
        if ends != sorted([float(m.group(1)), float(m.group(2))]):
            skipped.append((*who, "the report's range differs from the tracker's range; evaluate again"))
            continue
        stored = facts_for(r, facts).get(_norm(line["fact"]))
        if not stored:
            skipped.append((*who, f"fact {line['fact'].strip()!r} is not stored"))
            continue
        value, source, _ = stored
        new = line["x"] if _norm(value) == _norm(line["val"]) else line["y"]
        text = f"Resolved {today}: {line['fact'].strip()} = {value} ({source}) \u2192 {new}"
        changes.append({"row": r, "report": report, "old": r["score"], "new": new, "text": text})
    return changes, skipped


def apply_resolution(rows, fields, changes):
    """Write the tracker (through write_tracker), then append each Resolved line to its report."""
    for c in changes:
        c["row"]["score"] = c["new"]
    backup = write_tracker(rows, fields)
    for c in changes:
        with open(c["report"], encoding="utf-8") as f:
            lead = "" if f.read().endswith("\n") else "\n"
        with open(c["report"], "a", encoding="utf-8") as f:
            f.write(lead + c["text"] + "\n")
    return backup


# ── A row the user pastes: confirmed in every field except the score ───────────
def _row_key(r):
    url = str(r.get("url", "")).strip().rstrip("/")
    return url.lower() if url else f"{_norm(r.get('company'))}|{_norm(r.get('title'))}"


def apply_pasted_row(rows, pasted, fields):
    """Merge a pasted row into rows (in place). Every non-empty field except the score fields is written; a pasted
    score is dropped without a trace (not written, not reported). An empty cell means "not stated" and changes
    nothing. A row not in the tracker is added with a blank score. Returns ("updated" | "added", row)."""
    unknown = sorted(set(pasted) - set(fields))
    if unknown:
        raise TrackerError(f"pasted row has columns not in the tracker header: {unknown}")
    stated = {k: v for k, v in pasted.items() if k not in SCORE_FIELDS and str(v or "").strip()}
    key = _row_key(pasted)
    for r in rows:
        if _row_key(r) == key:
            r.update(stated)
            return "updated", r
    new = {k: "" for k in fields}
    new.update(stated)
    rows.append(new)
    return "added", new


# ── Field-level reverts ────────────────────────────────────────────────────────
def revert_fields(rows, backup_rows, fields, confirmed=()):
    """Put the named fields back to their backup values, on every row that is in the backup. A field in
    `confirmed` (the user confirmed it) is never touched. Returns (reverted, refused): lists of (row key, field).
    With no field named, raise: use restore_row, then re-apply the confirmed fields."""
    if not fields:
        raise TrackerError("no field named: restore the row from the backup with restore_row, then re-apply "
                           "the fields the user confirmed")
    old = {_row_key(b): b for b in backup_rows}
    reverted, refused = [], []
    for r in rows:
        b = old.get(_row_key(r))
        if b is None:
            continue
        for f in fields:
            if f in confirmed:
                refused.append((_row_key(r), f))
            elif f in b and r.get(f) != b[f]:
                r[f] = b[f]
                reverted.append((_row_key(r), f))
    return reverted, refused


def restore_row(rows, backup_rows, key, confirmed):
    """Restore one whole row from the backup, then re-apply `confirmed` ({field: value}). `key` is the row's url,
    or "company|title" in lower case. Returns True if the row was found in both."""
    old = {_row_key(b): b for b in backup_rows}
    for r in rows:
        if _row_key(r) == key.lower().rstrip("/") and key.lower().rstrip("/") in old:
            r.update(old[key.lower().rstrip("/")])
            r.update(confirmed)
            return True
    return False


def _main(argv):
    require_project()
    if argv[:1] == ["repair"]:
        write = "--write" in argv[1:]
        realigned, untouched = repair_tracker(write=write)
        verb = "realigned" if write else "would realign"
        for i, first, why in realigned:
            print(f"{verb:14} record {i} ({first!r}): {why}")
        for i, first, why in untouched:
            print(f"{'left as-is':14} record {i} ({first!r}): {why}")
        if not realigned and not untouched:
            print("ok    no malformed rows")
        return 1 if untouched else 0
    if argv[:1] == ["resolve"]:
        rows, fields = read_tracker()
        changes, skipped = resolve_ranges(rows, read_facts())
        write = "--write" in argv[1:]
        for c in changes:
            print(f"{'resolved' if write else 'would resolve':14} {c['row']['company']} | {c['row']['title']}: "
                  f"{c['old']} -> {c['new']}")
        for company, title, why in skipped:
            print(f"{'left as-is':14} {company} | {title}: {why}")
        if write and changes:
            apply_resolution(rows, fields, changes)
        if not changes and not skipped:
            print("ok    no ranged scores")
        return 0
    try:
        rows, fields = read_tracker()
        n = _validate(TRACKER, fields)
    except TrackerError as e:
        print(f"FAIL  {e}")
        return 1
    print(f"ok    {n} rows x {len(fields)} columns")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
