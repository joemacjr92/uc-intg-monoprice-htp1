# QA Testing Strategy — HTP-1 Integration

**Status:** Assessment and proposed operating model  
**Reviewed:** 2026-12-03  
**Scope:** QA workflow orchestration across `feature-validation` and `tests-and-docs`; all test code, fixtures, and reusable QA workflows remain on `tests-and-docs`.

## Goals

The testing system should give fast feedback while a feature is being developed, broaden coverage when a change is substantial, and provide a deliberate final regression check before integration or release work.

A green result must always say exactly:
- which implementation commit was tested;
- which QA/test commit was used;
- which test tier and suites actually ran;
- whether the run was automated, simulator/fake-receiver, or physical hardware.

A passing focused run is not a full regression result. CI cannot prove physical Remote/HTP-1 behavior.

## Findings in the current workflow layout

The current layout has useful pieces, but the boundaries between them are unclear:

1. `.github/workflows/tests.yml` runs on relevant pushes to `tests-and-docs` and can also be called by the default-branch dispatcher. It runs focused Number/JSON Patch checks and Phase 5 transaction tests against the explicitly selected implementation ref.
2. `phase0-qa.yml` and `phase1-qa.yml` retain overlapping broad regression orchestration. The dispatcher selects only `phase1-qa.yml` for Tier 2; Phase 0 compatibility coverage is included there, so both workflows are not launched together.
3. Both Phase 0 and Phase 1 workflows previously had stale refs to the deleted `dev-number-entities` branch. The stale refs were corrected to `feature-validation`; the earlier failures occurred before Python setup or test execution.
4. `implementation-qa.yml` is a manually selected candidate-ref workflow and is the closest thing to a final QA gate. It runs a broad suite plus separate phase-specific suites, focused Number and transaction suites, TLS tests, repeated Dirac stress, and a read-only external BEQ catalogue validation. Several of those test groups overlap with the general regression suite and with each other.
5. Workflow names and boundaries still reflect historical implementation phases (Phase 0–5) rather than the decisions a developer needs to make: “Did my change work?”, “Did I break adjacent behavior?”, and “Is this candidate ready for final review?”

The main problem is not that there are too many tests. It is that the same tests are orchestrated by multiple workflows without a clearly documented purpose, and the implementation ref is not consistently selected or reported.

## Proposed three-tier model

### Tier 1 — Focused development checks

**Purpose:** Fast feedback during active feature development; run frequently, ideally after each meaningful development change.

**What runs:**
- The directly affected test module(s) and their closest boundary tests.
- A small shared smoke set for critical interfaces where it is cheap and useful.
- Fast correctness lint checks (at minimum Ruff F rules) for changed Python areas.
- No repeated stress loops or external catalogue fetch.

**How it runs:**
- Local focused pytest commands while iterating.
- The `Fork QA Dispatcher` workflow from the repository's default `feature-validation` branch, selecting Tier 1 and the active `feature/*` branch or, preferably, the exact candidate commit SHA.
- A push to `tests-and-docs` can still run the default quick smoke set against `feature-validation`, which validates new/changed QA tests against the current baseline. It does not automatically test an unmerged feature branch.

**Expected feedback:** Minutes, not a full-suite wait.

**Important:** The active test selection should be explicit. Do not run only Number and transaction tests for a BEQ, parser, WebSocket, or Dirac change and call that “focused QA.” Each feature phase should identify its focused suite and the relevant neighboring tests.

### Tier 2 — Broader change/regression checks

**Purpose:** Validate a substantial change, a completed feature phase, a refactor affecting shared boundaries, or a candidate before merging into the integration branch.

**What runs:**
- The complete general regression suite.
- The relevant compatibility and regression-gap suites (including Phase 0/Phase 1 coverage where applicable).
- Focused tests for the changed subsystem and directly coupled subsystems.
- Focused correctness lint.
- Coverage reporting for changed/high-risk modules where it adds useful evidence.

