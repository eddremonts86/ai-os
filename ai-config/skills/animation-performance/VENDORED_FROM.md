# Vendored from emilkowalski/skills

Third-party skill, vendored into `ai-config/skills/` so the installers (`setup/install-mac.sh` step 7, `setup/install-windows.ps1` step 5) link it into every CLI.

| Field | Value |
|---|---|
| Upstream | https://github.com/emilkowalski/skills |
| Upstream path | `skills/animation-performance/` |
| Author | Emil Kowalski |
| License | MIT (see `LICENSE-UPSTREAM.md`) |
| Commit | `cdc447ac47ade70daa931b5134a56f9ba0b26e95` |
| Commit date | 2026-11-29 |
| Vendored | 2026-11-30 |

## Local modifications

- frontmatter `description` trimmed to 350 characters, full upstream text kept under the title

Vetted 2026-11-30 by reading the source with `supply-chain-vetter` (nothing executed).

## Refreshing from upstream

```bash
git clone https://github.com/emilkowalski/skills /tmp/up && git -C /tmp/up checkout cdc447ac
diff -r /tmp/up/skills/animation-performance ai-config/skills/animation-performance
```

Port changes by hand; bump the commit above.
