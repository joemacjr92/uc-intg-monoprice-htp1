# Monoprice HTP-1 Integration — Project Reference

**Repository:** [joemacjr92/uc-intg-monoprice-htp1](https://github.com/joemacjr92/uc-intg-monoprice-htp1)  
**Upstream:** [mase1981/uc-intg-monoprice-htp1](https://github.com/mase1981/uc-intg-monoprice-htp1)  
**Documentation home:** `tests-and-docs` branch, `docs/`  
**Reference last updated:** 15 December 2026

This document is the concise project map for future ChatGPT sessions. The canonical detailed status and policies remain in [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md), with QA design in [TEST_STRATEGY.md](TEST_STRATEGY.md) and deferred architecture findings in [ARCHITECTURE_REVIEW.md](ARCHITECTURE_REVIEW.md). Always recheck live GitHub state before acting; this snapshot is not a substitute for verifying branches, commits, workflows, pull requests and source.

## 1. Project identity and strict separation

This repository is the **Unfolded Circle Remote 2/3 integration for the Monoprice HTP-1**.

- Repository: `joemacjr92/uc-intg-monoprice-htp1`.
- Upstream project: `mase1981/uc-intg-monoprice-htp1`.
- The integration controls and monitors the HTP-1 through its HTTP/WebSocket controller API.
- This project is strictly separate from the user's CouchOS/Couch integrations and other device projects. Never mix their code, architecture, API assumptions, documentation, release procedures or context.
- Do not publish private network topology, hostnames, credentials or device access details in repository documentation.
- The HTP-1 used for recent physical validation was `10.0.0.56`; the obsolete `10.0.0.141` address must not be reused.

## 2. Branch ownership and repository policy

The live GitHub branch heads checked on 15 December 2026:

| Branch | Purpose | Live head at reference creation |
|---|---|---|
| `main` | Pristine mirror of upstream production | `7c0a9a0cd24b34c5d673b9eff33f65fca8ca2f57` |
| `feature-validation` | Integration/validation baseline; default branch; includes fork-only QA dispatcher | `905529dcc51f393e52148f605a65f3072551c41f` |
| `tests-and-docs` | All QA implementation, tests, fixtures, reusable QA workflows and engineering documentation | `eb1cff9c0e735b65fc77875af5b437c1225a3692` |
| `feature/beq-pre-post-routing` | Focused BEQ Pre/Post routing production candidate | `296778eb18cc96eae0a81b3b48b6e83ce3a98293` |

These SHAs are a dated checkpoint. Recheck before every action.

### Required branch rules

1. **All project documentation stays on `tests-and-docs` only.** This includes project references, handoffs, decision records, QA plans, validation records and chat-start prompts. Never add these documents to `main`, `feature-validation`, production `feature/*` branches or an upstream PR.
2. `main` is a pure copy of upstream. Do not develop on it or add fork-only workflows.
3. `feature-validation` is the integration/validation branch. It is the repository default branch and contains the minimal fork-only QA dispatcher `.github/workflows/qa-dispatcher.yml`. That dispatcher is the sole exception to the general test isolation rule and must never enter an upstream PR.
4. Focused production work belongs on a new `feature/*` branch created from the verified `feature-validation` baseline, unless the user explicitly directs otherwise.
5. All test code, fixtures, captured data, reusable QA workflows, coverage assets, test-only scripts and QA documentation live only on `tests-and-docs`.
6. Never merge `tests-and-docs` into a production branch or use it as an upstream PR source.
7. GitHub is authoritative. Do not infer branch state from an old handoff or local checkout.
8. Never force-push, reset, delete, repurpose or rewrite branch history without explicit approval. Preserve all safety/backup branches.
9. No upstream PR, merge, release, tag, deployment or publish without explicit user authorization. Approval for one action is not approval for the next.
10. Before an upstream PR to MaSe, inspect the complete diff and changed-file list. Confirm that tests, fixtures, reusable QA workflows, QA documentation, coverage artifacts, test-only dependency changes and `.github/workflows/qa-dispatcher.yml` are absent. If the dispatcher is inherited from `feature-validation`, remove it from the upstream-PR head branch so it matches upstream; do not allow it to appear as a deletion in the PR diff.

## 3. Current project status

### Production baseline

The handoff records the upstream-merged 2.5.0 production work, including:

- Media-player power, volume, mute, input and surround-mode controls.
- Customizable Remote entity with Main, Pad and Toggles pages.
- Select entities for Input, Calibration, Surround Mode and Seat Shaker Preset.
- Live sensor entities for receiver, audio, video, Dirac, connection and BEQ state.
- Four Number entities:
  - Seat Shaker Trim: `/shaker/trim`, −24 to +6 dB, 1 dB steps.
  - Seat Shaker LFE Gain: `/shaker/lfegain`, 0 to +12 dB, 0.5 dB steps.
  - Center Channel Trim: `/channeltrim/channels/c`, −12 to +12 dB, 0.25 dB steps.
  - Main LFE Channel Trim: `/channeltrim/channels/lfe`, −12 to +12 dB, 0.25 dB steps.
- Configurable HTP-1 HTTP/WebSocket port, default 80.
- Hosted BEQ catalogue with HTTPS certificate-chain and hostname verification, compact per-entry loading and category/search support.
- Extracted JSON Patch, Number, probe, parser and BEQ responsibilities, a smaller device boundary and the Phase 5 transaction coordinator API.
- Dirac lifecycle visibility through the Dirac Slot sensor.

The current README is the public feature/installation reference. Do not copy private engineering details into it.

### Active BEQ Pre/Post routing candidate

The handoff identifies BEQ Pre/Post routing as the active focused production candidate. The production branch is `feature/beq-pre-post-routing`; the QA tests and workflows are on `tests-and-docs`.

The branch head observed at reference creation is `296778eb18cc96eae0a81b3b48b6e83ce3a98293`, whose tip commit is a README clarification. The handoff's earlier implementation SHA (`712b0c33...`) is stale relative to this current branch head. Do not assume that old SHA is still the current candidate; inspect its ancestry and full diff before running QA or proposing integration.

The handoff records an isolated local run of the focused BEQ suite with **42 passed** against a local copy of the candidate implementation and a representative MSO fixture. This is not a GitHub Actions result or full regression result. It explicitly says to dispatch Tier 1 against the candidate SHA before treating CI as validated.

No merge into `feature-validation` or `main`, upstream PR, release, deployment or physical HTP-1 acceptance for the BEQ Pre/Post candidate was recorded in the handoff. Verify current PR and branch state before assuming otherwise.

## 4. BEQ safety and placement contract

These are settled behavioral requirements. Preserve them unless the user explicitly approves a change supported by evidence and tests.

### Placement

- Never write `/peq/location` as part of BEQ load or clear. Respect the receiver's current PEQ placement.
- **Pre-Dirac:** target only `sub1`, the HTP-1 LFE PEQ path. Pre remains eligible while Dirac is On, Off or Bypassed because the path is before Dirac.
- **Post-Dirac:** target every configured subwoofer output represented by `speakers.groups` entries named `subN` with `present: true`. Post is eligible only when `cal.diracactive` explicitly reports `"off"` or `"bypass"`. Dirac On, missing, malformed or unknown state must fail closed.
- Browser/search availability and filter loading must use the same permission, calibration-tool, placement and Dirac gates.
- If unavailable, show **BEQ Unavailable** with the actual reason. Preserve Clear BEQ when a filter is active.

### Receiver permission and calibration tool

- If `cal.allowBEQ` is present, it must equal `"yes"`; missing remains backward-compatible/allowed.
- Refuse BEQ while `cal.caltoolconnected` is true.

### PEQ band ownership and allocation

- A band is reusable only when tagged `beq: true` (previously owned by BEQ) or its complete coefficient tuple is exactly neutral: `Fc=100`, `gaindB=0`, `Q=1`, `FilterType=0`.
- A zero-gain band with any other coefficient is protected as user-configured, including a potentially bypassed filter. Slot-level `valid` is not a reliable indicator of populated BEQ filters.
- Allocate independently on every target channel and preflight all channels before creating the transaction. If any target channel is full or malformed, reject the entire load without partial writes.
- Do not automatically clean untagged/orphaned filters. Users may remove them deliberately to free capacity.
- Maximum 16 filters. Current mapped filter types are PeakingEQ, LowShelf and HighShelf.
- Normalize to HTP-1 limits: frequency 10–20,000 Hz, gain −99 to +20 dB, Q 0.1–10. Reject malformed/non-finite values.
- Clear/replace only BEQ-marked bands. Do not alter unrelated PEQ bands or turn PEQ off.
- Legacy BEQ markers may be cleaned across older channels, but newly loaded filters must follow the current Pre/Post channel selection.

## 5. Core architecture and write-safety contracts

### Transactions and live state

- Serialize the complete state-changing operation, not just an individual WebSocket frame.
- Refresh receiver state before read/modify/write operations and before deriving source, calibration, Seat Shaker preset and absolute-volume decisions.
- Do not assume `changemso` is a reliable acknowledgement. Observe relevant live state updates and verify touched JSON paths; use the defined fresh `getmso` fallback if convergence is not observed.
- Abort on refresh timeout, disconnect, connection-generation change or mismatched/partial readback. Do not blindly replay an incomplete transaction after reconnect.
- Preserve the last state actually reported by the receiver. Never claim an unverified write succeeded or fabricate a rollback after the receiver echoed a change.
- Phase 5 coordinator owns transaction orchestration. The device owns transport, connection lifecycle, state readiness, refresh and device-specific restrictions. Keep this narrow ownership boundary intact.

### Dirac lifecycle

- Dirac switching is asynchronous. Receiver acceptance is not proof that calibration has finished applying.
- Correlate the receiver-generated request ID. Treat requested/running as progress only; confirm successful completion and authoritative final MSO readback before updating the confirmed slot.
- Matching refusal/error, timeout, disconnect, generation change or invalid final state must fail safely. Historical/unrelated replies must not affect the current request.
- While Dirac applies, reject conflicting state-changing operations.
- Volume requests may be accumulated/consolidated, with at most one volume write after successful Dirac completion and verified state.
- Discard pending volume intent on refusal, timeout, disconnect or invalid calibration/volume metadata. Never replay it after failure.
- The Dirac Slot sensor reports transient loading/failure while the Calibration select continues to show the confirmed slot.

### Seat Shaker

- Live top-level `/shaker/trim` and `/shaker/lfegain` are the Number sources. LFE Gain is not LFE Trim.
- Recognized active output paths permit Number writes. Output Off, missing, malformed or unknown output fails closed; retain live values for display while output is off.
- Do not expose Mix Out Mono, Differential Mix Out or Sub Out routing as integration controls; they are signal paths, not user-facing Seat Shaker settings.
- Preset UI values 1–6 map to receiver indices 0–5. Preset selection changes live values; Number state follows live state.
- Never mutate saved preset definitions when writing live Number values.

### Volume

- Volume decisions require fresh per-dependency state, including volume, volume limits and zero-point calibration metadata. Stale required dependencies must not authorize a write.
- The selected cache freshness threshold is 0.5 seconds, with fail-closed behavior when required dependencies are stale/unavailable.
- Preserve calibration bounds, zero-point translation and the 5 dB maximum-change limiter.
- A physical HTP-1 test showed expected final volume after deferred aggregation but logged an immediate transaction mismatch warning followed by a later correct state event. Its cause was not conclusively resolved. Do not dismiss it as harmless or add automatic retries without investigation.

## 6. QA and validation model

All QA implementation and test assets live on `tests-and-docs`.

### Three tiers

| Tier | Purpose | Execution |
|---|---|---|
| Tier 1 | Focused development checks: BEQ eligibility/routing/PEQ safety, Number/JSON Patch and Phase 5 transaction tests | Automatic on pushes to `feature-validation` via the fork dispatcher; manual against selected candidate branch/SHA |
| Tier 2 | Broader regression, compatibility, regression-gap, Phase 1/WebSocket safety, TLS and correctness checks | Manual only; repeated Dirac stress disabled |
| Tier 3 | Full final regression, isolated repeated high-risk stress and read-only BEQ catalogue validation | Manual only, preferably against immutable candidate SHA |

Operational details:

- `.github/workflows/qa-dispatcher.yml` on `feature-validation` is the sole manual QA entry point and the only QA workflow with an automatic push trigger.
- Reusable workflows on `tests-and-docs` are `workflow_call` only. Do not dispatch them directly or add independent push/manual triggers.
- Tier 1 automatic pushes run baseline Number and Phase 5 checks and skip candidate BEQ tests when the BEQ candidate is not integrated into the baseline. Manual Tier 1 includes the BEQ suite by default.
- Tier 2 uses `phase1-qa.yml` and includes Phase 0 compatibility; repeated Dirac stress is disabled.
- Tier 3 uses `implementation-qa.yml`, includes repeated Dirac stress and read-only BEQ catalogue validation. It never packages/releases/deploys.
- Record exact implementation SHA, QA SHA, tier, suites and skipped optional checks. A branch name alone is not reproducible evidence.
- A workflow failure before pytest begins is infrastructure/configuration failure, not a test regression.
- Fake-receiver tests, simulator/probe checks, package builds and physical Remote/HTP-1 acceptance are separate evidence categories.

### Last recorded complete CI evidence

The handoff's latest complete three-tier validation is dated 3 December 2026, against implementation SHA `24cddb2f0a875c0d251d7047f72d8a17817d1351` and QA workflow SHA `9a322aeea52c185936d5a990546f32f022e2eb93`:

- [Tier 1](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47157835552): **145 passed**.
- [Tier 2](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47158117457): **539 passed, 1 skipped**.
- [Tier 3](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/47158455489): **767 passed, 1 skipped**; isolated Dirac stress passed five repetitions of 20 attempts each, and read-only upstream BEQ catalogue validation passed.

These are the latest results recorded in the handoff, not a claim that they tested the current BEQ candidate or current branch heads. The candidate's 42-test local run is separate and does not replace Tier 1 CI.

## 7. Physical validation status and caveats

- Normal-operation use with the actual Unfolded Circle Remote and physical HTP-1 was reported successful on 23 November 2026. Individual commands and duration were not itemized; do not describe it as exhaustive feature acceptance.
- Limited physical testing of deferred volume aggregation confirmed the tested final values and 5 dB limiter behavior.
- The immediate transaction mismatch warning described above remains unresolved.
- Full stress/concurrency, disconnect/reconnect during transactions, all Dirac refusal/lifecycle cases, complete BEQ placement/routing acceptance and some power/slow-response scenarios remain separate hardware checks unless later recorded with direct evidence.
- Automated QA does not prove physical Remote/HTP-1 behavior.
- For any new hardware test, record exact integration build/version, Remote version, HTP-1 firmware, commands performed, observed receiver state and whether it used the physical Remote, fake receiver or direct simulator/debug session.

## 8. Deferred architecture work — not authorized

A read-only architecture review was completed on 3 December 2026. The user chose to defer implementation. The suggested order is:

1. Complete the Phase 5 transaction coordinator boundary and remove obsolete compatibility delegation from `HTP1Device`.
2. Evaluate a dedicated Dirac lifecycle controller with a narrow device interface, preserving request correlation, cancellation, command gating and deferred-volume guarantees.
3. Improve device/module boundaries: remove browser access to private device state, centralize duplicated input eligibility/parsing and define a consistent usable-snapshot/readiness contract.
4. Share pure Number step-validation logic without removing validation at either trust boundary; organize tests and remove only proven redundancies.

See [ARCHITECTURE_REVIEW.md](ARCHITECTURE_REVIEW.md). This is a proposal, not approval to start. Reinspect current source and QA coverage, present a bounded plan and wait for authorization before editing.

## 9. Essential documents

All are maintained on `tests-and-docs`:

- [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) — canonical current status, branch policies, behavior contracts, QA results and approved starting point. Read first.
- [TEST_STRATEGY.md](TEST_STRATEGY.md) — three-tier QA architecture and operational instructions.
- [ARCHITECTURE_REVIEW.md](ARCHITECTURE_REVIEW.md) — deferred architecture findings and proposed cleanup sequence.
- [NEW_CHAT_INSTRUCTIONS.md](NEW_CHAT_INSTRUCTIONS.md) — existing concise startup guide.
- [PROJECT_HISTORY.md](PROJECT_HISTORY.md) — historical engineering record; may contain superseded branch names, roadmaps and statuses.
- [beq-catalogue.md](beq-catalogue.md) — BEQ catalogue data and application constraints.
- [README](../README.md) — public-facing functionality, setup and installation.

When documents conflict, use the explicitly current section in `PROJECT_HANDOFF.md`, then verify against live code, branch state and current QA evidence. Historical notes are not live status.

## 10. New-chat startup prompt

> We are continuing work on my Unfolded Circle integration for the Monoprice HTP-1: https://github.com/joemacjr92/uc-intg-monoprice-htp1.
>
> This is the Unfolded Circle HTP-1 integration only. Keep it completely separate from my CouchOS/Couch projects and all other integrations.
>
> First read `docs/PROJECT_REFERENCE.md`, `docs/PROJECT_HANDOFF.md`, `docs/TEST_STRATEGY.md`, and the relevant sections of `docs/ARCHITECTURE_REVIEW.md` from the **tests-and-docs** branch. Check the live GitHub branch heads, source, open PRs and latest relevant workflow runs before making assumptions. GitHub is authoritative; do not assume a local checkout is current.
>
> Preserve branch ownership: `main` is a pristine upstream mirror; `feature-validation` is the integration/validation baseline and owns the minimal fork-only QA dispatcher; focused production work belongs on a new `feature/*` branch from a verified `feature-validation` baseline; all tests, fixtures, reusable QA workflows and **all engineering/project documentation** stay on `tests-and-docs`.
>
> Never merge `tests-and-docs` into production or use it as an upstream PR source. Before any upstream PR, ensure tests, fixtures, QA workflows/docs and the fork-only dispatcher are absent from its diff.
>
> Do not force-push, reset, delete or rewrite branches. Do not create an upstream PR, merge, tag, release, deploy or publish without my explicit approval.
>
> Preserve the receiver safety contracts: complete transaction serialization and fresh-state/readback verification; asynchronous Dirac request correlation and safe deferred-volume handling; fail-closed Seat Shaker eligibility; 5 dB volume limiter; and the BEQ Pre/Post routing, permission, calibration-tool, PEQ ownership and all-channel preflight rules.
>
> The handoff identifies BEQ Pre/Post routing as the active candidate. Verify the current `feature/beq-pre-post-routing` head and ancestry because the handoff's earlier candidate SHA is stale. The recorded 42-test local BEQ run is not CI. Dispatch the appropriate QA tier against the exact candidate SHA only when the task and authorization are clear.
>
> Keep automated tests, fake receiver/simulator checks, package builds and physical Remote/HTP-1 validation as separate evidence. Start by reporting the current repository state and the next approved task. Present a scoped plan and wait for approval before code changes or any protected GitHub action.

---

*This project reference is a navigation and continuity snapshot, not a replacement for source review. Update it on `tests-and-docs` after material decisions or completed milestones. Never put it on a production branch or in an upstream PR.*
