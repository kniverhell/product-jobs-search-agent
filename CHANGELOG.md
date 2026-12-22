# Changelog

Every release bumps `version` in `.claude-plugin/plugin.json` and adds an entry here, in the same commit. Installed
copies update only when the version changes.

## 1.6.3 (2026-12-22)

Label guard reads search replies properly; the README leads with what the kit is for.

- label guard: a search reply is read as JSON, one thread at a time, instead of matched as text. A reply split across
  text blocks keeps all its IDs; a cut-off reply keeps only the threads that read in full; a thread with no message list
  records nothing, not even its own ID; text shaped like an ID in an email subject is no longer recorded. The label
  check, the blocked tools and failing closed are unchanged. Tested on fictional replies, not against live Gmail.
- Not applicable, checked and left alone: a second search erasing the first one's IDs (they already added up; now pinned
  by tests); the order of a cap on roles per discover run (the kit has no cap and carries nothing over).
- README: the pitch and what the kit costs to run come before the install steps; "no subscriptions" is now "no
  subscription beyond Claude".
- gitignore: `.env` and `.env.*` are ignored in the kit and in new project folders. Setup never edits an existing
  `.gitignore`; it lists the missing lines.

## 1.6.2 (2026-12-17)

Four lessons from unattended `discover` runs elsewhere, each checked against the kit as it is.

- discover: the Gmail calls are given exactly. `search_threads` and `get_message` are called with exactly the listed
  arguments and nothing else added (no `view` or other option). A refused call is retried once exactly as written, then
  reported; the query is never reworded to get around the label guard. The guard itself is unchanged.
- Not applicable, checked and left alone: scheduled runs writing inside `.claude/` (the kit writes only under the
  project folder's `inbound/`, which is gitignored; the label guard's state file is written by the hook in a temp
  folder); saving fetched mail word for word (the kit never stores an email body; its parser reads only `.eml` files);
  a smoke test that writes a probe file (the kit has no scheduled-discover smoke test).
- Tests: the exact-call wording; no kit file names a path under `.claude/`; `git add -A` never stages `inbound/`.

## 1.6.1 (2026-12-15)

Workday lesson: name the scanner honestly first; a refusal that survives that is a block; a refusal never means closed.

- scan: an honest scanner name. `scan.py` now sends `job-search-agent-scan/<version> (personal job search script)` in
  place of `Mozilla/5.0`, which half-presented the script as a browser. It identifies no user. A Workday tenant that
  refused a browser-like name for a week answered the same request under an honest one. Tested against a Greenhouse, an
  Ashby and a Lever board: all read.
- scan: a refused fetch (HTTP 401, 403, 429, a challenge header or a challenge page) is reported as
  `not verified: refused`; a timeout, connection error or other HTTP error as `not verified: ...`. Only HTTP 404 and 410
  say a thing is not there.
- Workday refusals, in order: first make sure the scanner names itself honestly (a script claiming to be a browser can be
  refused for that alone). If it is still refused while a browser loads the same page, treat it as a block, not a rate
  limit, with no workarounds. No pacing, retries, copied cookies, borrowed browser name, browser-like
  handshake, proxy or scheduled browser. Mark the board blocked to scripts in `03-portals.md`, open it by hand, or use
  the employer's job-alert emails. To verify a Workday posting you cannot fetch, ask the user to paste the page. The rule
  is in `modes/scan.md`; `templates/03-portals.md` and a new row in the `SKILL.md` routing table point to it, so a
  plain question about a refusal reaches it.
