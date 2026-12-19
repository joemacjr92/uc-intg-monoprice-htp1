# QA Testing Strategy — HTP-1 Integration

**Status:** Implemented operating model — authoritative QA trigger policy  
**Reviewed:** 2026-12-18  
**Scope:** QA workflow orchestration across `feature-validation` and `tests-and-docs`; all test code, fixtures, and reusable QA workflows remain on `tests-and-docs`.

## Goals

The testing system should give fast feedback while a feature is being developed, broaden coverage when a change is substantial, and provide a deliberate final regression check before integration or release work.

A green result must always say exactly:
- which implementation commit was tested;
- which QA/test commit was used;
- which test tier and suites actually ran;
- whether the run was automated, simulator/fake-receiver, or physical hardware.

A passing focused run is not a full regression result. CI cannot prove physical Remote/HTP-1 behavior.

## Current operating structure

The three-tier model is implemented. The default branch is `feature-validation`; it is the canonical runtime source and contains the fork-only dispatcher. `tests-and-docs` owns the tests, fixtures, reusable workflows, and QA documentation, and carries a byte-identical runtime mirror for reproducible QA snapshots. The mirror is not a production development base; production changes originate from `feature-validation`.

The latest complete Tier 3 run before the 2026-12-18 mirror reconciliation is [run 48452169927](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/48452169927), completed successfully on 2026-12-10 against implementation SHA `905529dcc51f393e52148f605a65f3072551c41f`. All six jobs passed. This is Tier 3 evidence only, not a new three-tier validation set, and it predates the latest QA-branch reconciliation.

- `.github/workflows/qa-dispatcher.yml` on `feature-validation` is the sole manual entry point. It is fork-only and must never be included in an upstream PR to MaSe.
- A push to `feature-validation` automatically invokes Tier 1 and passes the exact pushed commit SHA (`github.sha`) as the implementation ref.
- Manual dispatch through **Fork QA Dispatcher** selects Tier 1, Tier 2, or Tier 3 and accepts a candidate implementation ref. Use a full commit SHA for reproducible milestone/final validation.
- Tier 2 and Tier 3 are manual-only; neither is triggered by a push.
- `tests.yml`, `phase0-qa.yml`, `phase1-qa.yml`, and `implementation-qa.yml` on `tests-and-docs` are reusable workflows with `workflow_call` only. They intentionally have no `push` or `workflow_dispatch` triggers. `validate-beq-catalogue.yml` is a separate, manual-only live compatibility check (`workflow_dispatch` only). Do not add independent push triggers that duplicate the dispatcher or bypass tier selection.
- Tier 2 calls `phase1-qa.yml` with `include_stress: false`. Tier 3 calls `implementation-qa.yml` and retains the repeated Dirac stress and read-only BEQ catalogue validation.
- `phase0-qa.yml` remains callable for targeted compatibility-only needs, but it is not a fourth tier and is not launched in parallel with Tier 2. Tier 2 already includes Phase 0 compatibility tests.
- Production build/release automation is separate from this QA system.

### Trigger invariants

1. Keep the `feature-validation` push trigger only on the fork dispatcher. It must continue to run Tier 1 automatically against the pushed SHA.
2. Keep manual Tier 1/2/3 selection only on the dispatcher. Reusable workflows should remain `workflow_call`-only.
3. Never add a `tests-and-docs` push trigger to the reusable tier workflows. QA changes are validated by intentionally dispatching the appropriate tier against the selected implementation; do not cause duplicate runs merely because tests or docs changed.
4. Do not make Tier 2 or Tier 3 automatic. They are deliberate milestone/final checks.
5. Do not remove or bypass the implementation-SHA and QA-SHA provenance recorded in workflow summaries.
## Proposed three-tier model

### Tier 1 — Focused development checks

**Purpose:** Fast feedback during active feature development; run frequently, ideally after each meaningful development change.

**What runs in the current dispatcher implementation:**
- BEQ eligibility, Pre/Post channel routing, receiver permission and calibration-tool gates, exact-neutral PEQ allocation, user-filter preservation, per-channel capacity, and all-or-nothing operation construction.
- Number entity, command-dispatch, and JSON Patch tests.
- Phase 5 transaction coordinator checks and tests.
- Focused correctness lint for the BEQ implementation modules.
- No repeated stress loops or external catalogue fetch.

