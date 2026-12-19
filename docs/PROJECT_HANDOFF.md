# HTP-1 Integration — Project Handoff

> **Canonical continuity document.** Read this before any new work on this repository. It records current project status, settled decisions, repository policies, and the approved starting point for future development. Verify live GitHub state before acting; this document is not a substitute for checking branches, commits, workflows, PRs, and current framework versions.

## 1. Project identity and scope

- Repository: [joemacjr92/uc-intg-monoprice-htp1](https://github.com/joemacjr92/uc-intg-monoprice-htp1)
- Upstream: [mase1981/uc-intg-monoprice-htp1](https://github.com/mase1981/uc-intg-monoprice-htp1)
- This is the **Unfolded Circle integration for the Monoprice HTP-1**.
- Do not mix this project with the user's separate CouchOS/Couch integrations, Fire TV work, or the general UC simulator project.
- Test device used for current HTP-1 validation: `10.0.0.56`. Do not reuse the obsolete `10.0.0.141` address.
- Do not put private network topology, hostnames, credentials, or access details in public repository documentation.

## 2. Current verified repository state

Verified from GitHub on 2026-12-18:

| Branch | Current purpose | Verified reference |
|---|---|---|
| \`main\` | Clean upstream production mirror; leave unchanged without explicit approval | \`7c0a9a0cd24b34c5d673b9eff33f65fca8ca2f57\` |
| \`feature-validation\` | Canonical production runtime and integration/validation baseline; contains the fork-only QA dispatcher | \`905529dcc51f393e52148f605a65f3072551c41f\` |
| \`tests-and-docs\` | QA tests, fixtures, QA workflows, engineering documentation, and a byte-identical runtime mirror of \`feature-validation\` | \`0efbd97e923a1055e8b4ba5d2bff945b0c0ab28a\` |

The ownership split is deliberate:

- **Runtime implementation authority:** \`feature-validation\`. Production code changes are made there or on a focused production feature branch based on it.
- **QA and engineering-documentation authority:** \`tests-and-docs\`. Tests, fixtures, reusable QA workflows, test strategy, handoff documents, and validation records are maintained here.
- **Runtime mirror on the QA branch:** runtime files and production dependency/build metadata are mirrored from \`feature-validation\` so QA has a coherent implementation snapshot. This mirror is not a second production source of truth and must not be used as the base for production changes.
- QA workflows check out the selected implementation ref separately and run the QA-owned tests against that implementation. Never merge \`tests-and-docs\` into production or use it as an upstream PR source.

The runtime mirror was reconciled in commit \`0efbd97e923a1055e8b4ba5d2bff945b0c0ab28a\`. A tree-level comparison verified all 25 mirrored paths—including every file under \`intg_monoprice_htp1/\`, \`driver.json\`, \`pyproject.toml\`, \`requirements.txt\`, \`.gitignore\`, the production build workflow, and the BEQ catalogue builder—are byte-identical to \`feature-validation\`. The 58 QA/documentation/workflow assets remained on \`tests-and-docs\`; the fork-only \`qa-dispatcher.yml\` remains absent from that branch.

The repository default branch is \`feature-validation\`; \`main\` remains the upstream mirror. Do not change either branch without explicit approval. Preserve backup/safety branches; do not delete, repurpose, force-push, or rewrite branch history.

### BEQ Pre/Post routing status — integrated

BEQ Pre/Post routing is now part of the \`feature-validation\` implementation baseline, not an active candidate waiting to be merged. The former \`feature/beq-pre-post-routing\` branch is historical/superseded; inspect its current ancestry and diff before taking any action on it. Do not merge it into the current baseline.

The current behavior contract is documented in section 6 and in [PROJECT_REFERENCE.md](PROJECT_REFERENCE.md): Pre-Dirac targets \`sub1\`; Post-Dirac targets all configured/present subwoofer channels and is permitted only when Dirac is explicitly Off or Bypassed. Eligibility fails closed when required state or receiver permissions cannot be confirmed. Capacity is preflighted across all target channels before writes, and user-owned PEQ bands are preserved.

### Current QA and deployment evidence

- Tier 3 run [48452169927](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/48452169927) completed successfully on 2026-12-10 against \`feature-validation\` SHA \`905529dcc51f393e52148f605a65f3072551c41f\`. All six jobs passed, including focused BEQ, Number, transaction, broader regression, and read-only catalogue validation.
- This successful run predates the 2026-12-18 runtime-mirror reconciliation. Run Tier 3 again against the current QA branch before treating the reconciled QA snapshot as freshly validated.
- Scheduled BEQ catalogue publishing has repeatedly failed in the GitHub Pages deployment stage after catalogue build, validation, and artifact upload succeeded. The most recent observed run is [50285175723](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/50285175723). The exact deployment failure cause has not yet been established; inspect the deployment job/environment permissions and logs before changing catalogue-generation code.
- A physical HTP-1 transaction mismatch warning during deferred-volume handling remains an unresolved investigation item. Keep automated test evidence separate from physical hardware acceptance.

## 3. Non-negotiable branch and contribution policies

### Branch ownership

- **`main` is a pure copy of upstream.** Never develop on it, add fork-only workflows to it, or use it as a scratch branch.
- **`feature-validation` is the integration/validation branch.** Keep it aligned with the production baseline and use it to validate integrated production changes.
- **Focused production work belongs on a new `feature/*` branch created from the verified `feature-validation` baseline**, unless the user explicitly directs otherwise. Do not start implementation directly on `main` or `tests-and-docs`.
- **`tests-and-docs` owns QA implementation and engineering documentation.** It owns test suites, fixtures, reusable QA workflows, test-only configuration, coverage assets, handoff documents, and validation records. It also carries a runtime mirror copied from `feature-validation` for QA reproducibility; `feature-validation` remains the canonical runtime source. The sole QA-dispatcher exception is `.github/workflows/qa-dispatcher.yml` on `feature-validation`; it contains no tests or fixtures.
- Do not infer branch state from old handoff SHAs. Check GitHub before creating, updating, merging, deleting, or comparing branches.
- Do not force-push, reset, delete, repurpose, or rewrite branch history without explicit user approval. Preserve safety branches.

### Test isolation

This is a strict upstream-leak prevention policy:

1. All automated tests, test helpers, fixtures, captured test data, snapshots, coverage configuration/reports, test-only scripts, and reusable QA workflows live only on `tests-and-docs`. The one approved exception is `.github/workflows/qa-dispatcher.yml` on `feature-validation`; it is a fork-only dispatcher with no test logic.
2. Never copy, cherry-pick, merge, or temporarily place test assets or reusable QA workflow logic on `feature-validation`, production `feature/*` branches, or `main`. The dispatcher itself is allowed only on `feature-validation`. If a production feature branch inherits it from its base, remove it from the upstream-PR head branch before opening the PR.
3. The default-branch dispatcher calls reusable workflows pinned to `tests-and-docs`; those workflows check out the selected implementation ref separately and run the QA-owned tests against it. For manual dispatch, the Actions branch selector determines the implementation branch by default. The optional `implementation_ref` override is blank by default and is only for an explicit branch, tag, or immutable SHA override. Reusable workflows have no silent `feature-validation` fallback.
4. Never merge `tests-and-docs` into a production branch. Never use it as the source branch for an upstream PR.
5. Production workflows must not check out the QA suite or run pytest. Production CI and packaging are separate from QA test execution.
6. Before an upstream PR, inspect the complete diff and GitHub changed-file list. Explicitly confirm there are no tests, fixtures, QA workflows (especially `.github/workflows/qa-dispatcher.yml`), handoff/validation documents, coverage artifacts, or test-only dependency changes. Because production feature branches may be based on `feature-validation`, remove the inherited dispatcher from the upstream-PR head branch before opening the PR; its absence matches upstream and should not create a deletion in the PR diff.
7. After branch/workflow changes, verify the live branch trees. Do not rely on branch names alone to claim test isolation.

### Upstream, release, and deployment approvals

- Never push production changes to upstream, merge a PR, publish a release, tag, or deploy without the user's explicit authorization.
- An accepted/merged PR is not permission to make the next upstream change.
- Keep upstream PRs narrowly scoped to the intended production code, required runtime dependencies, and specifically approved user-facing documentation.
- Preserve MaSe attribution, badges, credits, licensing, and support wording. Do not rewrite attribution or upstream README sections as part of general cleanup.

## 4. QA workflow design

The operational three-tier design is documented in [TEST_STRATEGY.md](TEST_STRATEGY.md). The rules below describe the live structure and are mandatory for future QA changes.

### Single entry point and trigger policy

- `.github/workflows/qa-dispatcher.yml` on the default branch `feature-validation` is the **only manual QA entry point**. It is fork-only and must never be copied, cherry-picked, or included in an upstream PR to MaSe.
- A push to `feature-validation` automatically runs **Tier 1** against the exact pushed commit SHA (`github.sha`).
- The dispatcher also supports manual selection of Tier 1, Tier 2, or Tier 3. The Actions branch selector is the default implementation ref: leaving the optional override blank tests that selected branch's HEAD. An explicit branch, tag, or immutable SHA may be supplied only when intentionally overriding the selected branch. Manual Tier 1 includes the BEQ candidate suite; automatic pushes to `feature-validation` run the baseline Number and Phase 5 checks but skip BEQ candidate tests, which are ahead of the baseline implementation.
- **Tier 2 and Tier 3 are manual-only.** They never run automatically on a push.
- The reusable workflows on `tests-and-docs` do not have `push` or `workflow_dispatch` triggers. They expose `workflow_call` only and are invoked by the dispatcher. This prevents duplicate push runs and bypasses of the tier policy.
- The dispatcher calls reusable workflows pinned to `tests-and-docs`; those workflows check out the requested implementation ref separately. All tests, fixtures, and reusable QA logic remain on `tests-and-docs`.
- `.github/workflows/phase0-qa.yml` remains callable for a specific compatibility-only workflow need, but is not a separate tier and is not called by the normal dispatcher. Tier 2's `phase1-qa.yml` already includes Phase 0 compatibility coverage.
- `.github/workflows/build.yml` is production build/release automation on `main`; it is not a QA tier and must remain separate.

### Workflow responsibilities

| Workflow | Role | Trigger |
|---|---|---|
| `qa-dispatcher.yml` (`feature-validation`) | Sole manual tier selector; automatically routes pushes to Tier 1 | Push to `feature-validation`; manual dispatch for Tier 1/2/3 |
| `tests.yml` (`tests-and-docs`) | Tier 1 fast BEQ eligibility/routing/PEQ safety, Number/JSON Patch, and Phase 5 transaction checks | `workflow_call` only |
| `phase0-qa.yml` (`tests-and-docs`) | Standalone Phase 0 compatibility workflow, callable when specifically needed | `workflow_call` only |
| `phase1-qa.yml` (`tests-and-docs`) | Tier 2 broader regression, Phase 0 compatibility, regression-gap, Phase 1, TLS, and correctness checks | `workflow_call` only |
| `implementation-qa.yml` (`tests-and-docs`) | Tier 3 comprehensive regression, subsystem suites, repeated Dirac stress, and read-only BEQ catalogue validation | `workflow_call` only |
| `build.yml` | Production build/release automation | Existing production triggers; not a QA tier |

### Settled QA policies

1. Use three confidence levels: **Tier 1 focused development checks**, **Tier 2 broader change/regression checks**, and **Tier 3 full final regression gate**.
2. Tier 1 runs automatically on every push to `feature-validation`, using the exact pushed SHA. Automatic baseline pushes run the Number and Phase 5 focused checks; they skip the BEQ candidate suite because `tests-and-docs` may contain BEQ tests for a feature branch not yet integrated into `feature-validation`. Manual Tier 1 runs include the BEQ suite by default and test the selected branch's HEAD (or an explicit override). Tier 1 is the fast feedback gate, not a claim that every possible subsystem test has run. For a change outside the focused suite's scope, identify and run the relevant additional tests rather than treating Tier 1 as sufficient.
3. Tier 2 is manually selected for substantial changes and completed milestones. It runs the broader regression suite, Phase 0 compatibility, regression-gap, Phase 1, TLS, and correctness-lint checks. The dispatcher passes `include_stress: false`; repeated Dirac stress is reserved for Tier 3.
4. Tier 3 is manually selected as the final automated gate against an immutable candidate commit. It accounts for maintained automated tests, includes isolated high-risk stress checks and read-only BEQ catalogue validation, and never packages, releases, publishes, or deploys.
5. Manual Tier 1/2/3 runs are started from Actions → **Fork QA Dispatcher**. Do not dispatch the reusable workflow files individually; they intentionally expose `workflow_call` only.
6. Every implementation checkout must use the selected ref. On a `feature-validation` push, the dispatcher uses the exact event SHA (`github.sha`). On manual dispatch, leaving the override blank uses `github.ref_name`, i.e. the HEAD of the branch selected in the Actions UI. An explicit SHA override remains available for reproducible historical testing.
7. Record both the resolved implementation SHA and QA SHA with the tier and suites executed. The reusable workflows write the resolved checkout SHA to the job summary; a branch name alone is not sufficient evidence when it can move. Record which optional suites were intentionally skipped.
8. A workflow that fails before pytest starts is an infrastructure/configuration failure, not a test regression. State clearly whether tests actually ran.
9. Keep tests, fixtures, reusable QA workflows, and QA-only documentation exclusively on `tests-and-docs`. The minimal fork-only dispatcher on `feature-validation` is the sole exception and must NEVER enter an upstream PR. If inherited by a production feature branch, remove it from the upstream-PR head branch before opening the PR. Never merge `tests-and-docs` into production or upstream.
10. Automated fake-receiver tests, simulator/probe checks, build results, and physical Remote/HTP-1 acceptance are separate evidence types; never claim one proves another.

### Current verified QA results

The latest complete three-tier validation passed on 2026-12-03 against the same immutable production implementation commit, `24cddb2f0a875c0d251d7047f72d8a17817d1351`. All three runs used QA workflow commit `9a322aeea52c185936d5a990546f32f022e2eb93`.

- [Tier 1](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47157835552): **145 passed** — 110 Number entity/command-dispatch/JSON Patch tests and 35 Phase 5 transaction coordinator tests. Both jobs passed.
- [Tier 2](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47158117457): **539 passed, 1 skipped** — 250 general regression, 33 Phase 0 compatibility, 21 regression-gap, 233 Phase 1 WebSocket safety, and 2 TLS tests. Repeated Dirac stress was correctly skipped at this tier.
- [Tier 3](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47158455489): **767 passed, 1 skipped** — 250 general regression, 56 JSON Patch/compatibility, 15 BEQ/Sub1 routing, 7 state parsing, 33 Phase 0, 21 regression-gap, 233 WebSocket safety, 110 Number/command-dispatch, 35 Phase 5, and 2 TLS tests. The isolated Dirac stress test passed five repetitions, with 20 attempts per repetition (100 attempts total). The separate read-only upstream BEQ catalogue validation also passed.

The Tier 2 broader Ruff rule-family audit is diagnostic and non-blocking; it reported 632 findings. The required focused correctness lint passed. Treat those diagnostic findings as follow-up maintenance information, not as failed tests.

### QA workflow infrastructure repair

On 2026-12-03, GitHub rejected three reusable QA workflow definitions before creating jobs because `permissions: contents: read` had been placed under the `on:` key instead of at the YAML document root. The placement was corrected in `phase0-qa.yml`, `phase1-qa.yml`, and `implementation-qa.yml`. The corrected workflow files were verified to expose `workflow_call` only, with no `push` or `workflow_dispatch` triggers. The fork dispatcher remains the sole manual entry point and the only QA workflow with the automatic `feature-validation` push trigger.

The final corrected QA workflow revision was exercised end-to-end by the successful Tier 1, Tier 2, and Tier 3 runs above. Earlier zero-job failures were workflow-definition failures during the repair sequence; no tests ran in those attempts. The latest successful runs confirm that the repaired workflows now start and execute their intended suites.

No ARM build, release, deployment, or publish occurred. Automated QA does not replace physical Remote/HTP-1 acceptance.

### Upstream PR safety

Before every upstream PR to MaSe:
- Inspect the complete PR diff and GitHub changed-file list.
- Confirm no tests, fixtures, reusable QA workflows, QA documentation, coverage artifacts, or test-only dependency changes are included.
- Confirm `.github/workflows/qa-dispatcher.yml` is absent from the PR diff. If inherited from `feature-validation`, remove it from the upstream-PR head branch so it matches upstream; do not allow it to appear as an added, modified, or deleted file.
- Never merge `tests-and-docs` into a production branch or use it as an upstream PR source branch.

## 5. Current production implementation

The upstream-merged 2.5.0 work includes:

- Four Number entities:
  - Seat Shaker Trim: `/shaker/trim`, −24 to +6 dB, step 1 dB.
  - Seat Shaker LFE Gain: `/shaker/lfegain`, 0 to +12 dB, step 0.5 dB.
  - Center Channel Trim: `/channeltrim/channels/c`, −12 to +12 dB, step 0.25 dB.
  - Main LFE Channel Trim: `/channeltrim/channels/lfe`, −12 to +12 dB, step 0.25 dB.
- Number values are read from live top-level MSO state. Writes use absolute JSON Patch `replace` operations at the configured path; relative increment/decrement is resolved against live state and protected by the transaction path. Saved preset definitions are not writable fallbacks or write targets.
- Number validation rejects invalid types, non-finite values, out-of-range values, and off-step values. Device-side validation remains necessary even when the entity validates input.
- HTP-1 configurable HTTP/WebSocket port, defaulting to 80, with backward-compatible configuration behavior.
- BEQ catalogue hosting through GitHub Pages, TLS verification, validation, and compact per-entry data loading.
- BEQ placement and routing safety described below.
- Extracted JSON Patch, Number, probe, parser, and BEQ responsibilities; a smaller device boundary; and the Phase 5 transaction coordinator API.
- Dirac lifecycle visibility through the existing Dirac slot sensor.

### Number entity Remote UI caveat

The Remote UI stepper issue was traced to the Remote UI rather than this integration. Remote UI PR #99 was merged on 2026-12-02, but the published Remote UI v0.88.0 known at the time predated the fix. Do not add an integration workaround. Retest the stepper when a Remote UI build containing the fix is available. Slider/set-value behavior and increment/decrement service support are separate paths; verify the actual deployed Remote UI version before declaring the UI issue resolved.

## 6. Settled receiver and behavior contracts

### Transactions and state writes

- Serialize the complete state-changing operation, not merely an individual WebSocket frame.
- Refresh receiver state before read/modify/write operations and before deriving source, calibration, Seat Shaker preset, and absolute-volume decisions.
- Do not assume `changemso` provides a reliable acknowledgement. Observe relevant live state updates and verify touched JSON paths; use the defined fresh `getmso` fallback when convergence is not observed.
- Abort on refresh timeout, disconnect, connection-generation change, or mismatched/partial readback. Do not blindly replay an incomplete transaction after reconnect.
- Preserve the last state actually reported by the receiver. Never claim an unverified write succeeded or fabricate a rollback after the receiver has echoed a change.
- Keep transaction serialization, freshness checks, readback, and failure handling intact during refactoring. Do not change timeout values or transaction semantics as incidental cleanup.
- The Phase 5 coordinator owns transaction orchestration; the device owns transport, connection lifecycle, state readiness, refresh, and device-specific restrictions. The narrow coordinator/device API is intentional and should be completed rather than bypassed.

### BEQ placement and routing

- Never write `/peq/location` as part of BEQ load/clear.
- Never write `/peq/location` as part of BEQ load/clear. The integration must respect the receiver's current placement.
- Receiver permission: if `cal.allowBEQ` is present, it must equal `"yes"`; a missing field remains compatible/allowed. Refuse BEQ while `cal.caltoolconnected` is true.
- **Pre placement:** target only `sub1`, the HTP-1 LFE PEQ path. Pre remains eligible while Dirac is On, Off, or Bypassed because this path is before Dirac.
- **Post placement:** target every configured subwoofer output identified by `speakers.groups` entries named `subN` with `present: true`. Post is eligible only when `cal.diracactive` explicitly reports `"off"` or `"bypass"`; Dirac On, missing, malformed, or unknown states fail closed.
- Browser/search availability must use the same permission, calibration-tool, placement, and Dirac gates as loading. When unavailable, show **BEQ Unavailable** with the actual reason and preserve the Clear BEQ action if a BEQ is active.
- PEQ bands are reusable only when tagged `beq: true` (prior BEQ owned) or when the complete coefficient tuple is exactly neutral: `Fc=100`, `gaindB=0`, `Q=1`, and `FilterType=0`. A zero-gain band with any other coefficient is protected as user-configured, including a potentially bypassed filter. The receiver's slot-level `valid` flag is not a reliable indicator of populated BEQ filters.
- Allocate independently on each target channel and verify that every channel has enough capacity before creating the transaction. If any target channel is full or malformed, reject the whole load without sending partial writes. Do not automatically clean untagged/orphaned filters; users can remove them if they intentionally want to free capacity.
- Maximum 16 filters. Current mapped filter types are PeakingEQ, LowShelf, and HighShelf. Unsupported filter types and excessive filter counts are excluded/reported by the hosted catalogue pipeline.
- Normalize values to the HTP-1 BEQ application limits (frequency 10–20,000 Hz, gain −99 to +20 dB, Q 0.1–10) as documented in `docs/beq-catalogue.md`; malformed/non-finite source values fail validation.
- Clearing/replacing BEQ resets only BEQ-marked bands. Do not change unrelated PEQ bands or switch PEQ off. Legacy BEQ markers may be cleaned up across older channels, but new filters must follow the current Pre/Post channel selection.

### Dirac lifecycle and deferred volume

- Dirac switching is asynchronous. Remote acknowledgement after receiver acceptance is not proof of completion.
- Correlate the receiver-generated request ID; treat requested/running as progress only. Confirm successful completion and authoritative final MSO readback before updating the confirmed slot.
- Matching refusal/error, timeout, disconnect, generation change, or invalid final state must fail safely. Historical/unrelated replies must not affect a current request.
- While Dirac applies, reject conflicting state-changing operations. Volume requests may be accumulated and consolidated, then at most one volume write may be applied after successful completion and verified state.
- Pending volume intent is discarded on refusal, timeout, disconnect, or invalid calibration/volume metadata. Never replay it after failure.
- The existing Dirac slot sensor reports transient loading and failure state while the calibration select continues to show the confirmed slot.
- Preserve these semantics and test coverage if lifecycle ownership is extracted into a separate controller.

### Seat Shaker

- Live top-level `/shaker/trim` and `/shaker/lfegain` are the Number sources. LFE Gain is not LFE Trim.
- Recognized active output paths permit Number writes; Output Off, missing, malformed, or unknown output fails closed. Retain live values for display while output is off.
- Do not expose Mix Out Mono, Differential Mix Out, or Sub Out routing as integration controls; these are signal paths, not user-facing Seat Shaker settings.
- Preset select UI values 1–6 map to receiver indices 0–5. Preset selection changes live values; Number state follows live state.
- Do not mutate saved preset definitions when writing live Number values.

### Volume freshness and limiter

- Volume decisions must use fresh per-dependency state, including volume, volume limits, and zero-point calibration metadata. A stale unrelated snapshot must not silently authorize a write.
- The currently chosen cache freshness threshold was 0.5 seconds, with fail-closed behavior when required dependencies are stale or unavailable.
- The shared volume helper preserves calibration bounds, zero-point translation, and the 5 dB maximum-change limiter for the tested path.
- A physical HTP-1 test showed expected final volume after deferred aggregation but logged an immediate transaction mismatch warning followed by a later correct state event. The cause was not conclusively resolved. Do not dismiss the warning as harmless or add automatic retries without investigating it.

## 7. Hardware and validation evidence

Keep evidence types distinct:

- Automated tests and CI cover fake receivers, protocol paths, validation, and concurrency. They do not prove all behavior on physical hardware.
- Normal-operation use with the actual Unfolded Circle Remote and physical HTP-1 was reported as successful on 2026-11-23. Individual commands and duration were not itemized; do not inflate this into exhaustive feature acceptance.
- Limited physical HTP-1 testing of deferred volume aggregation confirmed the tested final values and 5 dB limiter behavior. The immediate mismatch warning described above remains unresolved.
- Full stress/concurrency, disconnect/reconnect during transactions, all Dirac refusal/lifecycle cases, complete BEQ placement/routing acceptance, and some power/slow-response scenarios remain separate hardware checks unless later documented with direct evidence.
- The real-device test target used for the current work is `10.0.0.56`; never publish private network access details.

When resuming hardware validation, identify the exact build/version, Remote version, HTP-1 firmware, commands performed, observed receiver state, and whether the test involved a real Remote, a fake receiver, or a direct simulator/debug session.

## 8. Architecture review — approved to defer, not approved to implement

A read-only design review was performed against the current `feature-validation` source on 2026-12-03. The user chose to put implementation work off for now. No production code was changed by this review.

The detailed findings and proposed phased plan are in [ARCHITECTURE_REVIEW.md](ARCHITECTURE_REVIEW.md). The recommended order is:

1. **Phase A — Complete the transaction coordinator boundary.** Remove obsolete compatibility delegation in `HTP1Device`; make ownership explicit and preserve transaction behavior.
2. **Phase B — Dirac lifecycle boundary.** Evaluate a dedicated controller with a narrow device interface; preserve request correlation, cancellation, command gating, and deferred-volume guarantees.
3. **Phase C — Device/module boundary cleanup.** Remove browser access to private device state, centralize duplicated input eligibility/parsing logic, and define a consistent usable-snapshot/readiness contract.
4. **Phase D — Number and maintainability cleanup.** Share pure step-validation logic without removing validation at either trust boundary; organize tests and remove only proven redundancies.

This is a proposed maintenance roadmap, not an authorization to start. When the user is ready, recheck the current code and tests, present a bounded implementation plan, and wait for approval before editing. Do not assume line numbers, call graphs, or code structure remain unchanged.

## 9. Rules for future code review and refactoring

- Review current source and current QA coverage before proposing changes. The test branch may be the only place where the full test suite exists.
- Prefer ownership improvements and removal of unnecessary indirection over splitting files for appearance.
- Do not rewrite `HTP1Device` wholesale.
- Do not move methods to another module without establishing a real dependency boundary.
- Do not change transaction timing, retries, connection lifecycle, Dirac behavior, volume coalescing, or BEQ safety as incidental cleanup.
- Do not remove defensive validation because a similar check exists in an entity or another layer. Validate at both the user/API boundary and the device/write boundary where appropriate.
- Avoid generic frameworks for a few small helpers. Use the simplest abstraction that expresses a real shared rule.
- Every behavior correction or refactor needs focused QA coverage on `tests-and-docs`; compare behavior before/after and retain existing regression coverage.
- Distinguish a verified defect from a design opportunity. Do not describe a static-review concern as a reproduced hardware failure.

## 10. New-chat startup checklist

Before any project work:

1. Read this document and [ARCHITECTURE_REVIEW.md](ARCHITECTURE_REVIEW.md). Read [PROJECT_HISTORY.md](PROJECT_HISTORY.md) only when historical evidence or prior decisions need more detail.
2. Verify live branch heads, commit ancestry, PRs, workflow definitions/runs, and the exact source tree.
3. Confirm `main` and `feature-validation` relationship before branching. Current intended baseline is identical; if not, stop and explain the divergence.
4. Confirm `tests-and-docs` still contains the QA suite and the regression workflows check out the intended production ref.
5. Identify whether the task is production code, QA/docs, or upstream contribution. Keep each change on its designated branch.
6. Present a scoped plan and wait for approval before code changes, branch rewrites, merges, releases, or deployment.
7. Update the canonical handoff and relevant QA documentation after any material approved decision or completed work.

## 11. Historical records

The previous 849-line handoff, including detailed dated validation notes and earlier plans, is preserved in [PROJECT_HISTORY.md](PROJECT_HISTORY.md). It is useful for historical evidence but may contain old branch names, superseded roadmaps, and pending statuses that were accurate only at the time. The current policies and status in this file take precedence.
