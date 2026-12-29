---
name: dashboard-design
description: Use when building, restyling or reviewing a dashboard, admin or app home, overview screen, KPI or monitoring page, control panel or analytics view, or when one looks cluttered, flat, templated or slightly misaligned, has too many equal KPI cards, or does not say what needs attention.
---

# Dashboard design

A dashboard is one page of arithmetic answering one person's opening question. Decide what it says, make the boxes add
up on paper, then write code. Every size has a reason you can state; nothing is set by eye.

This skill owns which blocks exist, their order and their sizes. `saas-data-trust` owns the numbers (unit, period,
source, comparison), `dataviz` the charts, `/aios-ui-dashboard-fix` the repair of an existing dashboard, and the project's design system the look (`rules/always_do.md` rule 27).

## Process

Write steps 1 to 3 down as the **page plan** and show it before any code.

1. **Job.** One line each: who opens it and when; the first question they have; what is waiting for their decision; the
   one action they start from here.
2. **Blocks.** Fill every slot from the brief's data, or write why it is empty.

   | Slot | Holds |
   |---|---|
   | Summary line, under the title | One or two sentences with real numbers: what happened, and what needs you. The second links to the queue, unless the queue is the first card |
   | Actions, right of the title | One primary, at most one secondary, same size. System state is a badge in the top bar |
   | Hero | One outcome the user cares about, as the largest number on the page; the two or three counts that split it, on its line; one chart of that **same** measure |
   | Sources or parts | What the hero number is made of. Identical small tiles: category, name, number with its noun |
   | Live | What is happening now or just changed: runs, alarms, rooms, doors, people, deploys. One card per kind; each row has a state icon, a plain sentence, and muted detail (where, which step, how long) |
   | Trend | Is this normal? Up to three small stats and one plot, today strong and the rest muted. Empty when the hero chart already answers it |
   | Queue | What waits for a decision: impact, deadline, and the action button in the row (or a link to where it is done) |
   | Navigation | Groups of three to seven; a count only where work waits; current page marked. An app without a sidebar keeps the top bar and centres the content column |

   Order rows by the job: the page of someone who mainly decides or handles alarms starts with the queue or the alarm;
   a page that mainly proves value starts with the hero. When the queue's own total is the outcome (money overdue, tickets
   open), hero and queue are one card: number and its split in a fixed left column (about a quarter), rows on
   the right; its chart is optional. The hero is the largest number wherever its row is. A block that answers no question of step 1 is left out.
3. **Box plan.** Draw the rows with sizes, and write the sums:

   ```
   1440 = 248 sidebar + 1 border + 64 + 1063 content + 64
   row 1  405 high   575 hero + 16 + 472 sources = 1063
   row 2  298 high   627 live + 16 + 420 trend   = 1063
   row 3             1063 queue
   405 = 57 title band + 160 + 8 + 160 + 20 padding
   ```

   One card gap, on both axes. All rows share the two outer edges; the split **between** cards moves with the content.
   Cards in a row have one height, and each card divides it. What the user must act on is visible, or announced by the
   summary line, in the first screen.
4. **Parts.** Fix them once: one control height for buttons, one smaller for badges, one per kind of list row, three radii at
   most (card > control > badge). With no design system, start from the values in
   [references/redline-spec.md](references/redline-spec.md); with one, use its tokens and keep the
   relationships; a size it has no token for (sidebar, row height) is a new token (rule 27).
5. **Build.** CSS grid with the row splits as `fr` and `minmax(0, …)`, so the sums hold at other widths. Mark each card,
   and any other band between cards, `data-card` (shadcn cards already carry `data-slot="card"`). Surfaces differ by a few percent of lightness and a hairline, not
   shadow. Colour goes to state, data and the primary action. Tabular numerals.
6. **States.** Each block loading (same box size), empty, stale, failed (never `0`) and with ten times the data: built in
   app code, listed in the page plan for a static mockup. When two cards no longer fit side by side the row stacks in
   priority order, and the sidebar collapses before that; touch targets reach 44 px.
7. **Check.** Run the redline, look at both images, fix, repeat until it passes:

   ```bash
   ~/.ai-os/venv/bin/python <this skill's dir>/scripts/redline.py <url-or-file> --out redline
   ```

   It draws the gaps and box sizes over the page and fails on uneven edges, mixed gaps, unequal row heights, no single
   hero number, overlapping text, and too many radii, heights or type sizes. Compare its sizes with the box plan, and
   run it again with `--width 1280`. It does not see an awkward wrap or a cramped column: look for those. Then `/aios-ui-verify`. Show the user the clean and the redline images.

## Before you say it is done

- [ ] Five seconds on the screenshot answer: what happened, what needs me, what do I press
- [ ] In greyscale the first row and the hero number still stand out before anything else
- [ ] The numbers agree: parts sum to totals, badges match their lists, nav counts match the queue, weeks start on the same day
- [ ] Hero number and hero chart have the same unit
- [ ] The redline passes, or each failure left is explained

## Common mistakes

| Mistake | Instead |
|---|---|
| A row of four equal KPI cards on top | One hero; the rest become its split, tiles or trend stats |
| "Welcome back!" or only the date | The summary line |
| Everything urgent at hero size | One number at hero size; the others lead with state colour and position |
| Equal columns in every row | Split each row by what its content needs, same outer edges |
| Approving means opening another page | Act in the row, `Review` beside it for the detail |
| 3D or decorated bars | Flat, pale body and strong cap, values readable |
| Copying the reference's look | Take the relationships; palette, type and content come from the product |

The reference also has defects not to copy: section 9 of the spec.
