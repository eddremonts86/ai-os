---
name: aios-pr-create
description: Write and file a pull request a reviewer can act on - problem, fix and reason per point, what is left out, how it was tested, evidence. Use EVERY time a PR is opened or its description rewritten, on GitHub or Bitbucket, asked or not ("create/open a PR", "hazlo tú"), and on /aios-pr-create. Overrides thinner repo templates.
version: 2.0.0
author: AI-OS
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [github, bitbucket, pr]
    related_skills: [babysit-pr, full-stop, finishing-a-development-branch]
  scope: universal
  requires: "gh CLI (GitHub) or a Bitbucket token (Data Center or Cloud)"
---

# AI-OS PR create

The description is for a reviewer who did not sit through the work. After reading it they know what was
wrong, what changed, what was deliberately not done, and why they can trust it — without opening the diff.
A one-paragraph summary or a checkbox template filled with "x" does not do that. This standard applies to
every PR on every host; a setup hook (`setup/hooks/claude-pr-guard.py`) refuses a PR body that misses it.

## 1. Before writing

1. A PR for this branch may already exist (`gh pr list --head <branch>`; Bitbucket:
   `GET .../pull-requests?at=refs/heads/<branch>&direction=outgoing`). Update it instead of opening a second.
2. Base: the repo's flow. AI-OS and repos that follow it: feature → `dev`; `dev` → `main` only as a promotion
   PR. Never from the default branch: branch first.
3. Read the full diff against the base (`git diff origin/<base>...HEAD`), the ticket, and any test feedback
   or review comments that started the work. Every point raised there is either fixed in this PR or listed
   under "Not in this PR". Nothing silently dropped.
4. Collect the evidence while it is fresh: CI run, check commands and their result, test counts, the records
   or ids used in a manual check, screenshots of every visible change.

## 2. Title

The repo's convention (read recent merged PRs and `git log`), including a ticket key when the repo requires
one; if the ticket is unknown, ask. Say what changes for the user, not which function moved.

- BAD: `fix: update productDetails.const.ts`
- GOOD: `[KEY-123] fix(titles): pick depreciation rules from a list instead of typing the code`

## 3. Description: required shape

Write it in the repo's language (English unless the repo says otherwise). Open with what matters most.

```markdown
<2-4 sentences: what started this (ticket, test feedback, bug report), what this PR does, what it leaves
out (pointer to "Not in this PR"), and where the evidence was captured (which environment, which build).
If the UI is not in English, a one-line glossary of the UI words used below.>

---

## Fixed            (or "Changes" / "Added", whichever is true)

### 1. <the point, in the user's words>

**Problem:** what the user saw or could not do, with the real field, property or endpoint names.
**Fix:** what behaves differently now, with an example value.
**Why this way:** only when an obvious alternative was rejected: what it was and the evidence that it fails.

<screenshot or diagram of this point>

### 2. ...

---

## Not in this PR

| Point | Status | Why / where it belongs |
| --- | --- | --- |
| <raised but not done> | Not done / Out of scope | <reason, ticket that owns it> |

Known limitations that remain: <bullets, or "None">.
(If nothing was left out, write the heading and "Nothing left out.")

---

## How it was tested

- CI: <pipeline and result, or "not run yet">.
- Static checks: <commands and result>.
- Tests: <suite, count, pass/fail>; new or changed tests named by the behaviour they pin.
- Manual: <environment, the records/ids used, what was saved or deliberately not saved>.
- Failures that are not from this PR: <which, and the proof they also fail on the base>.

## Files            (short: one line per file or area, the role it plays; not a list of edits)

<attribution line>
```

Rules for the content:

- **One numbered point per problem.** Split by what the reviewer checks, not by file.
- **Problem before fix, in plain words.** "The label said Original title while the field edits the short
  title, so testers edited the wrong thing" — not "renamed label key".
- **Show it.** Every visible change gets a screenshot of the element (not the whole page) next to its point;
  a flow or data change gets a diagram. If mocks cannot show the effect honestly, say so and use a diagram
  instead of a fake before/after.
- **Name the evidence precisely**: build numbers, test counts, record ids, commands. "Tested locally" is not
  evidence.
- **Repo templates:** when the repo has its own PR template or checklist (review gates, change type), keep
  the sections it requires and add them after "How it was tested" — the shape above is the floor, not a
  replacement for the repo's extra gates.
- **Promotion PRs** (`dev` → `main`): list the merged PRs being promoted; the per-point shape lives in those.
- No secrets, tokens, internal hostnames of another scope, or private personal data in title, body or images.
- End with the attribution line the harness specifies; if none, `Created with <model> in <harness>.`