- A refused fetch never marks a posting closed. `integrity` step 5 is the one home for what gone means (the employer's
  own page says closed, the posting returns 404, or the board's listing no longer has it); `scan`, `evaluate` and
  `discover` point there.
- audit (corrections to 1.6.0): `audit_checks.py diff` could not see the gitignored rule files in a project folder and
  said NO CHANGES after an edit. It now compares their hashes with `.audit-baseline.json`, written by the new
  `baseline` command after an audit passes; with no baseline it never says NO CHANGES. `config.md`, `03-portals.md` and
  `04-queries.md` are rule files (the test for any file: does changing it change what is found or how it scores?). The
  coverage check strips markdown bold before matching.
- negotiate (correction to 1.6.0): the prep file goes to `tailored/YYYY-MM-DD-company-slug-negotiate.md`, so the claims
  check covers it, and committing follows `SKILL.md` rule 12 like every mode: the one-off exception is removed.
  `integrity` step 7 says offer and market numbers in a negotiate file are not claims.

## 1.6.0 (2026-11-19)

- audit: exact checks are now code. New read-only `audit_checks.py`: `diff` says whether a change (working tree,
  `--staged`, or a rev-range) touched only data files (tracker, facts, reports, inbound, tailored, sent and the notes
  files) or which files need the model; an unrecognized file is never called data. `coverage <file>` checks the scout's
  coverage line is present and adds up (queries run against listed, the not-run part, verified + dead = candidates, every
  source named). `SKILL.md` rule 18 now says so, `integrity` runs `diff` first, and `modes/scan.md` points to
  `coverage`. The auditing model reads only rule changes, where judgment is needed.
- negotiate: an offer, including pre-offer numbers the user reports, is tested on total annual pay (base plus annual
  bonus, never a one-time sign-on); postings are still tested on base. New *Facts first* section before Research: the
  user's numbers are the offer, implications are read and not asked again, and the six missing items (bonus annual or
  sign-on; office days and which office; title; start date; written or verbal; deadline) are asked once in one message.
  New Prep bullet, *First-year bonus timing*. New *Output* section: save the prep as a dated
  `reports/…-negotiate.md`, run the claims check, commit it locally as data (never a push); rule 12 names this one
  exception to "committing to any repo", and `integrity` does not require seven blocks of a negotiate file.

## 1.5.0 (2026-11-19)

Ten lessons from live use, each written into the rule it corrects.

- `SKILL.md` rule 12: when a rule blocks part of a request, try once: name the rule (file and line), list the answers it
  accepts, say the one given doesn't qualify, do the allowed part, queue the rule change in `TASKS.md`, never ask the same
  thing twice. Every question to the user says what the thing is, gives an example from their data and says what the
  answer changes. A status the user states in words naming the company and role is committed as data right away.
- Confirmed facts are stored once. New `09-facts.csv` (`date,scope,fact,value,source`; scope is one row, a company, or a
  company plus a title pattern); `tracker_io.py` applies a fact to every matching row (`read_facts`, `add_fact`,
  `facts_for`). No session asks for a stored fact. The employer's own wording counts as a source, saved with the wording
  and URL. Setup creates the file and both gitignores list it.
- A score range records what resolves it: one line, `Range: X if fact=value; Y otherwise`, in the report.
  `python3 tracker_io.py resolve [--write]` sets the score to the matching end and appends `Resolved <date>: fact = value
  (source) → score` to the report. No re-evaluation; rule 9 names this as the one code path that may set a score.
- A row the user pastes is confirmed in every field except the score, which is ignored silently (`apply_pasted_row`).
- Reverts are field-level (`revert_fields`, `restore_row`): a failing score reverts only the score, and a field the user
  confirmed is never reverted. `integrity` says so.
- Output rules the agents must follow live in the skill and mode files; memory only points to them (rule 16).
- The Blocked on me · Changed · Found headings now end every session or run report, however short (rule 13).
- scan: a shortfall with full coverage is supply, not a defect (`not enough roles: 0 (supply: N delivered, coverage
  complete)`); it counts as an issue only when boards read < boards listed or searches run < searches listed.
- evaluate: a role that cannot reach 3.5 gets a five-field short report (role row, score, the rule line quoted with
  `file:line`, the resolving question, one line why); `integrity` accepts it. Postings that passed the screen but were
  shell pages or too long to read go on one line in Found, `You open these yourself:`, and are not an issue.
- scan.py: an optional `country: US` line in the `scan-screen` block turns on a location keep-list. Kept: a state name
  or code, "City, ST", a major city on its own, remote with the US or no country named. Everything else drops; a code that
  is also a country code (CA, DE, IN) next to a known foreign city still drops. "N Locations" and empty locations are
  kept and flagged for the scout. Without the line, nothing changes. Only `US` is built in; another value stops the scan.

## 1.4.3 (2026-11-09)

