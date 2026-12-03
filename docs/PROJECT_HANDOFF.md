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

Verified from GitHub on 2026-12-03 after adding the QA dispatcher:

| Branch | Current purpose | Verified head |
|---|---|---|
| `main` | Pristine mirror of upstream production | `7c0a9a0cd24b34c5d673b9eff33f65fca8ca2f57` |
| `feature-validation` | Default branch and integration/validation baseline; contains one fork-only QA dispatcher exception | `f78254d761af70df4702c1e3c08feda56246ec7e` |
| `tests-and-docs` | QA tests, fixtures, reusable QA workflows, and documentation | `87ccb8b5a75f7ba593ae1d06df2068ca5a743db9` |

`main` and `feature-validation` currently point to the exact same commit and tree. This was deliberate: the user wanted a clean baseline so new development starts without an inherited divergence from upstream.

The production commit is the merge of upstream PR [#27](https://github.com/mase1981/uc-intg-monoprice-htp1/pull/27), titled **HTP-1 integration: add Number entities and harden device handling**. It was merged on 2026-12-02. The PR contained 16 production files and excluded fork-only QA workflows and tests.

A safety backup was created before resetting `feature-validation`:
- `backup/feature-validation-pre-reset` preserves the former feature-validation head `119c9b8a4cbecf1a85cf7d5d94d8e7ccf4e3873f`.

Other backup and safety branches are intentionally retained. Do not delete, repurpose, or rewrite them without the user's explicit approval.

The repository default branch is `feature-validation`; `main` remains the upstream mirror. The dispatcher is fork-maintenance infrastructure only and must never appear in an upstream PR to MaSe. There were no open PRs in the fork when this state was checked. Always recheck before future work.

## 3. Non-negotiable branch and contribution policies

### Branch ownership

- **`main` is a pure copy of upstream.** Never develop on it, add fork-only workflows to it, or use it as a scratch branch.
- **`feature-validation` is the integration/validation branch.** Keep it aligned with the production baseline and use it to validate integrated production changes.
- **Focused production work belongs on a new `feature/*` branch created from the verified `feature-validation` baseline**, unless the user explicitly directs otherwise. Do not start implementation directly on `main` or `tests-and-docs`.
- **`tests-and-docs` owns all QA implementation and documentation.** It owns test suites, fixtures, reusable QA workflows, test-only configuration, coverage assets, handoff documents, and validation records. The sole exception is the minimal manual-dispatch entry point `.github/workflows/qa-dispatcher.yml` on default branch `feature-validation`; it contains no tests or fixtures.
- Do not infer branch state from old handoff SHAs. Check GitHub before creating, updating, merging, deleting, or comparing branches.
- Do not force-push, reset, delete, repurpose, or rewrite branch history without explicit user approval. Preserve safety branches.

### Test isolation

This is a strict upstream-leak prevention policy:

1. All automated tests, test helpers, fixtures, captured test data, snapshots, coverage configuration/reports, test-only scripts, and reusable QA workflows live only on `tests-and-docs`. The one approved exception is `.github/workflows/qa-dispatcher.yml` on `feature-validation`; it is a fork-only dispatcher with no test logic.
2. Never copy, cherry-pick, merge, or temporarily place test assets or reusable QA workflow logic on `feature-validation`, production `feature/*` branches, or `main`. The dispatcher itself is allowed only on `feature-validation`. If a production feature branch inherits it from its base, remove it from the upstream-PR head branch before opening the PR.
3. The default-branch dispatcher calls reusable workflows pinned to `tests-and-docs`; those workflows check out the selected implementation ref separately and run the QA-owned tests against it. The default implementation ref is `feature-validation`.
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

The detailed assessment and proposed three-tier operating model are in [TEST_STRATEGY.md](TEST_STRATEGY.md). Read it before changing QA workflow orchestration.

### Current workflow state

- `.github/workflows/qa-dispatcher.yml` on default branch `feature-validation` is the sole approved fork-only dispatcher. It has no test code and calls the reusable workflows pinned to `tests-and-docs`. **It must never be copied, cherry-picked, or included in any upstream PR to MaSe.**
- `.github/workflows/qa-dispatcher.yml` is the only workflow entry point on default branch `feature-validation`. It is fork-only and calls reusable workflows pinned to `tests-and-docs`; it must never appear in an upstream PR to MaSe.
- `.github/workflows/tests.yml` provides focused Number/JSON Patch and Phase 5 transaction checks. It is Tier 1 and accepts a candidate implementation ref when called by the dispatcher.
- `.github/workflows/phase0-qa.yml` and `.github/workflows/phase1-qa.yml` accept reusable-workflow calls and explicitly check out QA content from `tests-and-docs`. Tier 2 calls `phase1-qa.yml` only; its repeated Dirac stress loop is disabled for Tier 2 and remains enabled for direct/manual Phase 1 runs.
- `.github/workflows/implementation-qa.yml` is the comprehensive candidate-ref workflow used for Tier 3. It includes broad regression, subsystem suites, repeated Dirac stress, and read-only BEQ catalogue validation. It is called by the dispatcher and remains manually dispatchable on `tests-and-docs`.
- `.github/workflows/build.yml` is production build/release automation on `main`; it is not a QA tier and must remain separate.

### Settled QA policies

1. Use three confidence levels: **Tier 1 focused development checks**, **Tier 2 broader change/regression checks**, and **Tier 3 full final regression gate**. Their intended scope and cadence are defined in [TEST_STRATEGY.md](TEST_STRATEGY.md).
2. Tier 1 should be run frequently and target the changed subsystem plus adjacent boundary tests. A small smoke suite is useful, but Number/transaction tests alone are not sufficient for unrelated BEQ, parser, WebSocket, Dirac, or volume work.
3. Tier 2 is for substantial changes and completed milestones. It runs the common regression suite once plus Phase 0 compatibility, regression-gap, Phase 1, TLS, and correctness-lint checks. It does not repeat the isolated Dirac stress loop; that remains part of Tier 3.
4. Tier 3 is a deliberate final check against an immutable candidate commit. It should account for every maintained automated test, include high-risk isolated stress checks and read-only BEQ catalogue validation, and never package, release, publish, or deploy.
5. Every implementation checkout must use a valid, explicit ref. The ordinary baseline is `feature-validation`; candidate validation should use the selected feature branch or exact SHA. Never leave deleted branch names as workflow defaults.
6. Record both the implementation SHA and QA SHA with the test tier and suites executed. A branch name alone is not sufficient evidence when it can move.
7. A workflow that fails before pytest starts is an infrastructure/configuration failure, not a test regression. State clearly whether tests actually ran.
8. Keep tests, fixtures, reusable QA workflows, and QA-only documentation exclusively on `tests-and-docs`. The minimal fork-only dispatcher on `feature-validation` is the sole exception and must NEVER enter an upstream PR. If inherited by a production feature branch, remove it from the upstream-PR head branch before opening the PR. Never merge `tests-and-docs` into production or upstream.
9. Automated fake-receiver tests, simulator/probe checks, build results, and physical Remote/HTP-1 acceptance are separate evidence types; never claim one proves another.

### Next QA improvement

The approved dispatcher/reusable-workflow design is now in place. Run it from Actions → Fork QA Dispatcher, select the tier and implementation ref, and verify the implementation and QA SHAs in the job summary. Tier 2 skips repeated Dirac stress; Tier 3 retains the full repeated stress and BEQ catalogue validation. Before every upstream PR, verify the fork-only dispatcher is absent from the PR diff.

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
- BEQ is allowed only when current receiver state explicitly confirms `peq.location == "pre"`. Post, missing, malformed, stale/unconfirmed, or unknown placement fails closed.
- When unavailable, browser/search must not expose playable catalogue entries; display the informational **BEQ Unavailable** state with the reason that PEQ Location must be Pre-Dirac. If a BEQ is already active, preserve the Clear BEQ action.
- BEQ filters are written only to available zero-gain bands on the LFE PEQ channel, on the Pre-Dirac path. Do not duplicate filters onto independent physical subwoofer outputs or post-Dirac channels.
- Maximum 16 filters. Current mapped filter types are PeakingEQ, LowShelf, and HighShelf. Unsupported filter types and excessive filter counts are excluded/reported by the hosted catalogue pipeline.
- Normalize values to the HTP-1 BEQ application limits (frequency 10–20,000 Hz, gain −99 to +20 dB, Q 0.1–10) as documented in `docs/beq-catalogue.md`; malformed/non-finite source values fail validation.
- Clearing/replacing BEQ resets only BEQ-marked bands. Do not change unrelated PEQ bands or switch PEQ off. Legacy BEQ markers may be cleaned up, but new filters must not be written to legacy subwoofer paths.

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