## 4. Check, then file

1. Write the body to a file (never inline in the command), then run the checker:
   `python ~/.claude/skills/aios-pr-create/scripts/check_pr_body.py <body.md>` (the `scripts/` folder next
   to this SKILL.md, whichever CLI's skills dir; `python3` on macOS/Linux). Fix every line it prints until it exits 0. The guard hook runs the same check.
2. Images. Visual evidence is required on every host, GitHub and Bitbucket alike: a visible change without its
   screenshot is not ready to file (the one exception is the last rule here). Only the way to attach it differs:
   - **GitHub:** commit them under the repo's docs or evidence folder on the branch and link the raw URL,
     or attach through the web UI.
   - **GitHub, Artifacts tab** (public preview, off until the user turns on Feature preview > Pull Request
     Artifacts): `gh pr-artifact publish <pr-url> --name ui-evidence --body-file report.md --attach before.png
     --attach after.png` puts a Markdown report with its screenshots on the PR, tied to the head commit, without
     committing binaries. Use it only when `gh extension list` shows `github/gh-pr-artifact`; do not install it
     yourself. Still link the key screenshot in the body, since reviewers without the preview do not see the tab.
     On a public repo any signed-in GitHub user can read the artifacts.
   - **Bitbucket Data Center:** upload with the token from the scope's env config (never print it):
     `curl -s -X POST -H "Authorization: Bearer $TOKEN" -H "X-Atlassian-Token: no-check" -F "files=@shot.png;type=image/png" https://<host>/projects/<KEY>/repos/<repo>/attachments`
     → use the returned `attachment:<repoId>/<id>` as `![caption](attachment:<repoId>/<id>)`. The
     `/rest/api/.../attachments` path answers 405. Fallback: commit the image and link
     `https://<host>/projects/<KEY>/repos/<repo>/raw/<path>?at=<url-encoded ref>`.
     The counterpart of the Artifacts tab is a `## UI evidence` section at the end of the body: one heading per point,
     before and after, each image as its `attachment:`. If that makes the body too long, put it in one PR comment and
     link it. Do not attach it as a `.md` file: `attachment:` images only show inside Bitbucket.
   - **Bitbucket Cloud:** its public API cannot attach files to a PR (BCLOUD-21023, closed as "Won't Fix"); only
     the web page can, in the attachment strip of a PR that already exists. So:
     1. Commit the images on the branch and link them by commit, so a later push does not change what they show:
        `![caption](https://bitbucket.org/<workspace>/<repo>/raw/<commit>/<path>)`.
     2. After filing, open the PR page and look: in a private repo the images may not show inline.
     3. If they do not show, or you cannot open the page, say so and ask the user to drag those files into the PR's
        attachment strip, giving their full local paths. Do not report the evidence as delivered until then.
   - **Never** create a public repo, a gist or an image-host upload to make a screenshot render, on any host, and
     check each image for customer data, names and tokens before it goes up. If an image has nowhere private to
     go, describe the change in words and say the screenshot is left out.
3. File it:
   - **GitHub:** `gh pr create --base <base> --title "<title>" --body-file <body.md>`. On a GraphQL rate
     limit: `gh api repos/<owner>/<repo>/pulls -f title=... -f head=... -f base=... -F body=@<body.md>`.
   - **Bitbucket Data Center:** build the payload with `jq -n --rawfile desc <body.md> ...` into
     `payload.json` (`{title, description, fromRef:{id}, toRef:{id}, reviewers}`) and
     `curl -X POST ... --data @payload.json .../rest/api/1.0/projects/<KEY>/repos/<repo>/pull-requests`.
     Updating: GET the PR for its `version`, then PUT with `version`, `description` and the existing
     `reviewers` (a PUT without them drops them).
   - **Bitbucket Cloud:** `POST https://api.bitbucket.org/2.0/repositories/<workspace>/<repo>/pullrequests` with
     `{title, description, source:{branch:{name}}, destination:{branch:{name}}, reviewers}`, built with `jq` the
     same way; update with PUT on `.../pullrequests/<id>`.
   - Open a real PR, not a draft, so review bots and CI run.
4. Read the PR back (`gh pr view` / GET) and confirm the body, images and reviewers rendered. Report the URL.

## 5. After

- If the scope's notes (`context/personal/work/<scope>/README.md`) say how a ticket's status follows its PR, move
  the ticket now and say so in the report.
- No follow-up PR comment unless needed; if so, use the comment format in `babysit-pr`.
- If the user asked to watch it, continue with `babysit-pr`.
- A later push that changes what the PR does → update the description (same check) in the same turn.
