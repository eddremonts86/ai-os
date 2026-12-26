# Vendored from microsoft/playwright-cli

Third-party skill, vendored into `ai-config/skills/` so the installers link it into every CLI.

| Field | Value |
|---|---|
| Upstream | https://github.com/microsoft/playwright-cli |
| Upstream path | `skills/playwright-cli/` |
| Author | Microsoft |
| License | Apache-2.0 (see `LICENSE`); upstream has no NOTICE file |
| Commit | `e21cc1fbaaff0f57dedc4e1a07f174978f729403` |
| Commit date | 2026-12-21 |
| Vendored | 2026-12-26 |
| CLI version | `@playwright/cli` 0.1.27 (npm, published by Microsoft, no install scripts) |

Read before copying: no hidden text, no scripts, no instruction to read secrets, send data out or hide actions. The CLI
itself was tried on a local test page (open, find, fill, click, console, resize, screenshot, close). Its bundled
JavaScript was not audited. It is a 0.x release built on a Playwright alpha: refresh deliberately, never automatically.

## Local modifications

- `SKILL.md`: `description` rewritten, `license` added, the pinned `npx` form added to `allowed-tools`, an "AI-OS limits"
  note on top, and the global `@latest` install replaced by the pinned `npx` form.
- The files in `references/` are byte-identical to the commit.

## Why this one

It replaces `playwright` (secondsky/claude-skills), removed the same day. That skill wrote a script for every step and ran
it through its own `run.js`, which installed Playwright inside the skill folder. This one drives a live browser command by
command, prints the matching test code, and pauses and heals failing tests. `webapp-testing` (Python) and the
`agent-browser` MCP server stay.

## Refreshing from upstream

```bash
git clone --depth 1 https://github.com/microsoft/playwright-cli /tmp/upstream
diff -r /tmp/upstream/skills/playwright-cli ai-config/skills/playwright-cli
```

Port changes by hand, keep the local modifications above, and bump the commit and the pinned version together.
