# Vendored from jakubkrehel/skills

Third-party skill, vendored into `ai-config/skills/` so the installers (`setup/install-mac.sh` step 7, `setup/install-windows.ps1` step 5) link it into every CLI.

| Field | Value |
|---|---|
| Upstream | https://github.com/jakubkrehel/skills |
| Upstream path | `skills/break/` |
| Author | Jakub Krehel |
| License | MIT (see `LICENSE-UPSTREAM.md`) |
| Commit | `2c72762dbc0c87b787ee4ec3e8c9de2579e57c5a` |
| Commit date | 2026-12-19 |
| Vendored | 2026-11-30, updated 2026-12-26 |

## Local modifications

- `name` is `jk-break` (upstream `break`)
- backticked mentions of the renamed sibling skills (`break`, `state-machine`) point at their AI-OS names (`jk-break`, `jk-state-machine`)

`agents/openai.yaml` is Codex metadata and is kept as shipped. The upstream skills `afk`, `variant`, `upskill`, `build-design` and `explain-interface` are not vendored, so a mention of one of them in the text points at nothing here.

Vetted 2026-11-30 by reading the source with `supply-chain-vetter` (nothing executed).

## Refreshing from upstream

```bash
git clone https://github.com/jakubkrehel/skills /tmp/up && git -C /tmp/up checkout 672ae44a
diff -r /tmp/up/skills/break ai-config/skills/jk-break
```

Port changes by hand; bump the commit above.

## Update 2026-12-26

Updated 2026-12-26 after a `supply-chain-vetter` read of the diff (nothing executed). Added with this update: the sentence about the unvendored `viewport-audit` skill is left out.