- scoring: the "Titles lie" rule is now in `SKILL.md`, where the agent reads it when it scores. Level fit comes from what
  the JD says the role owns (search for `reports`, `team of`, `mentor`, `recruit`), never from the title; a JD with none
  of those signals leaves Level fit Unknown instead of assumed; the posted comp band is a check, not a substitute.
  Before, the rule lived only in the README, so a "Director" title on an individual-contributor role, or a "Principal"
  role with no reports, could still score as leadership. No code changed.

## 1.4.2 (2026-11-09)

- scan: a posting-age window. `lookback days: N` in the `scan-screen` block of `01-target-roles.md` (whole number, at
  least 1; missing means 8, so existing files keep working; added to the template). Each board shows postings up to the
  larger of that number and the days since the board's last successful read, plus one, so a repeat scan stops re-showing
  old postings, and a new board, a board that failed last time, or a long gap between runs still shows its backlog. A
  board with no recorded read has no age limit.
- The last successful read of each board is kept in `inbound/scan-state.json` (gitignored with `inbound/`), written only
  after a scan completes; a failed board keeps its old date. If the file is missing but an earlier scan-candidates file
  exists, that file's date is used for every board and the scan says so. A same-day rerun returns the same list as that
  day's first run.
- `python3 scan.py --since N` and `--all` change one run only; the setting is untouched. A `--since` run narrower than a
  board's own window does not move its read date.
- A posting with a missing or unreadable date is kept, flagged `undated, kept` when a window applies, and counted. The age
  filter runs after the title screen, comp floor, retirement and probation promotion, so those are unchanged. The scan
  summary and coverage line report how many were dropped by age and how many were kept undated, and say when a run has
  no age limit and why.

## 1.4.1 (2026-11-04)

- interview: a prep request with a round now gets an intake first, asking only for what is missing: the resume (the
  version in `sent/` first), the JD, and the interviewer's name. A declined or missing item stays `[UNKNOWN]` with the
  question that resolves it, and nothing is invented. Interviewer background still comes only from what you paste.
  The answers stay in chat. With an item missing it asks and stops; sections come after your answer.
- A request that mentions interview prep now goes to interview mode's sort first, even if it also asks for a lookup of a
  person, so the lookup rule applies (no search, ask for a paste, stop) instead of the request being answered as a
  contact request.

## 1.4.0 (2026-11-02)

- New `discover` mode: reads your labeled job-alert emails (Gmail connector, read-only, one label; or `.eml` files),
  finds the employers' public boards, and adds them to `04-queries.md` on probation. A company whose board can't be
  confirmed goes to the watchlist as `alerts-only`. Detection is code: at most 3 slug candidates, and the board must
  confirm the company.
- `scan-boards` lines take two optional fields, `status` (`active`, `probation`, `paused`) and `source`. Three-field
  lines still work. Probation boards become active after a scan reads real listings. Boards added from alerts that show
  no role passing the screen after 30 days are proposed for retirement; nothing retires on its own.
- After a rejection the mode asks: keep scanning, pause 90 days, or remove. No answer changes nothing. Pause is a label:
  the board is still scanned and its roles show `paused: rejected <date>`. Remove adds the company to the no-go list and
  stops scanning it. `scan.py decide` applies the answer.
- New hook `label_guard.py`: mail searches must AND `label:<alerts_label>` with the rest (no `OR`, groups, other labels);
  reads by ID are allowed only for IDs a label-scoped search returned in the session. New `config.md` field
  `mail_connector` names the mail server; the hook guards every tool on it and allows only `search_threads`,
  `get_thread` and `get_message`. A mail search or read tool on any other server is blocked, and with the field blank
  the Gmail route is off (`.eml` only). `mail_connector` takes a comma-separated list, because one connector can have
  a different server name in the desktop app and the command line. Tested against the real Gmail connector in the
  command line: an unlabeled search and a read of an unreturned ID are blocked, and a labeled search and a read of its
  result go through. Not tested in the desktop app (see README).
- The alert parser reads the plain-text digest layout (title, company, location, badge lines, "View job"), decodes
  quoted-printable, takes the date from the `Date` header, and notes when a digest's job count differs from the roles
  it lists.
- `scan.py` gains `alerts`, `parse-alerts` and `decide`. `config.md` gains `alerts_label`.

