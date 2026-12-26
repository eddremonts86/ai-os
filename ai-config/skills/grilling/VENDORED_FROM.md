# Vendored from mattpocock/skills

Third-party skill, vendored into `ai-config/skills/` so the installers link it into every CLI.

| Field | Value |
|---|---|
| Upstream | https://github.com/mattpocock/skills |
| Upstream path | `skills/productivity/grilling/` |
| Author | Matt Pocock (aihero.dev) |
| License | MIT (see `LICENSE-UPSTREAM.md`) |
| Commit | `688f28b1fffc493a91d0d92f4a41ec1a8a853194` |
| Commit date | 2026-12-23 |
| Vendored | 2026-12-26 |

Every file was read before copying (nothing executed): no hidden text, no scripts, no instruction to read secrets,
send data out or hide actions.

## Local modifications

None.

## Why this one

`improve-codebase-architecture` calls it by name in its grilling loop and it was missing here. It interviews in the chat;
`grill-with-ui` does it on a local browser page and stays the brief step of `/aios-ui-design`.

## Refreshing from upstream

```bash
git clone --depth 1 https://github.com/mattpocock/skills /tmp/upstream
diff -r /tmp/upstream/skills/productivity/grilling ai-config/skills/grilling
```

Port changes by hand, keep the local modifications above, and bump the commit in the table.
