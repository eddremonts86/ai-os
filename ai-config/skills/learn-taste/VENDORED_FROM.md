# Vendored from emilkowalski/skills

Third-party skill, vendored into `ai-config/skills/` so the installers (`setup/install-mac.sh` step 7, `setup/install-windows.ps1` step 5) link it into every CLI.

| Field | Value |
|---|---|
| Upstream | https://github.com/emilkowalski/skills |
| Upstream path | `skills/learn-taste/` |
| Author | Emil Kowalski |
| License | MIT (see `LICENSE-UPSTREAM.md`) |
| Commit | `82d613b20ae1ef6e8c1951232d8f8edabf784f95` |
| Commit date | 2026-12-17 |
| Vendored | 2026-11-30, updated 2026-12-26 |

## Local modifications

- `SKILL.md`: an "AI-OS limits" section appended (manual-only, where rules may be written, the `CLAUDE.md` pointer needs a separate yes, transcripts only for named sessions).

Vetted 2026-11-30 by reading the source with `supply-chain-vetter` (nothing executed).

## Refreshing from upstream

```bash
git clone https://github.com/emilkowalski/skills /tmp/up && git -C /tmp/up checkout cdc447ac
diff -r /tmp/up/skills/learn-taste ai-config/skills/learn-taste
```

Port changes by hand; bump the commit above.

## Update 2026-12-26

Updated 2026-12-26 after a `supply-chain-vetter` read of the diff (nothing executed). Added with this update: the upstream promotional footer link is removed.
