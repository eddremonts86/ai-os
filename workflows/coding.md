# Coding

Workflow for code tasks: new feature, bug fix, refactor.

> **Prerequisite:** have the 14 superpowers skills installed (see `docs/skills-catalog.md` "Superpowers skills"). Without them, the load skill steps in this workflow will fail.
>
> Run `bash $AI_OS_ROOT/setup/verify.sh` to verify. If it reports `14/14 superpowers skills OK`, you're good.

## When to use

- Implement a new feature.
- Fix a bug.
- Refactor with impact >1 file.
- Tests for existing code.

Do not use for: configuration changes, single-line fixes (do them directly), research (use `workflows/research.md`).

## Steps

### 1. Determine the type of work (read Spec if there is one)

If `specs/current_spec.md` holds an active Spec for this task, read it to understand:

- What we are building/fixing/refactoring.
- What acceptance criteria apply.
- Which blocks are pending.

A Spec is required only for work expected to take more than ~2 hours, touching more than one
repo, or when the user asks for one — then run `workflows/project_start.md` first. Otherwise
state the goal and acceptance check inline and continue.

### 2. Load the right skill (load skill)

Depending on the type of work:

| Type                       | Load skill                                                                        |
| -------------------------- | --------------------------------------------------------------------------------- |
| New feature (large)        | `workflows/project_start.md` first (Spec), then this                              |
| New feature (normal)       | → Load skill `writing-plans` for multi-step work, then this                       |
| Bug                        | → Load skill `systematic-debugging`                                               |
| Refactor                   | → Load skill `patterns-and-refactoring`                                           |
| Tests                      | → Load skill `test-driven-development`                                            |
| New skill                  | → Load skill `writing-skills`                                                     |
| Architecture change        | → Load skill `diagram-design` for the before/after figure in the Spec             |
| Unfamiliar codebase        | → Load skill `archify` to map it from source before changing anything             |
| Hotfix (urgent)            | Do it directly, document later                                                    |

A diagram is worth it when the change moves boundaries — a new service, a new data path, a
changed trust boundary. For a change inside one file, skip it. See
`rules/always_do.md` § "When a task needs a diagram".

### 3. For bugs: → Load skill `systematic-debugging` (load skill)

If the task is a bug, → Load skill `systematic-debugging` FIRST.

This skill has 4 phases:

1. **Reproduce** — confirm the bug exists, get a minimal reproduction.
2. **Isolate** — find the smallest change that causes the bug.
3. **Hypothesize** — list 3+ possible causes, pick the most likely.
4. **Fix and verify** — apply the fix, verify the reproduction is gone, run regression tests.

Do not skip the reproduction phase. "I think the bug is X" is not a verification.

### 4. For tests: → Load skill `test-driven-development` (load skill)

If the task is to add or fix tests:

- Write the test FIRST (red).
- Verify the test fails for the right reason.
- Write the minimal code to pass (green).
- Refactor while keeping tests green.

This is TDD. It is not "write code then add tests".

### 5. For new features: work in branches (load skill)

→ Load skill `using-git-worktrees` if the work is large or might conflict with other work.

Small work goes on a feature branch off `dev` (never `main`; see the git flow in `rules/always_do.md`). For large features, use a worktree:

```bash
git worktree add ../<project>-<feature> -b feat/<feature-name>
cd ../<project>-<feature>
```

### 6. For new features: use → Load skill `test-driven-development` (load skill)

Even if the task is "new feature" and not "add tests", TDD applies:

- Write the test for the new feature first.
- Verify the test fails.
- Write the code to pass.
- Refactor.

### 7. For refactor: → Load skill `code-review-and-quality` (load skill)

If the task is a refactor, → Load skill `code-review-and-quality` first to identify what to refactor.

Anti-patterns to avoid:

- ❌ Refactor + new feature in the same PR (split into 2 PRs).
- ❌ Refactor without tests (add characterization tests first).
- ❌ Refactor without measurement (use benchmarks).

### 8. Execute the work (execute)

Apply the loaded skill's instructions. Common patterns:

- TypeScript / JavaScript on Vite+ (`vite-plus` in `package.json`): `vp check` for format, lint and types, `vp test run` for tests.
- Other TypeScript / JavaScript: `tsc --noEmit` for type check, `vitest` for tests, `eslint` for linting.
- Python: `mypy` for types, `pytest` for tests, `ruff` for linting.
- Bash: `shellcheck` for linting, `bats` for tests.
- PowerShell: `PSScriptAnalyzer` for linting, `Pester` for tests.

For each new or changed behavior, add or strengthen meaningful tests where possible,
following the layer selection in `rules/always_do.md` "When writing code". For updates
and refactors, include regression or characterization tests and run existing tests for
affected code and dependent paths. Run tests after each significant change, not just at
the end.

When a suitable mutation tool is already available and execution is safe and practical,
mutate a bounded, relevant scope to find weak tests. Review meaningful survivors, add
behavioral assertions where justified, and rerun the same scope. Do not equate a score
with correctness or bypass approval for dependencies or external systems.

### 9. Verify with → Load skill `verification-before-completion` (load skill)

