# Vendored from jakubkrehel/skills

Third-party skill, vendored into `ai-config/skills/` so the installers (`setup/install-mac.sh` step 7, `setup/install-windows.ps1` step 5) link it into every CLI.

| Field | Value |
|---|---|
| Upstream | https://github.com/jakubkrehel/skills |
| Upstream path | `skills/state-machine/` |
| Author | Jakub Krehel |
| License | MIT (see `LICENSE-UPSTREAM.md`) |
| Commit | `672ae44ace6aaed65b86cbb1e2fd6fbea0e79578` |
| Commit date | 2026-11-19 |
| Vendored | 2026-11-30 |

## Local modifications

- `name` is `jk-state-machine` (upstream `state-machine`)
- backticked mentions of the renamed sibling skills (`break`, `state-machine`) point at their AI-OS names (`jk-break`, `jk-state-machine`)

`agents/openai.yaml` is Codex metadata and is kept as shipped. The upstream skills `afk`, `variant`, `upskill`, `build-design` and `explain-interface` are not vendored, so a mention of one of them in the text points at nothing here.

Vetted 2026-11-30 by reading the source with `supply-chain-vetter` (nothing executed).

## Refreshing from upstream

```bash
git clone https://github.com/jakubkrehel/skills /tmp/up && git -C /tmp/up checkout 672ae44a
diff -r /tmp/up/skills/state-machine ai-config/skills/jk-state-machine
```

Port changes by hand; bump the commit above.
