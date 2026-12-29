---
name: aios-ui-dashboard-fix
description: Find and fix every problem in an existing dashboard - false or contradictory numbers, no clear priority, block order, uneven layout, missing states, accessibility, responsive - and prove it with before and after shots. Explicit invocation, /aios-ui-dashboard-fix [route or URL].
disable-model-invocation: true
---

# aios-ui-dashboard-fix

One order: fix this dashboard. It covers everything, structure included, so running it is the approval to reorder, merge,
restyle and drop blocks. Do not stop to ask between phases. With no argument, take the project's main dashboard (the
signed-in home or admin route); ask only if two routes fit equally.

`dashboard-design` says what a good dashboard is, `saas-data-trust` what an honest number is. Load both; this file is only
the flow. Work files go in a folder outside the repo, called `$W` here.

## 1. Baseline

- Read the page, its widgets, the query and server code behind each number, `DESIGN.md` / `PRODUCT.md`, and its tests.
- Save a way back: `git status --short > $W/before.status` and `git diff HEAD > $W/before.patch` (empty on a clean tree).
  No commit, branch, stash or worktree; files that already have the user's changes keep them.
- Before running any test, look at which database the suite writes to: many load `.env`, and one `delete from` in a test
  empties the user's own data. Point every database URL at a disposable one (the project's e2e harness often makes them),
  record the project's typecheck, lint and test results as the baseline, and drop what you created at the end.
- Run the app the project's own way, preferring its test or sample-data mode to a real database. Sign in with the project's
  seed account when there is one. In sample mode check that every number comes from the sample: one widget reading the
  real database makes a contradiction that is not in the product.
- Take the before shots: `redline.py <url> --out $W/before` at 1440 and 1280 (`dashboard-design`), and
  `aios-ui-verify`'s `scripts/verify.py` (with `--axe <axe.min.js>` when the project has no axe-core; without one, report
  accessibility as not checked). If cards carry no `data-card` or `data-slot="card"`, pass `--card`.
  For a page behind a login, save the session with Playwright's `context.storage_state(path=...)` and give both scripts
  `--storage-state`.
- Write `$W/states.py` once, and use it before and after: a Playwright script that intercepts the dashboard's data request
  with `page.route` and takes one shot per state. Match on the URL's pathname: a `**/api/...` glob also catches the dev
  server's own modules. A page with several requests gets one state per request that fails.

  | State | Answer the request with |
  |---|---|
  | loading | nothing |
  | failed | `route.abort()` |
  | stale | the real answer first, then `abort()` on refresh |
  | calm (nothing waiting, the rest normal), empty, one row in every list, no permission, fewer than last period, ten times the data with very long names | the real answer, edited |

## 2. Problem list

Write `$W/problems.md` before changing code. One row per problem: number, what is wrong, evidence (`file:line`, a
measurement or a shot), fix, status. Go through all six groups, and write "none found" for an empty one:

| Group | Look for |
|---|---|
| 1. Truth | A failed or forbidden load shown as `0` or as empty; wrong unit, period or comparison; ordinary variation told as a rise or a fall; totals that do not match their parts; sample data in production |
| 2. Priority | No summary line; no hero, or several; what waits for a decision is not in the first screen; queue rows nobody has to act on, or whose link does not lead to the fix (open every one); setup or marketing links above data |
| 3. Structure | Blocks that answer no question, or the same one twice; a page over two screens; rows and numbers that open nothing; no action where the decision is; an empty slot of the page plan that step 1's question needs |
| 4. Layout | Every redline FAIL, measured against the project's own spacing token (it wins over the reference's 16); values outside the project's tokens; hand-written parts its library already has |
| 5. States | Loading that shifts the layout, empty, the calm day, failed with a retry (a section that just disappears has failed silently), partial permissions, ten times the data |
| 6. Access | Every verify failure; keyboard and focus; names for icons and charts; state told by colour alone; rows that move on refresh; reduced motion; 375, 768 and 1024 px; dark theme; every language |

Scope is the dashboard page and what feeds it. A problem in the shared shell (sidebar, bell, header) is fixed when it
misstates the dashboard's data; any other is a row closed as "left: shell".

## 3. Plan

Write the page plan of `dashboard-design` (job, blocks, box plan with its sums) in `$W/plan.md`, using the data the server
already returns. Show it in one message and go on. A number that needs a new query is added when it reads data the app
already stores and passes the same permission check; anything else is listed as "needs data", never invented.

## 4. Fix, in this order

Truth, then structure and priority, then layout, then states, then access: a page that looks right with a wrong number is
worse than before. Use the project's components and tokens (`rules/always_do.md` rule 27) and its translation files, every
language. Update the tests that describe the old page and add one for each Truth and States fix. Removing a block from the page never
deletes its route: check that it is still reachable, or keep a link.

## 5. Prove

- In parallel: `redline.py` at 1440 and 1280 into `$W/after`; `verify.py`; the project's own typecheck, lint and tests.
- `$W/states.py` for every state at 1440 and 375, then the normal and the ten-times state in dark, at 768 and 1024, and in
  the language with the longest words. This is where most hidden faults show.
- A failure that is the same before and after and comes from the environment (a refused port, a missing key) is "left:
  environment", with both reports as proof.
- Open the shots. Answer from the first screen alone: what happened, what needs me, what do I press.
- Give the before and after shots, the plan and the changed files to the `ui-reviewer` agent, cold. Its blockers and majors
  become new rows. Send it the new shots once more only if it found a blocker; check fixed majors yourself.

Go back to phase 4 while a row is open, three rounds at most. A rule about who may read what is not a design fix: leave
it, and put it first in the report. A row closes as **fixed** (with its proof), **needs data**, or **left** with the
reason. Never close one because the code changed: close it because the page did.

## 6. Report

Before and after shots side by side, the redline image, and the problem table with its counts (found, fixed, needs data,
left). Then what was not checked, and the way back, written out with the real paths: `git restore`
for the changed files, `rm` for the ones this run created (compare with `$W/before.status`), then the parts of
`$W/before.patch` that touch them. Do not commit or push; offer it.

A new dashboard is `/aios-ui-design`. A different look for one that works is `/aios-ui-redesign`.
