# Vendored from addyosmani/agent-skills

Third-party skill, vendored into `ai-config/skills/` so the installers link it into every CLI.

| Field | Value |
|---|---|
| Upstream | https://github.com/addyosmani/agent-skills |
| Upstream path | `skills/observability-and-instrumentation/` |
| Author | Addy Osmani |
| License | MIT (see `LICENSE-UPSTREAM.md`) |
| Commit | `702dac3bb2282d8c88c003acb15070e21331cd08` |
| Commit date | 2026-12-22 |
| Vendored | 2026-12-26 |

Every file was read before copying (nothing executed): no hidden text, no scripts, no instruction to read secrets,
send data out or hide actions.

## Local modifications

- `SKILL.md`: `description` rewritten (shorter).
- `SKILL.md` and the checklist: upstream sibling skills replaced by the ones here (`systematic-debugging`,
  `owasp-security`, the `perf-auditor` agent).

## Why this one

Logs, metrics, traces and alerts had no skill. `release-it-framework` covers health checks and stability patterns.

## Refreshing from upstream

```bash
git clone --depth 1 https://github.com/addyosmani/agent-skills /tmp/upstream
diff -r /tmp/upstream/skills/observability-and-instrumentation ai-config/skills/observability-and-instrumentation
```

Port changes by hand, keep the local modifications above, and bump the commit in the table.
