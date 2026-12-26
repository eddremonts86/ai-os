# Vendored from expo/skills

Third-party skill, vendored into `ai-config/skills/` so `setup/install-mac.sh` step 5
propagates it to every CLI with no install-script change (flat skill, `SKILL.md` at top level).

| Field | Value |
|---|---|
| Upstream | https://github.com/expo/skills |
| Upstream path | `plugins/expo/skills/expo-design-system/` |
| Author | Expo (official) |
| License | MIT (see `LICENSE-UPSTREAM.md`) |
| Commit | `759923e0f388dbdab41d014a47fbf87a74bf6621` |
| Commit date | 2026-12-17 |
| Vendored | 2026-09-26, updated 2026-12-26 |

## What was NOT vendored

See `expo-web-to-native/VENDORED_FROM.md` in this same `ai-config/skills/` for the full
list of the 17 upstream skills skipped and why.

## Local modifications

Edited here: `SKILL.md` (what and why: "Update 2026-12-26" below, plus the description trim where the description differs).

## Why this one

Styling/design-system conventions in Expo's context — the closest thing in the real
upstream catalog to the "Tailwind/NativeWind setup" skill skills.sh listed under its
curated Mobile topic (that exact skill, `expo-tailwind-setup`, does not exist in
`expo/skills`'s actual `main` branch — verified before vendoring, same discrepancy
found earlier with `mattpocock/skills`'s directory listing). `references/native-slop.md`
is the design-system analogue of `taste-skill`'s AI-tell bans, scoped to native UI.

## Refreshing from upstream

```bash
git clone --depth 1 https://github.com/expo/skills /tmp/expo
diff -r /tmp/expo/plugins/expo/skills/expo-design-system \
  ai-config/skills/expo-design-system --exclude=LICENSE-UPSTREAM.md --exclude=VENDORED_FROM.md
```

Port changes by hand; bump the commit table above.

## Update 2026-12-26

Updated 2026-12-26 after a `supply-chain-vetter` read of the diff (nothing executed). Added with this update: upstream switches commands to an unpinned `npx --yes @expo/agent-cli@latest` and pre-approves it; AI-OS keeps the project-locked `npx expo` commands, narrows `allowed-tools`, and removes the feedback footer (it sent reports to Expo). Trimmed descriptions in animation, design-system, overview and ui are local; overview also asks before `eas init/build/update/submit`.
