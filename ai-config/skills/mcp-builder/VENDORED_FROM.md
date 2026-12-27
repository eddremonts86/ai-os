# Vendored from anthropics/skills

| Field | Value |
|---|---|
| Upstream | https://github.com/anthropics/skills |
| Upstream path | `skills/mcp-builder/` |
| Author | Anthropic |
| License | Apache-2.0 (see `LICENSE.txt`) |
| Commit | `b9e19e6f44773509fbdd7001d77ff41a49a486c1` |
| Commit date | 2026-04-20 |
| Vendored | 2026-06-27 |

## Local modifications

- `SKILL.md`: +10 / -0 lines.
- `scripts/requirements.txt`: `mcp` is kept below 2, because `connections.py` imports `streamablehttp_client`, which
  2.x removed; `mcp`, `python-multipart` and `httpx2` start at versions without known high advisories.

## How this was traced

Recorded 2026-12-26, after the import: the files as first committed here were matched by git blob hash against
the upstream history. This is a record of origin, not a security review.
