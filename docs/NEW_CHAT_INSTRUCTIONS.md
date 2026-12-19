# New Chat Handoff Instructions — HTP-1 Integration

Use this document when starting a new ChatGPT conversation about this repository. It is the short startup guide; the canonical technical status and policies live in `docs/PROJECT_HANDOFF.md`.

## Read first

1. Read the complete [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md).
2. Read [TEST_STRATEGY.md](TEST_STRATEGY.md) before changing or running QA workflows; it defines the three testing tiers and current cleanup priorities.
3. Read [ARCHITECTURE_REVIEW.md](ARCHITECTURE_REVIEW.md) if continuing the deferred cleanup work.
4. Consult [PROJECT_HISTORY.md](PROJECT_HISTORY.md) only when detailed historical evidence or an older decision needs to be recovered.

Repository: https://github.com/joemacjr92/uc-intg-monoprice-htp1

This repository is the **Unfolded Circle integration for the Monoprice HTP-1**. Do not mix it with the user's separate CouchOS/Couch integrations, Fire TV work, or general UC simulator project.

## Current starting point

Verified from GitHub on 2026-12-18:

- `main`: `7c0a9a0cd24b34c5d673b9eff33e3d66e9674e0` — clean upstream production mirror.
- `feature-validation`: `905529dcc51f393e52148f605a65f3072551c41f` — canonical runtime implementation and fork-only QA dispatcher.
- `tests-and-docs`: verify the live branch head — QA/docs authority, plus a runtime mirror synced from `feature-validation` in commit `0efbd97e923a1055e8b4ba5d2bff945b0c0ab28a` and verified byte-identical across 25 paths.
- BEQ Pre/Post routing is integrated into `feature-validation`; `feature/beq-pre-post-routing` is historical/superseded, not an active candidate.
- Tier 3 run [48452169927](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/48452169927) passed against the current `feature-validation` runtime on 2026-12-10. It predates the latest QA-branch reconciliation; rerun Tier 3 before claiming the reconciled branch is freshly validated.
- The scheduled catalogue publish workflow's deployment stage has been failing; the latest known run is [50285175723](https://github.com/joemacjr92/uc-intg-monoprice-htp1/actions/runs/50285175723). Exact cause remains unconfirmed.

These references are verified checkpoints, not substitutes for checking live GitHub state before future work.

## QA trigger rules — do not regress

- `.github/workflows/qa-dispatcher.yml` on `feature-validation` is the only manual QA entry point. A push to `feature-validation` automatically runs Tier 1 against the exact pushed SHA.
- Tier 2 and Tier 3 are manual-only through **Fork QA Dispatcher**.
- Reusable QA workflows on `tests-and-docs` (`tests.yml`, `phase0-qa.yml`, `phase1-qa.yml`, and `implementation-qa.yml`) must remain `workflow_call`-only. Do not add `push` or `workflow_dispatch` triggers to them.
- Tier 2 calls `phase1-qa.yml` with Dirac stress disabled; Tier 3 calls `implementation-qa.yml` with the complete final checks.
- Do not create parallel push-triggered QA runs on `tests-and-docs`. Keep the dispatcher as the sole trigger/orchestration point and preserve implementation/QA SHA provenance.
- The dispatcher is fork-only and must never be copied, cherry-picked, or included in an upstream PR to MaSe. Keep all tests, fixtures, reusable workflows, and QA docs on `tests-and-docs`.

## Copy-and-paste prompt

```text
We're continuing work on my Unfolded Circle integration for the Monoprice HTP-1.

Repository:
https://github.com/joemacjr92/uc-intg-monoprice-htp1

Read these documents on tests-and-docs first:
- docs/PROJECT_HANDOFF.md
- docs/TEST_STRATEGY.md
- docs/ARCHITECTURE_REVIEW.md
- docs/NEW_CHAT_INSTRUCTIONS.md

Before doing any work:
1. Verify live GitHub branch heads, recent commits, open PRs, workflow definitions/runs, and current source. Do not assume the handoff SHAs remain current.
2. Confirm main and feature-validation relationship. `main` must remain a pure mirror of upstream. `feature-validation` must retain the same production baseline plus only the approved fork-only QA dispatcher; do not mistake the dispatcher-only commit for production divergence.
3. Follow the QA trigger rules above and TEST_STRATEGY.md exactly: feature-validation pushes run Tier 1 automatically; Tier 2/3 are manual through the dispatcher; reusable workflows on tests-and-docs remain workflow_call-only. Candidate implementation refs are passed to reusable workflows.
4. Keep this repository separate from all CouchOS/Couch projects and the general UC simulator.
5. Do not edit code, rewrite branches, merge, open/update upstream PRs, release, or deploy until I approve a specific plan.

If resuming the deferred architecture work:
- Begin with Phase A in ARCHITECTURE_REVIEW.md: finish the transaction coordinator boundary.
- Reinspect the current code and tests; the previous review's method names and call graph are starting clues, not guaranteed current facts.
- Present a file-by-file plan, behavior invariants, and QA coverage before editing.
- Work on a focused production feature/* branch created from the verified feature-validation baseline.
- Keep test changes on tests-and-docs.
- Follow TEST_STRATEGY.md: focused Tier 1 during development, broader Tier 2 at meaningful milestones, and Tier 3 full regression against the exact candidate SHA before final review.
- Preserve transaction timing, state freshness, readback, disconnect/generation safety, Dirac lifecycle, deferred-volume behavior, and BEQ rules.
- Complete one phase at a time and wait for my approval before proceeding to the next phase.

Do not treat this prompt as authorization to start implementation. First report the verified repository state and ask what I want to work on.
```

## Document ownership

- `PROJECT_HANDOFF.md`: current status, settled decisions, policies, behavior contracts, and startup checklist.
- `.github/workflows/qa-dispatcher.yml`: fork-only Actions entry point on `feature-validation`; never include it in upstream PRs to MaSe.
- `ARCHITECTURE_REVIEW.md`: deferred design findings, phased cleanup plan, and implementation guardrails.
- `PROJECT_HISTORY.md`: preserved historical handoff notes and dated evidence; old statuses and branch references are historical only.
- `chat-handoff/NUMBER_ENTITY_TEST_PLAN.md`: archived Number entity acceptance plan and completion pointer.

Keep all of these files on `tests-and-docs`. Do not include them in production branches or upstream PRs. If this document conflicts with PROJECT_HANDOFF.md, follow PROJECT_HANDOFF.md and correct this file.