The BEQ suite is intentionally part of the fast Tier 1 feedback pass. It is hardware-free and uses the checked-out implementation plus QA-owned tests/fixtures. Tier 1 remains a deliberately selected fast suite and does not dynamically select tests based on changed files. For work outside its explicit coverage, identify and run the relevant focused tests in addition to Tier 1; do not treat Tier 1 alone as sufficient coverage.

**How it runs:**
- Local focused pytest commands while iterating.
- Every push to `feature-validation` automatically invokes Tier 1 through the fork-only dispatcher and tests the exact pushed SHA.
- For a separate candidate branch/SHA, manually select Tier 1 through Actions → **Fork QA Dispatcher**.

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
- Manually select `tier2` in Actions → **Fork QA Dispatcher** and provide the candidate branch or exact commit SHA.
- The dispatcher calls `phase1-qa.yml` with repeated Dirac stress disabled. Phase 1 includes Phase 0 compatibility coverage, so the separate `phase0-qa.yml` workflow is not run alongside it.
- Tier 2 is never triggered automatically by pushes. Do not add a direct push or manual-dispatch trigger to the reusable workflow.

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
| `tests.yml` | Focused BEQ + Number + transaction checks | Tier 1 fast feedback; reusable by the default-branch dispatcher with a selected implementation ref |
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

## Latest completed three-tier validation — 2026-12-03

All three tiers passed against implementation SHA `24cddb2f0a875c0d251d7047f72d8a17817d1351`, using QA workflow SHA `9a322aeea52c185936d5a990546f32f022e2eb93`.

| Tier | Result | Coverage |
|---|---:|---|
| [Tier 1 run 47157835552](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47157835552) | **145 passed** | 110 Number/command-dispatch/JSON Patch + 35 Phase 5 transaction tests |
| [Tier 2 run 47158117457](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47158117457) | **539 passed, 1 skipped** | 250 general regression + 33 Phase 0 + 21 regression-gap + 233 Phase 1 WebSocket safety + 2 TLS |
| [Tier 3 run 47158455489](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47158455489) | **767 passed, 1 skipped** | 250 general regression + 56 JSON Patch/compatibility + 15 BEQ/Sub1 + 7 state parsing + 33 Phase 0 + 21 regression-gap + 233 WebSocket safety + 110 Number/dispatch + 35 Phase 5 + 2 TLS |

Tier 2 intentionally skipped repeated Dirac stress. Tier 3 passed five isolated Dirac stress repetitions, with 20 attempts each (100 attempts total), and its separate read-only upstream BEQ catalogue validation passed.

The Tier 2 broader Ruff rule-family audit is diagnostic/non-blocking and reported 632 findings; the required focused correctness lint passed. The audit output is maintenance information, not a failed test suite.

### Workflow-definition repair verified by these runs

Earlier runs failed before jobs were created because three reusable workflow YAML files had `permissions: contents: read` nested under `on:` rather than at the document root. The placement was corrected in `phase0-qa.yml`, `phase1-qa.yml`, and `implementation-qa.yml`. The final corrected revision was then exercised successfully by all three tiers above.

The trigger policy remains unchanged: only the fork dispatcher on `feature-validation` has the automatic push trigger (Tier 1) and manual dispatch entry point (Tier 1/2/3). Reusable workflows on `tests-and-docs` remain `workflow_call`-only. A push to `tests-and-docs` does not automatically run QA tests.

## Validation record for the stale-ref repair

The corrected workflows were exercised against the current `feature-validation` implementation at `7c0a9a0cd24b34c5d673b9eff33f65fca8ca2f57`:

