# Mode: Scan  (query-led)

Find roles by **position, not by company**. The query is the input; the employer is the output.

## Order of operations

**1. Run the queries.** Work `04-queries.md` — Tier 1 always, Tier 2 when Tier 1 is thin, Tier 3 geography every run. Record which queries ran; they get performance-tracked.

**2. Discovery produces candidates, never results.** Every hit is an unverified claim. Google's cache and every aggregator go stale in both directions — dead reqs stay indexed for months, live ones get marked closed on old scrapes.

**3. Verify every candidate on the employer's own ATS.** Confirm: the page loads as a specific req, not an index or redirect · title and location match · a live application mechanism exists · no closure language · capture the posted date.

Reject if it 404s, redirects to a careers homepage, is absent from the employer's board, or exists only on an aggregator. **No `verified_on`, no report.** A fetch the employer refuses is neither a reject nor a closure: it is `not verified: refused` (Workday rule below; closed means what `integrity` step 5 says).

A posting that passed the screen but is a shell page (renders no JD text) or too long to read is not rejected and not an issue: list it on one line in **Found** headed `You open these yourself:`, with company, title and URL.

**A posting whose location reads only "N Locations" is kept by the location screen** (`scan.py`, `country:` in the `scan-screen` block). Open it and read the real locations before scoring: drop it only if none is in the target country.

### ⚠ Aggregator metadata is wrong in every field

LinkedIn, Indeed, Glassdoor, Built In and the rest are discovery tools only. In live use, every field has been observed wrong:

| Field | Observed |
|---|---|
| **Posted date** | "Reposted 3 days ago" on the aggregator; the employer ATS showed the req first posted 80 days earlier. It closed four days later. |
| **Location** | Aggregator listed one city; the employer posting listed three, including one within commuting range. |
| **Work arrangement** | Aggregator listed a city; the role was fully remote, a 0.8-point swing on the top-scored role. |

**Rule: title, location, work arrangement and posted date come from the employer's own posting**, never from an aggregator, a search snippet, or a LinkedIn card. If the employer's posting can't be reached, record the field as `UNKNOWN` and mark the score provisional. An `UNKNOWN` that resolves later is cheap; a wrong value that looks certain costs roles.

### LinkedIn: read it the way it actually renders

- **Zero is zero.** When a search has no results, LinkedIn shows "No matching jobs found" and fills the page with "jobs you may be interested in". Count that query as **0**. Never count the padding as hits.
- **Background tabs render ~7 cards.** A LinkedIn results list opened in a background tab renders only about seven result cards, however many results it says it has. Read titles from each job's own page (`/jobs/view/{id}`), not from the list.
- **Terms of use.** LinkedIn's terms restrict automated access. Keep LinkedIn reading user-initiated, low volume, and in your own logged-in browser. No scripted crawling, no scheduled runs against it.

### ⚠ Verification rules learned the hard way

Each rule below came from a real miss. Apply them during step 3, before a role reaches the report.

- **"Updated" dates aren't repost dates.** Board metadata like Greenhouse `updated_at` moves on any edit. Only a newer *publish* date on the employer's board resets the staleness clock; otherwise score it as a fork. *Failure: a 116-day-old posting showed "updated today", which would have silently erased a hard staleness blocker.*
- **Dedup on employer req ID and URL, not only on title.** A role you "found" may be one you already passed on under a mistranscribed title. *Failure: a tracker row said "Program Manager" where the employer said "Product Manager"; the same req came back as new three weeks after it was passed on.*
- **Get the employer URL from the job board's "Apply on company website" link.** Unwrap the redirect's `url` parameter and read the host and path. Don't guess ATS tenant or site names. *Failure: guessed Workday tenant names returned nothing, so a live posting looked unverifiable; the Apply link named the exact tenant, site and req ID.*
- **A branded careers site can front a readable ATS.** When a careers domain isn't Greenhouse, Ashby or Lever, look in its page source for the apply URL; it often names a Workday tenant whose JSON endpoint is readable. Record it in `03-portals.md`. *Failure: an employer was logged as unscannable because its careers domain was custom; its apply links pointed at a Workday tenant readable with plain curl.* Some tenants have since started refusing scripts: next rule.
- **A Workday site that refuses a script's first request: two steps, in order.** The answer is HTTP 429 or a challenge page while a browser loads the same page on the same machine and network.
  1. **Name the scanner honestly first.** A script that claims to be a browser but doesn't behave like one can be refused for that reason alone; one Workday tenant refused a browser-like name all week and answered the same request under an honest one. `scan.py` already does (`USER_AGENT`); check any other script you run.
  2. **Still refused under an honest name: it is a block on scripts, not a rate limit.** Don't add pacing, retries or narrower filters, and don't work around it: no copied browser cookies, no borrowed browser name, no browser-like TLS handshake, no proxy, no browser driven on a schedule. Mark the board in `03-portals.md` as blocked to scripts, then open it by hand, or use the employer's own job-alert emails (`discover` reads them from the alerts label).

  To verify a Workday posting you cannot fetch, ask the user to open the link and paste the page; never retry, never try another client. The role is `not verified: refused` until they do.
