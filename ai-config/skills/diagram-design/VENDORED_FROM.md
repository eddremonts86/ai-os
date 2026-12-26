# Vendored from cathrynlavery/diagram-design

Third-party skill, vendored into `ai-config/skills/` so the install scripts propagate it to every CLI with no change
(flat skill — `SKILL.md` at the top level).

| Field | Value |
|---|---|
| Upstream | https://github.com/cathrynlavery/diagram-design |
| Author | Cathryn Lavery |
| License | MIT (see `LICENSE-UPSTREAM.md`, `THIRD_PARTY_LICENSES.md`) |
| Plugin version | 2.6.283 |
| Commit | `aadb0331b392a43329d6bae45f5976e22a519a24` |
| Commit date | 2026-12-22 |
| Vendored | 2026-12-26 |
| Vendored subtree | upstream `skills/diagram-design/` only |

## What was NOT vendored

- `scripts/report_issue.py` and `references/reporting.md`: they file public GitHub issues with the user's login.
- `scripts/mcp_server.py`: an MCP server nobody registers here.
- Plugin manifests, `commands/`, `prompts/` and the repo-root `scripts/`: they expect upstream's repository layout.

## Local deltas

Every difference from upstream is written by `setup/refresh-diagram-design.py`. **Never edit this folder by hand.**

1. **Skin.** Colours and fonts are mapped to `context/global/06_brand.md` in the style guide, references, templates and
   all examples: Space Grotesk and JetBrains Mono, which deliberately overrides upstream's "never JetBrains Mono". The
   shipped presets and the terminal variant are skins of their own and stay as upstream ships them.
2. **`SKILL.md` §0.** Upstream asks about the brand on first use and writes the answer into this folder. The folder is
   shared by every project and CLI, so §0 says the brand is set and points other brands to `.ai-os/brand-tokens.md`.
3. **Dark is the default variant**, and the `description` is shorter.
4. **Heatmap text** switches colour at another opacity, because the AI-OS paper is darker.

## Source review (2026-12-26)

Read without running it, against the previous copy. No malicious code, telemetry or auto-update. The scripts make no
HTTP calls of their own. The PNG and PDF exporters open the page in Chromium with its scripts and network enabled, so
export only HTML that passes `self_check.py`. Every HTML file links Google Fonts; use `--system-fonts` for offline or
confidential work. The import and SVG scripts were searched for sensitive calls, not read line by line.

## Refreshing

```bash
git clone https://github.com/cathrynlavery/diagram-design.git <dir>
python3 setup/refresh-diagram-design.py <dir>
python3 -m unittest setup.tests.test_diagram_design_skin
```

The script stops if upstream changed a passage it replaces. Then repeat the source review and update the table.
