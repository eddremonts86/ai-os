---
name: aios-ui-improve
description: Improve an existing UI safely. Reviews it cold, applies the blockers and majors that keep identity and copy intact, verifies again, and reports before and after screenshots. Explicit invocation, /aios-ui-improve <url or files> [what bothers you].
disable-model-invocation: true
---

# aios-ui-improve

Fixes that are proven, not hoped for. Refinement preserves what works; it does not redesign.
A dashboard, overview or KPI page has its own command: `/aios-ui-dashboard-fix`.

1. **Before.** `/aios-ui-verify` on the pages in scope; keep that screenshot folder as "before".
2. **Review.** `/aios-ui-review` on the same scope, with what bothers the user as part of the brief. Its dimension checks (`better-*`) are the findings' vocabulary; for one named concern run just that skill (`better-typography` for type, `better-layout` for spacing, `better-writing` for copy).
3. **Choose what to apply.** Blockers and majors that do not change copy, brand identity, behaviour or scope: apply them.
   Anything that does, and every minor: list it for the user and wait. Never replace factual copy or add claims unasked.
4. **Look for a proven replacement first.** When a finding says a section or component is weak, hand-rolled or
   broken, ask ui-indexador (`search_items` with one English description of that piece, `osi_only=true`, the
   project's `framework`) whether an indexed piece already does it well. Propose it with its install command and
   licence; swapping a component is a structural change, so it waits for the user like any other. For a palette
   finding, start from `search_themes` / `get_theme`. Read the item with `npx shadcn@latest view` before installing
   (the checks are in `/aios-ui-design` step 4). If ui-indexador does not answer, say so and go on with step 5.
5. **Fix** with the project's own tokens and components, never a hardcoded or inline style (rule 27), using the
   `impeccable` command that names the problem (`polish`, `harden`, `adapt`, `clarify`, `layout`,
   `optimize`, `animate`) rather than ad hoc edits; one concern per change. Motion only via `micro-interactions` or `better-motion`, then `animation-performance`. A fix to a component's data or states is proven with `break-ui` / `jk-state-machine` before the second verify.
6. **After.** `/aios-ui-verify` again, to a second folder. It must pass, or say precisely what is left and why.
7. **Report:** what was found, what was changed, which indexed pieces were proposed or installed, what was left
   for the user, before and after screenshot paths, the verify verdicts, and what was not checked.
   If the user corrected your fixes, offer `learn-taste`.

If more than a handful of fixes touch the whole product, use `fix-ui-ux` (Impeccable end to end) or `saas-review`
(every route, scored) instead, and still finish with `/aios-ui-verify`.
