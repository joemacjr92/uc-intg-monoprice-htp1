# Number Entity Test Plan — Archived Acceptance Record

**Original scope:** HTP-1 Number entities  
**Current status:** Implemented and merged upstream in PR #27 on 2026-12-02  
**Production baseline at last verification:** `feature-validation` and `main` both at `7c0a9a0cd24b34c5d673b9eff33f65fca8ca2f57`  
**QA ownership:** `tests-and-docs`

> This document began as a forward-looking test plan when Number entity code lived on the now-deleted `dev-number-entities` branch. That branch name and the original skip-based test arrangement are historical only. Do not recreate or check out the deleted branch. The Number entity implementation is now part of the upstream-merged production baseline.

For current project status and policies, see [PROJECT_HANDOFF.md](../PROJECT_HANDOFF.md). For the deferred code cleanup plan, see [ARCHITECTURE_REVIEW.md](../ARCHITECTURE_REVIEW.md).

## Implemented controls and metadata

| Control | Live MSO path | Min | Max | Step |
|---|---|---:|---:|---:|
| Seat Shaker Trim | `/shaker/trim` | -24 dB | +6 dB | 1 dB |
| Seat Shaker LFE Gain | `/shaker/lfegain` | 0 dB | +12 dB | 0.5 dB |
| Center Channel Trim | `/channeltrim/channels/c` | -12 dB | +12 dB | 0.25 dB |
| Main LFE Channel Trim | `/channeltrim/channels/lfe` | -12 dB | +12 dB | 0.25 dB |

All four controls support absolute `set_value` and relative `increment`/`decrement` operations. Each operation resolves to an absolute JSON Patch `replace` at its configured live MSO path. No relative JSON Patch operation is sent to the receiver.

## Acceptance contracts retained

### Live state and entity synchronization

- Number values come from the corresponding top-level live MSO path.
- Saved Seat Shaker preset values are never used as a writable Number fallback.
- Receiver state updates synchronize entity values without unnecessary polling.
- Missing or invalid numeric state is not fabricated as zero.
- Disconnect marks the entity unavailable; reconnect synchronizes from the latest receiver state.

### Input validation

Reject values that are out of range, off-step, boolean, string, null, NaN, or infinite. Reject invalid step overrides (non-finite, non-positive, or not aligned to the configured Number step). Invalid commands must not send `changemso`.

Validation remains at both the entity/API boundary and the device/write boundary. This is intentional defense in depth; future cleanup may share pure step arithmetic but must not remove either trust boundary.

### Write safety

- A valid command changes only its configured live MSO path.
- Relative adjustments use the current live value while holding the transaction lock.
- Relative adjustments clamp to configured bounds and avoid redundant boundary writes.
- Missing, malformed, off-step, or out-of-range live current values reject relative writes.
- Seat Shaker Trim and LFE Gain writes fail closed if `/shaker/output` is off, missing, malformed, or unknown.
- Center and Main LFE channel trims do not depend on Seat Shaker output.
- All four controls reject writes while disconnected or while Dirac is applying.
- Writes use the shared serialized transaction/readback path.
- Writes do not modify saved preset definitions or adjacent channel paths.

### Transaction confirmation

- Relevant matching receiver state updates can confirm a write.
- If convergence is not observed, the established fresh-state fallback runs once.
- Receiver errors, mismatching readback, refresh timeout, disconnect, or generation changes reject the operation.
- An idempotent write should not trigger unnecessary refresh work when the current value already equals the target.
- Routine entity synchronization and unrelated updates must not introduce extra reads.

## QA test ownership and current workflow

The acceptance cases remain on `tests-and-docs`; they must never be copied to production branches.

Relevant QA modules include:
- `tests/test_number_entities.py`
- `tests/test_number_device.py`
- `tests/test_number_command_dispatch.py`
- Supporting JSON Patch and transaction tests.

The current regression workflow is `.github/workflows/tests.yml` on `tests-and-docs`. Both the Number Entity and Phase 5 jobs check out `feature-validation` as implementation under test. This was corrected in commit [`401b01e`](https://github.com/joemacjr92/uc-intg-monoprice-htp1/commit/401b01e174c3da580801c969e84c2b0f714c7154) after obsolete references to deleted branches caused checkout failures before tests ran. The user confirmed the corrected workflow was good.

## Known Remote UI caveat

The Remote UI stepper issue was attributed to the Remote UI command handling, not the integration's Number implementation. Remote UI PR #99 merged on 2026-12-02, but the published v0.88.0 build known at the time predated the fix. Do not add a workaround to this integration. Retest when a Remote UI build containing the fix is available, and record its version.

## Future changes

If Number validation or entity behavior is changed during the deferred architecture work:

- Preserve all contracts above.
- Add/update tests only on `tests-and-docs`.
- Test against the selected production feature branch, currently expected to be `feature-validation`.
- Keep entity/API validation and device/write validation.
- Do not change receiver transaction timing or semantics as part of a Number cleanup.
- Update this record and the canonical project handoff after the change.

This is now a completed acceptance record, not a pending implementation plan.