## 1.3.2 (2026-10-29)

- fill: never on linkedin.com, including Easy Apply. LinkedIn's terms prohibit automated actions on its site, so the
  agent stops before running anything there and you fill those forms yourself. This is an instruction, not an enforced
  block.

## 1.3.1 (2026-10-27)

- interview: the request is sorted before any prep. A lookup-only or side request is refused (ask for a paste, no prep
  sections); a prep request with no round named gets one question; a prep request with a round gets that round's
  sections only. Before, a lookup-only request could produce a blended prep with sections the round doesn't get.
- interview: prep goes to chat. A file is written only when you ask, to a path you name.

## 1.3.0 (2026-10-26)

- interview: each round now lists the sections it gets, and only those are produced (a recruiter screen no longer gets
  hiring-manager material).
- interview: new content by round. Screen: screening answers anchored to your own comp floor, unstated items left
  `[UNKNOWN]`. Hiring manager: a pain-to-asset map (a partial match is never upgraded to strong) and up to three delivery
  scenarios from your own ledger and story bank, a missing metric marked and never invented. Panel: persona strategy per
  interviewer or role type, built only from what you paste. Executive or final: a 60–90 second positioning narrative and
  up to five labeled domain notes. Every round: a checklist (numbers to memorize with status, claims that break under
  follow-up, trap answers, next 48 hours) and a practice loop that cuts your pitch without adding claims.
- interview fix: a resume figure that conflicts with a Derived ledger figure is flagged and the Derived figure is
  offered with its arithmetic, instead of dropping both.

## 1.2.0 (2026-10-26)

- interview: prep is now by round (recruiter or coordinator screen, hiring manager, peer or panel, executive or final),
  so depth matches what that person decides.
- interview: sources are ranked JD, then your proof-point ledger, then your resume (checked against the ledger);
  anything else is a claim. Unverified facts, yours or theirs, are labeled and turned into a question to ask.
- interview: anchors for the call come from the ledger with their status; interviewer research is pasted in by you,
  never looked up by the agent.

## 1.1.2 (2026-10-22)

- contact: LinkedIn searches are always done by the user by hand; the agent never opens or reads LinkedIn.
- scan: neutral wording for a rate-limit failure note.

## 1.1.1 (2026-10-20)

- The scope guard no longer splits a command at parentheses, semicolons or pipes inside quotes, so a block names the
  right command (before, `python3 -c 'print(1)' > /x` named a stray quote). Command substitution inside double quotes
  is still checked.
- README: start every session in your project folder.

## 1.1.0 (2026-10-20)

- New scope guard hook: in a job-search project (a folder with `.job-search`), Read, Glob, Grep, Write, Edit and
  NotebookEdit are limited to the project folder and the kit, and so is every path in a Bash command, including
  redirect targets. `locate` and `mdfind` are blocked. Scratch files are allowed only in this project's own
  `/private/tmp/claude-<uid>/<slug>/` folder.
- Fails closed with a message if it cannot check a call. Other folders are untouched.
- Known gap: paths built inside `python3 -c`, scripts or shell variables are not seen.
- Run `claude plugin update` to get it.

## 1.0.0 (2026-10-20)

First plugin release.

- Install with one command; say "run setup" in an empty project folder to create your files from templates.
- Your data lives in your project folder (marked by `.job-search`), never in the plugin's folder. Scripts stop with
  "run setup" anywhere else.
- Hooks ship with the plugin and check themselves: the push privacy check runs only once `.privacy-patterns` has
  terms, and the fill-mode script guard only in a folder with `application-profile.md`.
- `scan.py` reads its screen and boards from your `01-target-roles.md` and `04-queries.md`; it holds no settings.
- One command per mode (`/job-search-agent:setup`, `:scan`, `:evaluate`, `:triage`, `:fill`, `:track`, `:review`, …). In a job-search folder, a SessionStart hook tells each session where the kit is and to never search outside the project and the kit.
- Tests in `tests/` (fictional data only): `bash tests/run_all.sh`.
- Modes: scan, evaluate, tailor, cover, contact, deep, email, interview, negotiate, survive, integrity, triage,
  friction, fill, setup, and the weekly review.
