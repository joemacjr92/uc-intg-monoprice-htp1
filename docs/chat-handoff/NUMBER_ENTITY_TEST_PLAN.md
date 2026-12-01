# Number Entity Test Plan

**Scope:** HTP-1 Number entities on `dev-number-entities`  
**Test-only branch:** `tests-and-docs`  
**Status:** Test cases defined; runtime tests not yet executed.

This branch intentionally keeps test and handoff material separate from implementation branches. Its integration source is older than `dev-number-entities` and does not contain `number.py` or `HTP1Device.set_number_value()`. The JSON-patch tests run against the source on this branch. Two additional test modules now define the Number entity and device-write cases; they use module-level skips because the implementation is intentionally absent here. Those tests become active when run with the matching feature source and pinned dependencies. They have not yet been executed.

## Controls and expected metadata

| Control | MSO path | Min | Max | Step |
|---|---|---:|---:|---:|
| Seat Shaker Trim | `/shaker/trim` | -24 | 6 | 1 |
| Seat Shaker LFE Gain | `/shaker/lfegain` | 0 | 12 | 0.5 |
| Center Channel Trim | `/channeltrim/channels/c` | -12 | 12 | 0.25 |
| Main LFE Channel Trim | `/channeltrim/channels/lfe` | -12 | 12 | 0.25 |

All four controls support absolute `set_value` commands and relative `increment`/`decrement` commands. Every command is translated into an absolute `replace` at the configured live MSO path; no relative JSON-patch operation is used. Writes must not touch saved preset definitions or adjacent channel paths.

## Implementation-specific acceptance tests

### Entity registration and live synchronization

- Driver registers exactly four Number entities with the identifiers and metadata above.
- Each entity obtains its displayed value from the corresponding top-level live MSO path.
- Saved Seat Shaker preset values are never used as a Number fallback.
- A device UPDATE event causes the entity to publish the newly parsed live value without issuing `getmso`.
- A connected device with a missing or invalid numeric path reports an unknown value, not a fabricated zero.
- Disconnect marks the entity unavailable; reconnect restores the latest known live value.

### Command validation

For each control, accept minimum, maximum, and valid step-aligned values. Reject:
- Values outside the configured range.
- Values that do not align with the configured step.
- Booleans, strings, null, NaN, and positive/negative infinity.
- Invalid increment/decrement step overrides (non-finite, non-positive, or not a multiple of the configured Number step).

Invalid commands must not send `changemso`.

### Device write safety

- Each valid absolute or relative command sends one absolute `replace` operation to exactly its configured path.
- Increment/decrement use the configured Number step by default and accept a valid optional step override.
- Relative adjustments use the current live cached MSO value while holding the transaction lock, clamp at the configured minimum/maximum, and avoid a redundant write when already at the boundary.
- Relative adjustments reject an invalid, out-of-range, or off-step current live value.
- Missing or invalid live current value rejects the write.
- Seat Shaker Trim and Seat Shaker LFE Gain reject writes when `/shaker/output` is off, missing, or malformed.
- Center and Main LFE channel trims do not depend on Seat Shaker output.
- All four controls reject writes while Dirac is applying and while disconnected.
- Writes are serialized by the existing transaction lock.
- Rejection leaves the cached state and saved presets unchanged.

### Transaction confirmation and read behavior

- A matching out-of-band update to the touched path confirms the write without an additional `getmso`.
- If no matching update arrives before the convergence timeout, the existing full-state refresh fallback runs once.
- A receiver error rejects the write.
- A mismatching readback rejects the write.
- An idempotent absolute write does not trigger an unnecessary refresh when the current live value already equals the target.
- No additional reads are issued during routine Number synchronization or in response to unrelated out-of-band updates.

## Branch and validation rules

- Keep this file and all tests on `tests-and-docs`.
- `tests/test_number_entities.py` covers live-value synchronization, the device UPDATE subscription, unavailable state, command validation, and increment/decrement delegation and step validation.
- `tests/test_number_device.py` covers exact replace paths, range/step checks, relative adjustment math and clamping, output gating, Dirac/disconnect protection, and transaction confirmation/read fallback. It skips on this branch because the matching device implementation is not present.
- Do not merge `tests-and-docs` into `main`, `feature-validation`, or an upstream branch.
- The implementation-specific tests require a test environment containing the matching `dev-number-entities` source and the pinned `ucapi==0.8.0` / `ucapi-framework==1.10.0` dependencies. Do not copy implementation code into this branch merely to make the tests runnable.
- No CI workflows or remote builds are part of this test-preparation pass.