- [Phase 0 QA run 47133101081](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47133101081), QA commit `13cb1f45c0139da5b6b97498ae86937ade507fe4`: checkout, common regression suite, and Phase 0 tests all passed.
- [Phase 1 QA run 47133106601](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47133106601), QA commit `29dd9af20831f346139a729995dfb95eff1283fa`: checkout, Ruff checks, common regression suite, Phase 0 compatibility, regression-gap tests, Phase 1 suite, five isolated Dirac stress repetitions, and TLS tests all passed.
- [Focused QA run 47133840815](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47133840815), QA commit `d28384a492ca903782efdd9e91ac762fcbe54739`: Number/JSON Patch and transaction coordinator jobs both passed after the path-filter/name cleanup.

These results confirm the original failures were stale-ref checkout failures, not code/test regressions. They validate the current baseline, not any unmerged feature branch. A second Phase 1 run was also triggered by a later handoff-document commit and was redundant; the first complete Phase 1 run above is the verification result to retain.

## Earlier workflow repairs (historical)

- Corrected `phase0-qa.yml` and `phase1-qa.yml` fallback checkout refs to `feature-validation`. Those workflows were subsequently changed to `workflow_call`-only, so they no longer expose manual defaults.
- Added path filters to `tests.yml` while it still had a direct push trigger. That push trigger has since been removed; the reusable workflow is now `workflow_call`-only.
- No production source, production branches, test assertions, fixtures, or release workflows were changed.
- The default branch is now `feature-validation`. A fork-only dispatcher at `.github/workflows/qa-dispatcher.yml` provides the manual Tier 1/2/3 entry point and calls reusable workflows pinned to `tests-and-docs`. The reusable workflows accept an explicit implementation branch, tag, or commit SHA. The dispatcher is a fork-maintenance exception only: it must never be copied, cherry-picked, or included in an upstream PR to MaSe. Before every upstream PR, inspect the complete diff and changed-file list and confirm this dispatcher is absent. Future production feature branches may inherit this file from `feature-validation`; remove it from any upstream-PR head branch before opening the PR. All tests, fixtures, and reusable QA logic remain on `tests-and-docs`.

## Latest Tier 3 final regression validation — 2026-12-18

The complete Tier 3 run [50429531594](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/50429531594) completed successfully on 2026-12-18 (local date; GitHub timestamps are 2026-12-19 UTC).

- **Implementation branch/SHA:** `feature-validation` / `905529dcc51f393e52148f605a65f3072551c41f`
- **QA workflow branch/SHA:** `tests-and-docs` / `3d9a319f7b503c505a32ccae262355190c889985`
- **Overall result:** success; all 6 jobs completed successfully.

| Tier/job | Result | Coverage |
|---|---:|---|
| Tier 1 — `phase5-transactions` | Passed | Focused transaction coordinator checks and Phase 5 tests |
| Tier 1 — `number-tests` | Passed | Number entity, command dispatch and JSON Patch |
| Tier 1 — `beq-focused` | Passed | BEQ lint, browser/device/dispatch and PEQ safety |
| Tier 2 — `full-qa` | Passed | Focused Ruff checks, general regression, Phase 0 compatibility, regression-gap, Phase 1/WebSocket safety and verified TLS |
| Tier 3 — read-only upstream BEQ catalogue validation | Passed | Fetched upstream catalogue, built and structurally validated it, uploaded validation reports; no publishing/deployment |
| Tier 3 — full regression and compatibility matrix | Passed | General regression, Phase 2 JSON Patch/compatibility, Phase 3 BEQ/Sub1 routing, Phase 4 state parsing, Phase 0, regression-gap, full Phase 1 WebSocket safety, Number/dispatch, Phase 5 transactions, verified TLS and repeated Dirac concurrency stress |

The Tier 2 isolated Dirac stress step was intentionally skipped because Tier 2 disables repeated stress; Tier 3 ran the repeated Dirac concurrency stress test successfully. This is not a failed or omitted Tier 3 check.

The run's referenced reusable workflows (`phase1-qa.yml`, `tests.yml`, and `implementation-qa.yml`) were loaded from `tests-and-docs` at the QA SHA above. The implementation checkout matched the then-current `feature-validation` SHA exactly. This confirms automated QA for that immutable implementation revision.

**Evidence boundary:** This is a successful automated CI/fake-receiver regression result. It does not establish new physical Unfolded Circle Remote or HTP-1 hardware acceptance. Record physical validation separately with build, Remote version, HTP-1 firmware, actions and observed results.


