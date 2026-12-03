# Architecture Review and Deferred Maintenance Plan

**Review date:** 2026-12-03  
**Reviewed implementation:** `feature-validation` at `7c0a9a0cd24b34c5d673b9eff33f65fca8ca2f57`  
**Review type:** Read-only static design review  
**Status:** Accepted as a future starting point; implementation explicitly deferred

## Purpose

This document records the code-review findings and the decisions made about future cleanup. The goal is to make the integration easier to reason about and safer to maintain, not to refactor for appearance.

No production code, QA tests, branches, or workflows were changed as part of the review. The user chose to defer implementation until a later session.

## Review principles

- Preserve proven HTP-1 behavior and existing safety guarantees.
- Improve responsibility ownership and remove unnecessary indirection.
- Do not split large files unless the new module has a real, narrow boundary.
- Do not change transaction timing, retry policy, WebSocket lifecycle, Dirac behavior, volume coalescing, or BEQ safety as incidental cleanup.
- Keep all tests and QA assets on `tests-and-docs`.
- Treat this plan as a proposal, not authorization to implement. Reinspect current source and tests when resuming.

## Findings

### A. Finish the transaction coordinator extraction

**Priority:** High  
**Risk:** Medium; concurrency and write-verification behavior are sensitive  
**Primary files:** `intg_monoprice_htp1/device.py`, `intg_monoprice_htp1/transactions.py`

The Phase 5 work established a good division: the transaction coordinator owns transaction orchestration, while the device supplies a narrow interface for state, transport, refresh, and device-specific restrictions.

The boundary is not yet fully expressed in the call graph. `HTP1Device` retains compatibility delegation and aliases around the coordinator, including methods/properties in the family of:

- `_ensure_transactions()`
- `_execute_transaction_locked()`
- `_refresh_state_locked()`
- `_transaction_matches_state()`
- `_transaction_mismatch_path()`
- coordinator-backed lock/update-event aliases and transaction error/timeout accessors

Device operations still route through some of these wrappers.

**Proposed direction:**

1. Reinspect every wrapper and all callers; do not rely on the names above as a complete current inventory.
2. Identify the smallest explicit coordinator API needed by device operations.
3. Route operations directly through that API where ownership is genuinely coordinator-side.
4. Remove compatibility wrappers only after all callers and tests have moved.
5. Keep transport, WebSocket lifecycle, state readiness, snapshot invalidation, refresh, and HTP-1-specific restrictions on the device side.
6. Preserve the narrow device protocol/interface. Do not replace it with access to private device internals.

**Acceptance:**

- No circular delegation between device and coordinator.
- No duplicate transaction policy in the device.
- One clear owner for transaction locks, convergence tracking, final verification, and transaction failure handling.
- Device still owns transport and receiver lifecycle.
- Existing serialized-write, delayed-update, fallback-refresh, mismatch, disconnect, generation-change, and error-frame behavior remains covered.
- No behavioral change in transaction timing or retry policy unless separately approved.

### B. Evaluate a dedicated Dirac lifecycle controller

**Priority:** High  
**Risk:** High; asynchronous lifecycle and deferred-volume semantics are safety-sensitive  
**Primary file:** `intg_monoprice_htp1/device.py`; likely new module only if the interface is sound

Dirac handling is a distinct lifecycle with its own state transitions and asynchronous completion model. It currently sits inside the device alongside transport, parser publication, commands, and other receiver operations.

Responsibilities include:

- Tracking an active switch request and legal lifecycle states.
- Correlating receiver-generated request IDs and refusal replies.
- Distinguishing acceptance/progress from authoritative completion.
- Monitoring completion, timeout, cancellation, disconnect, and generation changes.
- Preventing conflicting writes during calibration.
- Capturing/coalescing volume requests while Dirac applies.
- Applying at most one validated volume update after successful completion.
- Discarding queued volume intent on failure.

**Proposed direction:**

First document the current state machine and its dependencies. Then decide whether a controller can own the lifecycle without reaching into private device state. If extracted, it should receive a small explicit set of operations/callbacks for receiver state, transaction coordination, logging, and volume application.

Do not move methods mechanically into a new file while retaining a circular dependency. The controller must have clear ownership and a testable contract.

**Acceptance:**

- Request correlation and stale/unrelated reply protection remain intact.
- `requested` and `running` remain progress only; completion requires final authoritative readback.
- Refusal, timeout, disconnect, cancellation, and invalid state release locks and clear pending volume intent correctly.
- Conflicting commands remain blocked during the apply window.
- Deferred volume aggregation, calibration bounds, zero-point translation, and the 5 dB limiter remain unchanged.
- Existing real-device traces and automated lifecycle/concurrency coverage continue to pass.

