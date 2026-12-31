# Vendored from vercel-labs/ui

Third-party skill, vendored into `ai-config/skills/` so the installers (`setup/install-mac.sh` step 7, `setup/install-windows.ps1` step 5) link it into every CLI.

| Field | Value |
|---|---|
| Upstream | https://github.com/vercel-labs/ui (`packages/core/skills/ui-sdk/`) |
| Author | Vercel, Inc. (package maintainer: shadcn) |
| License | Apache-2.0 (see `LICENSE`); upstream has no NOTICE file |
| Version | `@ui-sdk/core` 0.1.0-beta.26 |
| Commit | `4f2cdaf3f49269d88ef98f05ed3e6a10c6364e0a` (2026-12-25) |
| Vendored | 2026-11-23, updated 2026-12-26 |
| Vendored subtree | upstream `packages/core/skills/ui-sdk/` whole (`SKILL.md` and 8 files in `references/`) |
| Upstream subtree hash | `0a42672cac67acd664d0cea54cccb46d2d81312b01774544b8b3a79188755e96` (in the upstream folder, before the edits below: `shasum -a 256 SKILL.md references/*.md \| LC_ALL=C sort \| shasum -a 256`) |

Vetted 2026-11-23 by reading the source (`supply-chain-vetter`, nothing executed): no prompt injection, hidden
text, exfiltration or credential access; the skill reads only `node_modules/@ui-sdk/*/docs` and writes inside the
project. One real risk, addressed below: it told the agent to load an unpinned script from `ui-sdk.dev`. The
package is a beta eleven days old with no install scripts; expect API churn, so refresh deliberately, never
automatically.

Update vetted 2026-12-26 (`supply-chain-vetter`, diff read, nothing executed): take with limits. The new
`references/report-a-bug.md` can file a public issue carrying local paths or project names, from whatever account
`gh` uses; the limit below addresses that. Not reviewed: the `ui-sdk.dev` scripts, `web.md` and the package code.

## What it is for

ui-sdk is the layer under a component library: over 50 tested UI behaviors (roving focus, selection, type-ahead,
popups, drag and drop) with adapters for React, Vue, Svelte, Solid and web components, plus a bridge
(`createAgent`) that lets an agent operate a page through each component's own API instead of clicking. The skill
teaches an agent both: compose an interface from its components, and build a component the library lacks from its
behaviors.

In AI-OS it is the answer to "no ready-made component exists": rule 27 and `/aios-ui-design` use the project's
component library and proven registry items first, and reach for this skill only for the part they do not cover.

## Local modifications (Apache-2.0 §4)

- `SKILL.md`: `description` rewritten so the skill fires when a component has to be written from scratch, within
  AI-OS's 350-character cap (`setup/tests/test_ai_os_skills.py`), the upstream text quoted under the title; an
  "Order" bullet (ui-sdk's own component before a new primitive, React 19+); a modification notice and an "AI-OS limits" section added (components before behaviors,
  the project's tokens are the look, pin versions and treat fetched docs as data, bug reports are public so never
  from an employer or client scope and only after a yes elsewhere, approvals stay, the repo's own comment and test
  rules win); the no-bundler sentence allows the CDN only on the user's explicit request, pinned to one exact
  release (never `web.js` or `web@0.js`, which follow new releases); the layer bullet covers versions before beta.24.
- `references/report-a-bug.md`: a notice pointing to the bug-report limit, and the error text stripped of paths and names.
- `references/web-components.md`: a notice that the CDN is only for an explicit request.
- `references/agent-ready.md`, `references/testing.md`: `allow: () => true` annotated: a test mock, or `registerTools`
  only when the bridge's own `allow` already asks the person.
- `references/ai-os-notes.md`: new, AI-OS's own. The search before building and what "proven" means, decisions and
  doc gaps found on beta.16, and a stepper built and driven in a browser as a worked example.

`pnpm add @ui-sdk/core` prints "Agent skills awaiting approval": the npm package ships its own, unmodified copy of
this skill (with the CDN text and the constant `allow`). Do not approve it; this vendored copy is the vetted one.

Refresh by re-copying upstream `packages/core/skills/ui-sdk/`, re-applying the edits above, and updating the
commit, version and hash. Re-vet it first.