## Deferred volume transaction readback race

The Phase 5 transaction coordinator now has a narrowly scoped post-readback convergence window for transactions that write only `/volume`.

- The coordinator records a monotonically increasing sequence for receiver patch notifications and the latest sequence associated with each JSON Pointer path.
- Immediately before requesting the authoritative `getmso` snapshot, it captures the current update sequence.
- If the full snapshot does not match the expected volume, it waits up to `POST_READBACK_CONVERGENCE_TIMEOUT` (1.5 seconds by default) for a relevant `msoupdate` received after that capture.
- A late patch confirms success only when it overlaps `/volume` and the current cached receiver state matches the complete expected transaction state.
- An unrelated patch, a wrong volume value, a receiver error, a lost/invalid state, or timeout leaves the transaction failed.
- The coordinator never resends `changemso`; there is no automatic write retry.
- This relaxation applies only to transactions whose operations all target exactly `/volume`. Other transaction paths retain strict full-snapshot verification.

The tests exercise the delayed matching volume echo, wrong-value and unrelated late patches, a genuinely unapplied write, and preservation of strict verification for non-volume transactions. All tests use a fake receiver and the normal message handler; no physical HTP-1 operations are involved.

**Protocol limitation:** The HTP-1 update protocol does not provide a transaction ID that correlates an `msoupdate` to a particular `changemso`. A matching late update therefore establishes observed state convergence after the readback request, not causal proof that this specific command produced the state. The bounded wait and exact path/value checks limit the acceptance rule; they cannot eliminate that protocol-level ambiguity.


## Latest three-tier validation — deferred volume readback correction — 2026-12-19

The full Tier 3 dispatcher run [50493740940](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/50493740940) completed successfully. All six jobs passed.

- **Implementation branch/SHA:** `feature-validation` / `e0900374f938b0c2383b62be42698a867d29cf70`
- **QA workflow branch/SHA:** `tests-and-docs` / `f64a5d342f0b044388623a254a1916dd49316854`
- **Dispatcher:** Tier 3, run number 41, attempt 1.
- **Overall result:** success; all six jobs completed successfully.

| Tier/job | Result | Coverage |
|---|---:|---|
| Tier 1 — `phase5-transactions` | Passed | Focused transaction coordinator checks and Phase 5 tests |
| Tier 1 — `number-tests` | Passed | Number entity, command dispatch and JSON Patch |
| Tier 1 — `beq-focused` | Passed | BEQ lint, browser/device/dispatch and PEQ safety |
| Tier 2 — `full-qa` | Passed | Focused Ruff correctness checks, complete general regression, Phase 0 compatibility, regression-gap tests, Phase 1 tests and verified TLS |
| Tier 3 — full regression and compatibility matrix | Passed | General regression, Phase 2 JSON Patch/compatibility, Phase 3 BEQ/Sub1 routing, Phase 4 state parsing, Phase 0, regression-gap, full Phase 1 WebSocket safety, Number/dispatch, Phase 5 transactions, verified TLS and repeated Dirac concurrency stress |
| Tier 3 — read-only upstream BEQ catalogue validation | Passed | Fetched upstream catalogue, built and structurally validated it, and uploaded validation reports; no publishing/deployment |

Tier 2 intentionally skipped its isolated Dirac acceptance stress step. Tier 3 ran the repeated Dirac concurrency stress test successfully. The Tier 3 run's separate read-only BEQ catalogue validation also passed.

The dispatcher loaded reusable workflows from `tests-and-docs` at QA SHA `f64a5d342f0b044388623a254a1916dd49316854` and tested the immutable implementation SHA shown above. The focused Tier 1 transaction suite had already passed separately in [run 50432586826](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/50432586826), with 40 transaction tests passing.

**Evidence boundary:** These are automated CI/fake-receiver results. The repeated Dirac concurrency test and BEQ validation are software checks, not physical receiver acceptance. No physical HTP-1 test was performed for this change. No Dirac filters or PEQ routing were changed. Do not infer physical Remote/HTP-1 validation from these results.
