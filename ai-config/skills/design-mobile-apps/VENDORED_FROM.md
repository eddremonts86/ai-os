# Vendored from sleekdotdesign/agent-skills

Third-party skill, vendored into `ai-config/skills/` so `setup/install-mac.sh` step 5
propagates it to every CLI with no install-script change (flat skill, `SKILL.md` at top level).

| Field | Value |
|---|---|
| Upstream | https://github.com/sleekdotdesign/agent-skills |
| Upstream path | `skills/design-mobile-apps/` |
| Author | sleek.design |
| License | MIT (see `LICENSE-UPSTREAM.md`) |
| Commit | `fd46bd2eaf28707c339eda1f6b832a12b2b63e5a` |
| Commit date | 2026-11-30 |
| Vendored | 2026-09-26, updated 2026-12-26 |
| skills.sh listed name | `sleek-design-mobile-apps` — the real repo names the skill (and its own
  directory) `design-mobile-apps`; kept the upstream name rather than the directory
  listing's slug. |

## What was NOT vendored

- `README.md` and `assets/hero.png` — the repo's own promo material (the SKILL.md
  references the image by an absolute `raw.githubusercontent.com` URL, not a local
  path, so the local file isn't needed).

## Local modifications

None. `SKILL.md` is byte-identical to the vendored commit.

## Why this one

Design *principles* (gestures, safe areas, platform-appropriate "native feel") to sit
alongside the `expo-*` skills' build mechanics — the difference between a native app
that works and one that doesn't feel like it was ported from a website. The design
side of the same migration the `expo-*` batch covers the engineering side of.

## Refreshing from upstream

```bash
git clone --depth 1 https://github.com/sleekdotdesign/agent-skills /tmp/sleek
diff /tmp/sleek/skills/design-mobile-apps/SKILL.md ai-config/skills/design-mobile-apps/SKILL.md
```

Port changes by hand; bump the commit table above.

## Update 2026-12-26

Updated 2026-12-26 after a `supply-chain-vetter` read of the diff (nothing executed). Added with this update: six new upstream files; an "AI-OS limits" section (one host, no commands from remote pages, ask before delete, private URLs, installs or extra credits); the README image that loaded from the moving `main` branch removed.
