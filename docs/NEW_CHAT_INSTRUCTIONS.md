# New Chat Handoff Instructions — HTP-1 Integration

Use this document when starting a new ChatGPT conversation about this repository. It provides the short start-up procedure and a copy/paste prompt. The canonical technical decisions and roadmap live in `docs/PROJECT_HANDOFF.md`.

## Canonical project context

Repository: https://github.com/joemacjr92/uc-intg-monoprice-htp1

**Read the complete [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) on `tests-and-docs` before doing project work.** It is the source of truth for the approved roadmap, Seat Shaker Pass 1 evidence, branch strategy, test isolation, and implementation constraints.

The live GitHub repository is authoritative for current implementation status. The handoff records intent and evidence; it is not proof that a task, test, phase, or hardware check is complete.

## Product and device distinction

This repository is the **Unfolded Circle integration for the Monoprice HTP-1**. The integration platform is Unfolded Circle; the controlled device is the HTP-1. Keep this project separate from the user's Couch device and any CouchOS/Couch-related projects, as well as Fire TV development. Do not mix their code, platforms, runtime assumptions, or branch strategies.

## Copy-and-paste prompt for the next implementation chat

```text
We're continuing work on my Unfolded Circle Monoprice HTP-1 integration.

Repository:
https://github.com/joemacjr92/uc-intg-monoprice-htp1

Read the complete project handoff first:
https://github.com/joemacjr92/uc-intg-monoprice-htp1/blob/tests-and-docs/docs/PROJECT_HANDOFF.md

The next task is the actual implementation of the Seat Shaker controls based on the completed Pass 1 investigation.

Before editing anything:

1. Verify the live GitHub branch heads, recent commits, open PRs, and relevant working state. Confirm that `tests-and-docs` is still the QA/docs branch and determine the current production implementation base. Do not assume any SHA or branch state in the handoff is still current.
2. Read the Seat Shaker Pass 1 section in PROJECT_HANDOFF.md in full. It contains the real HTP-1 MSO evidence, confirmed behavior, source review, scope, and QA plan.
3. Inspect the current published `ucapi` and `ucapi-framework` versions and verify the official NumberEntity and ButtonEntity APIs and Remote capability. Do not assume support based on unreleased code or undocumented behavior. Use official framework entities only; do not invent custom entity types or stateful-button mechanisms.
4. Reinspect the current production source in `device.py`, `sensor.py`, `remote.py`, and `selector.py` before designing changes. Confirm the existing setter, transaction, parser, sensor, and preset-select behavior against the current branch.
5. Present a concise file-by-file implementation plan and identify the exact production branch and QA branch. Wait for my agreement before changing code.

Implementation goal and constraints:

- Add a Seat Shaker Trim Number using live `/shaker/trim`: −24 to +6 dB, step 1 dB, zero decimals.
- Add a Seat Shaker LFE Gain Number using live `/shaker/lfegain`: 0 to +12 dB, step 0.5 dB, one decimal. LFE Gain is not LFE Trim.
- Read live top-level MSO values, never saved-preset values, for writable Numbers. Saved preset values are not a writable fallback.
- Keep the existing Seat Shaker Preset Select (UI 1–6 maps to receiver indices 0–5) and existing Trim, Mute, and Preset sensors. New Numbers supplement the existing entities.
- Selecting a preset updates the live top-level Trim/LFE Gain values; Number state must follow that live state. External HTP-1 UI changes must also refresh the Numbers.
- Number writes must update live settings only and must not modify saved preset definitions.
- Output Off (`/shaker/output == "off"`) blocks writes but the retained live values remain visible. Missing, malformed, or unknown output fails closed. Recognized active outputs, including `mono17`, permit writes. Do not use `enabled` as the availability gate; its semantics are not proven.
- Do not expose Mix Out Mono, Differential Mix Out, or Sub Out routing choices as integration controls. They are signal paths, not separate Seat Shaker controls.
- Reuse the existing serialized transaction/readback path and Dirac protections. No Seat Shaker write while Dirac is applying.
- Add device-level atomic Trim adjustment and Mute toggle operations that refresh and read current live state under the transaction lock. Route existing Remote +/- and mute-toggle actions through these operations to avoid stale-cache read/modify/write races.
- Add a dedicated momentary Mute ButtonEntity only if official support exists in the published framework and Remote capability is confirmed. Otherwise defer the button; do not create a custom stateful button. Existing Mute sensor remains the state source.
- Do not add Mix Out Volume, Center/LFE trims, routing selectors, or unrelated refactors in this task.

Branch and QA rules:

- Keep all tests, fixtures, QA workflows, and handoff documents exclusively on `tests-and-docs`.
- Production source changes belong on an explicitly agreed production feature branch, not on `main` or `tests-and-docs`.
- Do not merge the QA branch into a production branch or include tests/fixtures/handoff files in an upstream PR.
- Add focused QA coverage for live-value parsing, range/step/type validation, Output Off and unknown-output gating, preset/external updates, atomic Trim and Mute behavior, Dirac protection, disconnect/readback failures, and no mutation of saved presets.
- Do not run workflows or tests until we agree on the plan and I ask you to validate.
- Do not merge, open/update upstream PRs, release, deploy, or push upstream without my explicit authorization.

First response: report the verified branch/dependency state, summarize the implementation plan and any framework capability uncertainty, and wait for my approval before editing.
```

## Maintaining these handoff documents

- Keep this file and `docs/PROJECT_HANDOFF.md` on `tests-and-docs` only.
- Keep technical evidence, implementation decisions, detailed roadmap, and status in PROJECT_HANDOFF.md. Keep this file focused on new-chat startup instructions and the copy/paste prompt.
- Do not include handoff files, tests, fixtures, or QA workflows in production branches or upstream PRs.
- Update both documents on `tests-and-docs` when the next-chat task or project rules materially change.
- If this file conflicts with PROJECT_HANDOFF.md, follow PROJECT_HANDOFF.md and correct this file.
