# Vendored from tt-a1i/archify

Third-party skill, vendored into `ai-config/skills/` so the install scripts propagate it to
every CLI with no change (flat skill — `SKILL.md` at the top level).

| Field | Value |
|---|---|
| Upstream | https://github.com/tt-a1i/archify |
| Author | tt-a1i |
| License | Apache-2.0, earlier code MIT (see `LICENSE`, `LICENSE-MIT`, `NOTICE`, `THIRD_PARTY_NOTICES.md`) |
| Version | 3.4.0 (tag `v3.4.0`) |
| Commit | `50e924bcff4a9c89feb831b3ba94539e9cd84f72` |
| Commit date | 2026-12-19 |
| Vendored | 2026-12-26 |
| Vendored subtree | upstream `archify/` only, minus `modules/code-analysis/test/` |

About 26 MB. Code Analysis is most of it: it bundles TypeScript 5.9.3, parsers and three.js r128.

## Source review (2026-12-26)

Read without running it, against v3.0.1. No malicious code, telemetry or install hooks. What to know:

- **Publishing:** `archify pr attach` edits a pull request with the user's `gh` or `glab` login.
- **Update check:** on by default, contacts `archify.si`, and can put a notice inside delivered HTML.
  `ARCHIFY_UPDATE_CHECK_DISABLED=1` turns off all of it.
- **Other network:** `code-analysis --pr` and `import-review` read api.github.com with `GH_TOKEN`; Rust analysis can
  download crates; an unknown brand URL in a diagram is fetched.
- **Servers:** `code-analysis serve` and `preview` listen on loopback only. `prepare` starts none.
- **Known advisories in bundled code:** parse5 7.3.0 (GHSA-wp8c-jm64-5g84) and lodash 4.17.21
  (GHSA-r5fr-rjxr-66jc, GHSA-xxjr-mmjv-4gpg). Whether they can be reached was not traced.
- **Licence limit:** the bundled Vue mark is CC-BY-NC-SA, so keep it out of commercial material.
- Not read line by line: renderers, `story/`, `explainer/`, the Python, Rust and Java analyzers.

## Local deltas (a naive refresh reverts these)

1. `SKILL.md`: a shorter `description` without Explainer offers, and the "AI-OS delta" block under the title.
2. Twenty-two `// nosemgrep: <rule> -- <reason>` comments in `modules/code-analysis/overlay/client/`, `pr/story-svg.mjs` and
   `renderers/architecture/layered-placement.mjs`. The push gate rates those lines high; each was read and is a false
   positive (values are escaped before they reach the page, or the rule misreads a plain comparison). Read any new
   one again on a refresh; do not copy the comment across blindly.

## Refreshing

1. Clone the new tag and copy `archify/` over this directory, without the test folder and keeping this file.
2. Re-apply the deltas, repeat the source review and update the table.
3. Run `ARCHIFY_UPDATE_CHECK_DISABLED=1 node bin/archify.mjs doctor`.