**How it runs:**
- The desired trigger is a manually selected feature branch or exact commit SHA when a significant development milestone is reached.
- The repository default branch is `feature-validation`. GitHub requires the manual-dispatch entry point to exist on that branch. The minimal fork-only dispatcher `.github/workflows/qa-dispatcher.yml` lives there and calls reusable QA workflows pinned to `tests-and-docs`. To run Tier 2, choose `tier2`; it calls `phase1-qa.yml` with repeated Dirac stress disabled. The dispatcher contains no tests or fixtures.
- Until that is resolved, the existing push-triggered Phase 0/Phase 1 workflows run against their configured baseline ref; they do not validate an arbitrary unmerged feature branch.
- It should be one clearly named workflow, not two workflows each repeating the same broad baseline suite.
- Do not run expensive repeated stress loops by default at this tier; run a single representative stress check only when the change touches concurrency/lifecycle behavior and the test is reasonably bounded.

**Expected feedback:** A more substantial check, used at meaningful milestones rather than every small edit.

### Tier 3 — Full final regression gate

**Purpose:** Highest-confidence automated check before a production integration decision, upstream PR preparation, or release candidate review.

**What runs:**
- Every maintained automated test, with no accidental exclusions.
- Focused correctness lint and any agreed static checks.
- High-risk concurrency/lifecycle stress tests repeated in isolation.
- Read-only BEQ catalogue build/structural validation against the current upstream source.
- Coverage reports as diagnostic evidence, not as a substitute for assertions or acceptance criteria.
- A clear test summary that records implementation SHA, QA SHA, Python/dependency versions, suites, and outcomes.

**How it runs:**
- The desired trigger is a manually selected immutable implementation commit SHA.
- The same dispatcher provides the Tier 3 entry point. It calls `implementation-qa.yml` from `tests-and-docs`; all test logic and fixtures remain isolated from production code.
- No ARM packaging, release, tag, deployment, or GitHub Pages publishing.
- If the complete suite cannot be run in one pytest invocation because of import-mode or fixture constraints, retain explicit suite partitions, document why, and ensure the partitions are non-overlapping except for intentionally repeated stress/diagnostic runs.

**Expected feedback:** Longest run; reserved for final checks, not routine iteration.

## Suggested mapping to existing files

| Current workflow | Current role | Proposed role |
|---|---|---|
| `tests.yml` | Focused Number + transaction checks | Tier 1 focused checks; reusable by the default-branch dispatcher with a selected implementation ref |
| `phase0-qa.yml` | Broad common regression + Phase 0 | Retained as a standalone compatibility workflow; not selected by the dispatcher |
| `phase1-qa.yml` | Common regression + Phase 0 compatibility + regression-gap + Phase 1/TLS checks | Tier 2 broader regression; dispatcher disables the repeated Dirac stress loop at this tier |
| `implementation-qa.yml` | Comprehensive candidate QA + BEQ catalogue validation | Tier 3 final gate; reusable by the dispatcher |
| `build.yml` | Production build/release workflow on `main` | Keep separate; never use as a QA tier |

The dispatcher maps Tier 1 to `tests.yml`, Tier 2 to `phase1-qa.yml` (which already includes Phase 0 compatibility coverage and the Phase 1 suite), and Tier 3 to `implementation-qa.yml`. The older `phase0-qa.yml` remains available for direct manual use but is not run alongside Tier 2, avoiding duplicate broad regression execution.

## Ref and reproducibility policy

1. Every workflow that checks out implementation code must expose or clearly document the implementation ref.
2. Defaults for ordinary regression against the current baseline should be `feature-validation`, never a historical/deleted development branch.
3. For a feature branch, dispatch with its exact commit SHA when practical. A branch name can move during a run; an SHA makes the result reproducible.
4. The workflow summary should print both the resolved implementation SHA and the QA branch SHA.
5. Test code, fixtures, reusable QA workflows, and QA documentation stay on `tests-and-docs`. The only exception is the minimal fork-only dispatcher `.github/workflows/qa-dispatcher.yml` on the default `feature-validation` branch. It contains no test logic and must NEVER be copied, cherry-picked, or included in an upstream PR to MaSe. A production feature branch based on `feature-validation` may inherit the file; remove it from the upstream-PR head branch before opening the PR and confirm it is absent from the PR diff. The implementation is checked out separately. Never merge the QA branch into production or upstream.
6. A test workflow failure before test execution (checkout, dependency setup, runner setup) is an infrastructure/configuration failure, not a test regression. Report the last completed step and distinguish “tests not run” from “tests failed.”

## Test organization and ownership

