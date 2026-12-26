# Vendored from expo/skills

Third-party skill, vendored into `ai-config/skills/` so `setup/install-mac.sh` step 5
propagates it to every CLI with no install-script change (flat skill, `SKILL.md` at top level).

| Field | Value |
|---|---|
| Upstream | https://github.com/expo/skills |
| Upstream path | `plugins/expo/skills/expo-upgrade/` |
| Author | Expo (official) |
| License | MIT (see `LICENSE-UPSTREAM.md`) |
| Commit | `759923e0f388dbdab41d014a47fbf87a74bf6621` |
| Commit date | 2026-12-17 |
| Vendored | 2026-09-26, updated 2026-12-26 |

## What was NOT vendored

See `expo-web-to-native/VENDORED_FROM.md` in this same `ai-config/skills/` for the full
list of the 17 upstream skills skipped and why.

## Local modifications

Edited here: `SKILL.md`, `references/new-architecture.md`, `references/react-compiler.md` (what and why: "Update 2026-12-26" below, plus the description trim where the description differs).

## Why this one

skills.sh listed this under the name `upgrading-expo` and marked it a curated Mobile-
topic pick; verified it maps to `expo-upgrade` in the real repo. Lower priority than
the migration/UI skills right now (it's an SDK-version-bump concern that only matters
once an Expo project already exists), but the user asked for all mobile-topic skills
and it costs nothing to have on hand ahead of time.

## Refreshing from upstream

```bash
git clone --depth 1 https://github.com/expo/skills /tmp/expo
diff -r /tmp/expo/plugins/expo/skills/expo-upgrade \
  ai-config/skills/expo-upgrade --exclude=LICENSE-UPSTREAM.md --exclude=VENDORED_FROM.md
```

Port changes by hand; bump the commit table above.

## Update 2026-12-26

Updated 2026-12-26 after a `supply-chain-vetter` read of the diff (nothing executed). Added with this update: upstream switches commands to an unpinned `npx --yes @expo/agent-cli@latest` and pre-approves it; AI-OS keeps the project-locked `npx expo` commands, narrows `allowed-tools`, and removes the feedback footer (it sent reports to Expo). Trimmed descriptions in animation, design-system, overview and ui are local; overview also asks before `eas init/build/update/submit`.
