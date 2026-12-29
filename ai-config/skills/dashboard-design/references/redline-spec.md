# The measured reference

Numbers read off a 35-second animated redline of one well-made agent dashboard, 1440 × 1066 px. **Labelled** values were
printed on the redline. **Derived** values follow from the labelled ones or were measured in the frames.

Use it for the relationships. In a project with a design system, map each value to the nearest token and keep the
relationship (hero is the largest number, one card gap, gutter 4 × the gap). With no system, these are a sound start.

## 1. The page adds up

| Axis | Sum |
|---|---|
| Width | sidebar 248 + first column 656 + second column 536 = **1440** |
| Height | top bar 52 + page header 98 + row 1 421 + row 2 314 + queue 181 (cut by the fold) = **1066** |
| Content | 1440 − 248 sidebar − 1 border − 64 − 64 gutters = **1063** |

Row heights include the gap under them: 421 = 405 + 16, 314 = 298 + 16.

## 2. Rows share edges, not columns

| Row | Boxes | Sum |
|---|---|---|
| 1 | hero 575 × 405, sources 472 × 405 | 575 + 16 + 472 = 1063 |
| 2 | live 627 × 298, trend 420 × 298 | 627 + 16 + 420 = 1063 |
| 3 | queue 1063 × 362 | 1063 |

The vertical gutter **moves** between rows (54/44, then 59/39) because each card gets the width its content needs. It still
reads as one grid: both outer edges, the 16 gap and the height within a row never change.

## 3. Inside a card

| Part | Value | Status |
|---|---|---|
| Padding | 20 | labelled |
| Card title to hero number | 10 | labelled |
| Hero number | 36 / 44 | labelled |
| Title band of a card | 57 | labelled |
| Source tiles | 2 × 160, gap 8 | 160 labelled, gap derived: 57 + 160 + 8 + 160 + 20 = 405 |
| Live rows | 4 × 52, gap about 4 | 52 labelled, gap derived |
| Trend card | 114 title and stats + 164 plot + 20 = 298 | 114 and 164 labelled |

Decide the row height once, then let each card divide it: title band, body, padding.

## 4. Header stack

Top bar 52 → 12 → page title (28 / 36, derived) → 6 → summary line (14 / 20, derived) → 24 → first card → 20 → card
title → 10 → hero number. Space shrinks as things belong together: 24 between blocks, 20 inside a card, 10 and 6 inside a group.

## 5. Shell

| Part | Value (labelled) |
|---|---|
| Sidebar | 248 wide; items inset 16 from its edge |
| Nav item | 32 high, radius 8, icon 16, padding 10, icon to label 10, 4 between items, 10 before a group |
| Top bar | 52 high; logo 20 high, 20 from the edge; toggle icon 16; breadcrumb text 13 |
| Content gutter | 64 on both sides; breadcrumb, title and first card share that left edge |

Nav order: account, then global tools (search, ask, notifications), then three small groups with quiet capital labels.
Counts sit on the right edge and only on items that hold work waiting (3, 6, 24).

## 6. Small parts

| Part | Height | Radius | Inside |
|---|---|---|---|
| Button, primary or secondary | 32 | 8 | 12 · icon 16 · 6 · label · 12 |
| Status badge | 22 | 6 | 7 · dot 6 · 6 · label · 8 |
| Icon button | 28 | 8 | icon 16 |
| Avatar | 32 | round | |

Primary and secondary share every measurement; only the fill differs. The side with the icon or dot gets the same or slightly
less padding (7 against 8), so the content looks centred. Smaller part, smaller radius: card about 16, control 8, badge 6.
These are pointer sizes. For touch, keep the look and give each target at least 44 px of hit area.

## 7. Colour (sampled from compressed frames, approximate)

Canvas `#ffffff`, card `#fcfcfc` with a hairline border, sidebar `#f7f7f4`, one brand colour `#04332a` for the primary
button, tooltip and "today" data, and pale tints of it for the rest of the data. Status only: green tint `#e7f6ef`, blue tint `#edf2fe`, amber icon.
Surfaces differ by a few percent of lightness; there is almost no shadow. Colour lands on data, state and the one action.

## 8. What each block says

| Block | The question it answers | How |
|---|---|---|
| Summary line | What happened, what needs me? | "Handled 46 actions since this morning. 6 are waiting for your approval." |
| Hero card | Is it worth it? | An outcome (31h 20m saved), not an activity count; three supporting counts on the same line that split it: 214 = 198 automatic + 16 approved |
| Sources | Where does it come from? | Four identical tiles: category, logo and name, account, number with its noun |
| Live | What is running now? | State icon, what it does in plain words, then `workflow · app · step 3 of 5` |
| Trend | Is it normal? | Three small stats, then one plot with the other days muted and today bold |
| Queue | What do I decide? | A table with impact and due time, `Review` and `Approve` in the row, and a line on why it waits |

## 9. Do not copy these

Defects in the reference itself. Check for each in your own dashboard.

- **The hero number and its chart measure different things**: hours saved above bars of actions. One card, one measure.
- **Numbers contradict**: the tooltip gives one day 176 actions of a 214 week while other bars are nearly as tall; the badge
  says "3 running" over a list with one running, one paused and two done. Invented data must add up too.
- **Two week orders on one screen**: one chart starts on Saturday, the other on Monday.
- **Extruded 3D bars** with no axis or values: the cap hides where the value ends. Keep the idea (pale body, strong cap) flat.
- **The current page is not marked** in the sidebar at rest. Mark it, with `aria-current="page"`.
- **The queue is under the fold**: one row shows. It works only because the summary line and the nav count both announce it.
  Link them to the queue, or move the queue to row 1 when deciding is the user's main job.
- **Tiny pale text** in the tooltip time and tile captions. Check contrast.
- The clip shows one width, one theme and one happy state. It says nothing about loading, empty, error, dark or mobile.
