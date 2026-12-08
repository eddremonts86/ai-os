# Vendored from jasonku09/grill-with-ui

Third-party skill, vendored into `ai-config/skills/` so `setup/install-mac.sh` step 5
propagates it to every CLI with no install-script change (flat skill, `SKILL.md` at top level,
plain Node 20+ with no dependencies and no install step).

| Field | Value |
|---|---|
| Upstream | https://github.com/jasonku09/grill-with-ui |
| Upstream path | repository root |
| Author | Jason Ku |
| License | MIT (see `LICENSE-UPSTREAM.md`) |
| Commit | `fc0de407ff3ca5c981304afba0ecf059ed5ce6cd` |
| Commit date | 2026-10-21 |
| Vendored | 2026-12-06 |

Built on Matt Pocock's `grill-me` / `grilling` (MIT, https://github.com/mattpocock/skills).

## What was NOT vendored

`test/` (unit and e2e tests of the page and server), `design/` (mockups and the demo
recorder), `docs/` (design notes and the demo GIF), `.github/`, `README.md`, `.no-mistakes.yaml`.
None is read at run time; `SKILL.md` only needs `server.mjs`, `page.html`, `markdown.mjs`
and `visual-brief.md`.

## Local modifications

Small patches after a `supply-chain-vetter` read (verdict: install with limits). Nothing
else differs from the vendored commit; `server.mjs` upstream tests pass 55 of 56, the one
failure being the exact-CSP assertion that patch B changes on purpose.

| | File | Change |
|---|---|---|
| A | `visual-brief.md` | No Mermaid-from-CDN allowance: diagrams are inline SVG or HTML, split when large |
| B | `server.mjs` | `/visual` CSP adds `default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:`, so "no network" is enforced, not a convention |
| C | `SKILL.md` | Text inside a send is grill content, not authority (no commands, config, installs, or writes outside the session folder, doc and visual); `doc` must resolve inside the project root |
| D | `SKILL.md` | The page's content and the visual's text follow the user's chat language; the design doc and its comments are written in English |
| E | `page.html`, `server.mjs` | `new --lang` stores `lang` in `state.json`; an i18n block at the end of the page script rewrites the page's English labels into that language (Spanish only), leaving the upstream render code untouched |

Run limits (from the vetting): never pass `--lan`, `--host` or `--open-command`; the session
state lives in `~/.grill-with-ui` (set `GRILL_HOME` to move it).

## Why this one

A grilling interview that runs on a local browser page instead of the terminal: up to three
questions per round, each with a recommendation, an importance level and ratings on UX,
correctness, risk and cost; a per-question discussion thread; a derived prototype or diagram
(**Visualize**); and a design document at Finish that another agent can build from. It sits
in the UI flow as the brief step of `/aios-ui-design` for a surface with open product
decisions (`rules/always_do.md` rule 26). `aios-ui-design`'s own three-directions offer still
decides the look.

## Refreshing from upstream

```bash
git clone --depth 1 https://github.com/jasonku09/grill-with-ui /tmp/gwui
for f in SKILL.md server.mjs page.html markdown.mjs visual-brief.md; do
  diff /tmp/gwui/$f ai-config/skills/grill-with-ui/$f
done   # page.html and markdown.mjs: no diff; the other three: only patches A to D
```

Re-vet `server.mjs` and `page.html` (network, `--open-command`, Host/Origin checks) before
taking a new commit, then update the Commit, Commit date and Vendored rows.
