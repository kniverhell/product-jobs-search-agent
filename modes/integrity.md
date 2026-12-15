# Mode: Integrity Check

Run monthly, or whenever the tracker feels off.

**Auditing a change?** Before the steps below, run `python3 "<kit>/audit_checks.py" diff` first. If it says DATA-ONLY, the exact checks are done and no model audit of rules is needed; if not, audit only the files it lists as needing the model. Once that audit passes, run `python3 "<kit>/audit_checks.py" baseline` so the next `diff` can see changes to your gitignored rule files.

0. **Tracker shape** — run `python3 "<kit>/tracker_io.py"`. If it fails, run `python3 "<kit>/tracker_io.py" repair` to see which rows can be realigned, then `repair --write`. Report every row it leaves as-is; those need a person.
1. **Dedup** — same company + similar title within 30 days is one role. Merge, keep the earliest `date_found` and the richest notes.
2. **Status normalization** — every row uses exactly the canonical statuses in `SKILL.md`. Fix anything else.
3. **Orphans and reports** — a `reports/` file with no tracker row, a tracker row at `Tailored` with no file in `tailored/`, a slug that doesn't match across folders. Fix or flag. A report passes if it has the seven blocks, or, for a role below 3.5, the five-field short report (role row, score, the rule line with `file:line`, the resolving question if any, one line why). A ranged score with no `Range:` line in its report is flagged.
4. **Staleness** — anything at `New` for over 14 days is either evaluated now or moved to `Passed`. A backlog of unevaluated roles is the thing that quietly kills a search.
5. **Liveness** — check whether each open role's posting is still up. **Gone means** the employer's own page says the role is closed, or the posting itself returns not found (404), or the board's listing no longer has it. A 403, 429, challenge page, timeout or connection error is `not verified: refused`, never gone: leave the status and `posting_closed_on` as they are and list the role as unverified. This is the one home for what "closed" means; other modes point here. If it's gone: a role never applied to (`New`, `Evaluated`, `Tailored`) becomes `Expired`; a role you applied to keeps its status and gets today's date in `posting_closed_on`.
6. **Ghost jobs** — a posting seen three or more times across scans over months is a ghost. Note it in `03-portals.md` and stop surfacing it.
7. **Proof-point drift** — any number appearing in a `tailored/` file that isn't in `06-proof-points.md`, or that violates a standing constraint in `06-proof-points.md`. In a `-negotiate` file the offer and market numbers are the user's or research, not claims; check only claims about the user's experience. **Report this loudly.** A number that crept in without provenance is the one that blows up in an interview.

**Reverts are field-level.** When a check fails, revert only the failing field or fields (`revert_fields` in `tracker_io.py`), never a field the user confirmed: a failing score reverts only the score. If a check cannot name the field, restore the row from the `archive/` backup, then re-apply the confirmed fields (a pasted row's fields, a status the user stated, a stored fact in `09-facts.csv`).

Report only what changed and what needs a decision. If everything's clean, one line saying so is the whole report.