This phase should not start until Phase A has clarified transaction ownership, unless a fresh dependency analysis demonstrates a better order.

### C. Tighten device/module boundaries and state readiness

**Priority:** Medium  
**Risk:** Low to medium  
**Primary files:** `device.py`, `browser.py`, `state_parser.py`

The review identified a few small boundary issues:

1. `browser.py` reads `device._state` directly to determine PEQ placement. This couples the browser to the internal MSO snapshot layout.
2. Input eligibility logic appears in both the parser and device. There is also a device parsing entry point that delegates to the shared parser and copies only input-related values, while the full parse path already exists.
3. A full-state message may be treated as ready based on a dictionary check even though the parser rejects an empty dictionary. Refresh success and parser readiness should share a defined contract.

**Proposed direction:**

- Expose a read-only device property for the browser's actual requirement (for example, current PEQ placement or a safe eligibility property); do not expose the whole private state.
- Centralize the pure input-eligibility rule in one module and use it consistently.
- Confirm all callers before removing redundant parsing methods.
- Define the minimum structurally usable MSO snapshot and apply that definition consistently when accepting initial/full state and completing refreshes.
- Fail closed when required state is missing, malformed, or unknown.

**Acceptance:**

- Browser has no dependency on private device snapshot structure.
- One authoritative input eligibility rule.
- No duplicate/partial parser path remains unless it serves a documented distinct purpose.
- Empty and malformed full-state responses cannot incorrectly establish readiness.
- Tests cover valid, empty, malformed, and incomplete snapshots, plus refresh failure behavior.

### D. Consolidate pure Number step validation

**Priority:** Medium  
**Risk:** Low  
**Primary files:** `number.py`, `number_specs.py`, `device.py`

Entity-level and device-level Number handling both validate numeric values and step alignment. The duplicate arithmetic can drift, but the two validation boundaries serve different purposes.

**Proposed direction:**

- Extract only the pure reusable calculation for step alignment/normalization into the Number specification/helper layer.
- Use the shared calculation at both boundaries.
- Retain independent validation at the entity/API boundary and device/write boundary.
- Keep finite-number, boolean rejection, range, and live-state checks at the layer where they protect that boundary.
- Do not introduce a generic validation framework.

**Acceptance:**

- Same step/range interpretation at both layers.
- Device remains safe if invoked without the entity layer.
- Tests cover exact boundaries, floating-point step values, booleans, strings, null, NaN, infinities, and invalid current live values.

### E. Small maintainability observations

These are lower priority and should be handled only when they naturally fit a focused phase:

| Area | Observation | Guidance |
|---|---|---|
| `driver.py` | Factory lambdas may be replaceable with direct factory references | Only if framework call signature is identical |
| `media_player.py` | Some imports are deferred | Move only when import-cycle/runtime behavior is proven safe |
| Dirac QA | Lifecycle test module is large | Organize by behavior without weakening shared fixtures or assertions |
| State parser QA | Test module names are similar | Rename only if references/workflows remain clear |
| State parser | Frozen result object contains mutable collections | Consider immutable collection types only if callers do not rely on mutation |

Do not create a broad cleanup phase just to address these observations. They are not blockers.

## Deferred phased plan

The intended sequence is:

1. **Phase A — Transaction boundary completion.**
2. **Phase B — Dirac lifecycle ownership review/extraction.**
3. **Phase C — Device/module boundary and snapshot-readiness cleanup.**
4. **Phase D — Number validation and low-risk maintainability cleanup.**

The sequence may be adjusted only after fresh dependency analysis. Phase B is higher risk and should be kept separate from A.

## Work rules when resuming

1. Verify current branch heads and ensure `feature-validation` is still the intended production baseline. Current intended state is that it matches `main`; stop if that is no longer true without an explicit decision.
2. Create a focused production branch from `feature-validation`. Do not work directly on `main` or `tests-and-docs`.
3. Keep or add all tests on `tests-and-docs`; have QA workflows check out the selected production branch as implementation under test.
4. Before editing, provide a file-by-file plan, ownership changes, behavior invariants, and exact QA coverage to be added/retained. Wait for approval.
5. Make one phase at a time. Do not combine A–D into a broad refactor.
6. Run targeted tests first, then the relevant full QA workflow. Record exact run IDs and implementation SHA.
7. Compare behavior and coverage before/after. No reduction in critical regression coverage.
8. Do not merge into `feature-validation`, update `main`, open an upstream PR, release, or deploy without explicit approval.
9. Update `PROJECT_HANDOFF.md` and this document with decisions and results after each approved phase.

## Explicit current decision

**Implementation is deferred.** The review is complete as a read-only assessment. The next time this work is resumed, begin with Phase A unless the user changes the priority. Do not begin coding merely because this roadmap exists.