- Organize tests by behavior and subsystem, not only by the historical phase in which they were introduced.
- Keep focused test commands close to the feature/phase plan so the developer knows what to run after a code change.
- Maintain a small, stable smoke selection for fast feedback; do not let it silently become the only tests run.
- Avoid running the same general regression suite in multiple workflows unless the duplication is intentional and justified (for example, coverage instrumentation or a stress repeat).
- A suite excluded from a broad run must be run elsewhere in that tier, and the reason must be explicit. The final tier must account for every maintained test.
- Keep fixtures and regression-gap tests. Do not reduce coverage merely to make CI faster.
- Keep physical hardware acceptance separate, with exact build, Remote version, HTP-1 firmware, operation, and observed result recorded.

## Recommended operating sequence for a feature

1. Identify the changed behavior and list its focused tests plus adjacent safety-critical tests.
2. Iterate locally with Tier 1 commands.
3. Dispatch Tier 1 against the candidate branch/SHA when useful.
4. At a meaningful milestone, dispatch Tier 2 against the candidate SHA.
5. Address failures and rerun the relevant tier; do not mask a failing test by moving it to a non-blocking diagnostic step.
6. Before integration/upstream preparation, run Tier 3 against the exact candidate SHA.
7. Record automated evidence separately from physical Remote/HTP-1 acceptance.
8. Only then make the separately approved branch/PR/release decision.

## Running the three tiers

1. Open the repository's **Actions** tab and select **Fork QA Dispatcher**.
2. Choose `tier1`, `tier2`, or `tier3`.
3. Enter the implementation branch, tag, or immutable commit SHA. Use the full SHA for reproducible candidate validation.
4. Start the workflow and inspect the called reusable-workflow run. Each suite records the requested ref plus the resolved implementation SHA and QA SHA in its job summary.
5. The dispatcher is fork-only. Never copy, cherry-pick, or include `.github/workflows/qa-dispatcher.yml` in an upstream PR to MaSe. If a production feature branch inherits it from `feature-validation`, remove it from the PR head branch and confirm it is absent from the PR diff.

## Validation record for the stale-ref repair

The corrected workflows were exercised against the current `feature-validation` implementation at `7c0a9a0cd24b34c5d673b9eff33f65fca8ca2f57`:

- [Phase 0 QA run 47133101081](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47133101081), QA commit `13cb1f45c0139da5b6b97498ae86937ade507fe4`: checkout, common regression suite, and Phase 0 tests all passed.
- [Phase 1 QA run 47133106601](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47133106601), QA commit `29dd9af20831f346139a729995dfb95eff1283fa`: checkout, Ruff checks, common regression suite, Phase 0 compatibility, regression-gap tests, Phase 1 suite, five isolated Dirac stress repetitions, and TLS tests all passed.
- [Focused QA run 47133840815](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47133840815), QA commit `d28384a492ca903782efdd9e91ac762fcbe54739`: Number/JSON Patch and transaction coordinator jobs both passed after the path-filter/name cleanup.

These results confirm the original failures were stale-ref checkout failures, not code/test regressions. They validate the current baseline, not any unmerged feature branch. A second Phase 1 run was also triggered by a later handoff-document commit and was redundant; the first complete Phase 1 run above is the verification result to retain.

## Immediate cleanup performed alongside this assessment

- Corrected `phase0-qa.yml` and `phase1-qa.yml` so their manual defaults and fallback checkout refs use `feature-validation`.
- Added path filters to `tests.yml` so documentation-only commits do not start the focused test jobs.
- No production source, production branches, test assertions, fixtures, or release workflows were changed.
- The default branch is now `feature-validation`. A fork-only dispatcher at `.github/workflows/qa-dispatcher.yml` provides the manual Tier 1/2/3 entry point and calls reusable workflows pinned to `tests-and-docs`. The reusable workflows accept an explicit implementation branch, tag, or commit SHA. The dispatcher is a fork-maintenance exception only: it must never be copied, cherry-picked, or included in an upstream PR to MaSe. Before every upstream PR, inspect the complete diff and changed-file list and confirm this dispatcher is absent. Future production feature branches may inherit this file from `feature-validation`; remove it from any upstream-PR head branch before opening the PR. All tests, fixtures, and reusable QA logic remain on `tests-and-docs`.