→ Load skill `verification-before-completion` and apply its 6 gates:

1. Does the artifact exist? (file, route, log)
2. Does it have the expected content? (grep, head, count)
3. Are there error indicators? (error, fail, exit 1)
4. Is the system healthy? (processes, services, health checks)
5. Did the test pass? (type check, lint, unit, integration)
6. Is the user-facing flow verified? (URL, smoke test)

If any gate fails, the work is NOT complete. Fix and re-verify. Report the actual checks
and results, including untested behavior and any blocked checks.

### 10. Self-review with → Load skill `code-review-and-quality` (load skill)

→ Load skill `code-review-and-quality` for self-review before requesting review.

This skill has:

- Self-review checklist.
- Conventional comments (🔴/🟡/💡/❓/🎓).
- Size limits for PRs.
- Anti-patterns to look for.

### 10b. Security review before anything reaches `dev` or `main`

Read `ai-config/skills/aios-security-review/SKILL.md` and follow it (base `origin/dev`; for the `dev` → `main`
PR, base `origin/main` and also `aios-security-audit`). Blockers stop the push. The branch must be clean of
errors of every kind first: types, tests, lint, format, build and security (`rules/always_do.md`, "Clean before
`dev` or `main`").

### 11. Commit locally, then stop for authorization (load skill)

→ Load skill `finishing-a-development-branch` to commit with a conventional
message locally.

**Do not push or open a PR as an automatic continuation of this workflow.**
Per `rules/ask_before_doing.md`, pushing code and opening a PR both require
explicit user confirmation — present the diff/commit summary and ask before
either action, the same way any other external-impact action is gated.
Update the Spec status to "complete" locally; that part does not need
confirmation.

### 12. Archive the completed Spec (move file, only if there was one)

Archive only after the active Spec is completed. `specs/current_spec.md` must
not retain completed work.

```bash
mv "$AI_OS_ROOT/specs/current_spec.md" \
   "$AI_OS_ROOT/archive/$(date +%Y-%m-%d)-<slug>.md"
# then add the archived-record line under its title (workflows/project_start.md step 8)

printf '%s\n' '# Current Spec' '' '*No active Spec. Create one from `specs/spec_template.md` when needed.*' \
  > "$AI_OS_ROOT/specs/current_spec.md"
```

## Output

At the end of this workflow, you should have:

- Code committed locally (push/PR pending your explicit go-ahead).
- Tests passing.
- Lint passing.
- Type check passing.
- Spec archived (if the task had one).
- A clean commit history.

## Start a new app

New web apps and TypeScript libraries use [Vite+](https://viteplus.dev): one `vite-plus` dependency and one
`vite.config.ts` for the dev server, build, tests (Vitest), lint (Oxlint), format (Oxfmt) and type checks. Do not install
Vite, Vitest, ESLint, Oxlint, Prettier, Husky or lint-staged next to it (a `"vite": "catalog:"` entry is Vite+'s own
alias: keep it). It needs Node 22.18+, 24.11+ or 26+.

| New | Command |
|---|---|
| React app | `pnpm create vite-plus@1.12.0 vite:application --directory <name> --no-interactive --no-hooks --no-agent --no-editor -- --template react-ts` |
| Library or CLI | `pnpm create vite-plus@1.12.0 vite:library --directory <name> --no-interactive --no-hooks --no-agent --no-editor` |
| React + shadcn with one of your design systems | `/aios-ui-system-share init` (Vite+ included) |
| TanStack Start | `npx @tanstack/cli@0.73.6 create <name> --framework React --package-manager pnpm --non-interactive -y --no-toolchain`, then in the project the `vp migrate` command below |
| Any other Vite-based starter (shadcn) | the starter's own command, then in the project `npx --package=vite-plus@1.12.0 vp migrate --no-interactive --no-hooks --no-agent --no-editor` |

Then `pnpm exec vp check --fix`, `pnpm exec vp test run` (once there is a test) and `pnpm exec vp build`
(a library: `vp pack`). Tests import from `vite-plus/test`. A Dockerfile that copies `package.json` and the lockfile
before installing must copy `pnpm-workspace.yaml` too: the Vite+ version lives there.

Not on Vite+: Next.js and Expo (their own toolchains), and Nuxt (its own Vite). Existing projects, `apps/site`
included, keep their tools unless the user asks to migrate.

## Anti-patterns

- ❌ Skipping the type check (TypeScript, Python) → runtime errors.
- ❌ Skipping tests → regressions.
- ❌ Mixing refactor with new feature in the same PR.
- ❌ Not running `verification-before-completion` at the end.
- ❌ Not archiving a completed Spec.
- ❌ Running lint + type check + tests sequentially → dispatch in parallel (subagents or background shells, see `rules/always_do.md`).

## Quick reference

```bash
# Vite+ project: format, lint and types; tests; build
pnpm exec vp check
pnpm exec vp test run
pnpm exec vp build

# Other projects: type check (TypeScript)
npx tsc --noEmit

# Tests (Vitest)
npx vitest run

# Lint (ESLint)
npx eslint .

# Format (Prettier)
npx prettier --write .

# Build (Vite)
npm run build

# Dev server
npm run dev
```
