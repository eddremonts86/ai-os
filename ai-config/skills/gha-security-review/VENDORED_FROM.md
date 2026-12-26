# Vendored from getsentry/skills

Third-party skill, vendored into `ai-config/skills/` so the installers link it into every CLI.

| Field | Value |
|---|---|
| Upstream | https://github.com/getsentry/skills |
| Upstream path | `skills/gha-security-review/` |
| Author | Sentry |
| License | Apache-2.0 (see `LICENSE`) |
| Commit | `6bc9c0e69772c3511c424a063e78f396566927dd` |
| Commit date | 2026-12-22 |
| Vendored | 2026-12-26 |

Every file was read before copying (nothing executed): no hidden text, no scripts, no instruction to read secrets,
send data out or hide actions.

## Local modifications

- `SKILL.md`: `description` rewritten (shorter, and it points pipeline building to `ci-cd-pipeline`).
- `references/real-world-attacks.md`: the attacker's real domain is written `hackmoltrepeat[.]com`, so no quoted payload
  can run if it is copied.

The references quote attack payloads and poisoned `CLAUDE.md` examples on purpose. They are examples to detect, not
instructions.

## Why this one

This repo is public and any fork can open a pull request. `ci-cd-pipeline` builds workflows and `aios-security-audit` checks
them as one item of a wide list; nothing traced a workflow attack end to end.

## Refreshing from upstream

```bash
git clone --depth 1 https://github.com/getsentry/skills /tmp/upstream
diff -r /tmp/upstream/skills/gha-security-review ai-config/skills/gha-security-review
```

Port changes by hand, keep the local modifications above, and bump the commit in the table.
