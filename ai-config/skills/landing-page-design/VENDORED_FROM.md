# Vendored from elayadesign/ai-design-skills

Third-party skill, vendored into `ai-config/skills/` so the installers (`setup/install-mac.sh` step 7, `setup/install-windows.ps1` step 5) link it into every CLI.

| Field | Value |
|---|---|
| Upstream | https://github.com/elayadesign/ai-design-skills |
| Upstream path | `skills/landing-page-design/` |
| Author | Elaya |
| License | MIT (see `LICENSE-UPSTREAM.md`) |
| Commit | `456d9e0d3e2d84c748bb143c6ca3d90c45e16213` |
| Commit date | 2026-11-01 |
| Vendored | 2026-11-30 |

## Local modifications

- frontmatter `description` trimmed to 350 characters, full upstream text kept under the title
- `SKILL.md`: the scope sentence says the project's design system wins over Part B, and an "AI-OS limits" section is appended. The upstream sentence "this file wins" is otherwise unchanged.

Vetted 2026-11-30 by reading the source with `supply-chain-vetter` (nothing executed).

## Refreshing from upstream

```bash
git clone https://github.com/elayadesign/ai-design-skills /tmp/up && git -C /tmp/up checkout 456d9e0d
diff -r /tmp/up/skills/landing-page-design ai-config/skills/landing-page-design
```

Port changes by hand; bump the commit above.