- **Scan the employer's board for sibling reqs.** When verifying a role, look for others on the same team at a different level. *Failure: an application went to a senior IC req open ten months while the same board carried a people-leading req on that team, three weeks old and a better level match.*
- **Search the board by function, not title, for "unlisted" or "pulled" roles.** Read every director-level JD; big employers post under generic titles, and one req can carry several openings. *Failure: a referred role looked unlisted but was live under a generic product-manager director title, with the specific opening described only in the JD body.*
- **A referred role can outlive its public posting.** When a referred role's page disappears (closed as `integrity` step 5 defines it; a refused fetch is not that), record `posting_closed_on`, keep the referral path open, and ask the referrer whether it's still active internally. Keep searching the board under its functional label. *Failure: none yet; recorded so a 404 isn't treated as a dead lead.*
- **Collapse a board to distinct titles before counting new roles.** Group postings by title and count locations per title, and report both numbers ("postings: N · distinct titles: M"). A large gap means cloned evergreen listings: run the legitimacy check on them. *Failure: a board that looked like ten new PM roles held 1,143 product postings but only 65 distinct titles, each cloned across 20–44 countries.*

### Tool behaviour

- **Pace aggregator page loads.** One query every few seconds, reading the rendered results. Never call an aggregator's unauthenticated data endpoint in a loop from the logged-in page. *Failure: rapid repeated requests to one job site triggered a temporary rate-limit lockout mid-scout.*
- **Test scanner changes against saved output; run the live scan once per cycle.** Repeated live scans trigger rate limits at job-board hosts, and fetching several pages in parallel makes it worse. *Failure: several live reruns in one hour made three large boards return rate-limit errors (reported as unread, as designed).*
- **Browser-tool output filters can block text that looks like `key=value`.** Print extraction results as plain lists, with no `=` and no ids glued to query-like strings. *Failure: an extractor printing "none=false" was blocked twice as cookie/query data, costing two query runs.*

**4. Watchlist pass.** After the queries, check the ~15 employers in `03-portals.md` worth knowing about within days. Depth, not discovery.

**5. Then score.** Drop anything already tracked (fuzzy match). Apply hard blockers, the legitimacy check, staleness, the location modifier from `01-target-roles.md`. Surface nothing below 3.5 post-modifier — **except a forked score whose upper bound clears 3.5, which surfaces as a range with the resolving question.**

**6. Save and record.** Full JD to `inbound/`, with source URL, verification date, and **which query found it**. Tracker row as `New`. If Sheet sync is on, read the Sheet before writing: pick it by title pattern and newest `modifiedTime`, never a stored file ID, and report which Sheet you chose with its title (`SKILL.md` → *Google Sheets sync*).

## Reporting — coverage first, always

Open with the denominator. It counts **every query in `04-queries.md`** and **every source**: LinkedIn, the ATS API script (`python3 "<kit>/scan.py"`, run from the project folder; it reads the `scan-screen` block in `01-target-roles.md` and the `scan-boards` block in `04-queries.md`), Workday `site:` queries, and the watchlist. Name whatever wasn't run. `python3 "<kit>/audit_checks.py" coverage <report>` checks this line exactly.

> `Queries run: 12 of 16 (not run: Q10–Q13, geography). Sources: LinkedIn ✓ · scan.py ✓ · Workday site: ✗ not run · watchlist ✓. Candidates: 31. Verified live: 12. Dead or unverifiable: 19. Above threshold: 4.`

When a board's postings are counted, give distinct titles too (see *Collapse a board to distinct titles*).

**Age window.** `scan.py` shows each board's postings only up to an age limit: the larger of `lookback days` (in the
`scan-screen` block, default 8) and the days since that board's last successful read, plus one. So a repeat scan does not
re-show what you have already had a chance to see, and a new board, a board that failed last time, or a long gap shows
its backlog. Put its numbers in the coverage line: `scan.py ✓ (age window 8 days; dropped by age 14; undated kept 1)`.
A posting with no readable date is kept and flagged, never dropped. `--since N` and `--all` change one run only.

**On a run with no age limit** (the first run, `--all`, or no board with an earlier read), say so and **show the
candidate count before reading any posting**: the list is the whole board, not the new part of it.

**A shortfall with full coverage is supply, not a defect.** Delivering fewer roles than the target counts as an issue only when boards read < boards listed or searches run < searches listed. Otherwise report `not enough roles: 0 (supply: N delivered, coverage complete)`.

Never report an absence without it. "The market is quiet" after running three queries is not a finding, it is an unread report — and the difference between a quiet market and an unread one is the entire value of the scan.

Name any query that could not run and why.

## Then the table

At most ten, best first: Company | Title | Score | Location tier | Posted | Why you'd win it | Link.

**Flag any employer not previously seen.** That is the query-led approach working — a company-led scan structurally cannot surface one, and these are the roles the old approach misses.

## After the run

Update the run and qualifying counts in `04-queries.md`. A query with zero qualifying roles across six runs gets rewritten or retired.

If a qualifying role arrives from outside the query set — a recruiter, a referral, something spotted manually — **work out which query would have caught it and add that query.** That is the mechanism by which this file improves rather than freezing.

## Tuning the title screen

`scan.py`'s title screen (the `scan-screen` block in `01-target-roles.md`) is a pattern plus exclusions plus core-phrase precedence: an include word, an exclusion list, and a short list of core phrases that beat an exclusion. Change one piece at a time, and measure each change on a saved scan output: rows before and after, titles added, titles dropped. List every dropped title before keeping a change. *Failure: an exclusion list removed real leadership titles because a department word appeared in them; it was only noticed by listing every dropped title.*

## When coverage is thin

Coverage is thin only when boards read < boards listed or searches run < searches listed (a shortfall with full coverage is supply; see *Reporting*), or when the user asks for more. Then widen in this order, and say which lever was pulled:
1. Tier 2 queries
2. Geography tiers not yet run
3. Threshold to 3.2 **for one run only**, labelled

Never quietly relax the standard. Announce it, run it, restore it.
