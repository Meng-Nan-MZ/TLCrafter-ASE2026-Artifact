# Artifact Abstract

## Paper title

TLCrafter: Peeling the Layers of Natural Language to Reveal Temporal Logic Specifications

## Link

Accepted paper: included in this artifact package as `paper.pdf`.

Artifact archival DOI: to be completed after uploading the final package to Zenodo, FigShare, Software Heritage, or another persistent archival repository. GitHub, Google Drive, Dropbox, and personal websites alone do not qualify for the ACM Available badge.

## Purpose

TLCrafter is an interactive tool for translating natural-language requirements into temporal-logic specifications. It supports an OnionL+ intermediate representation, structural validation, deterministic synthesis into LTL/CTL/STL formulas, visualization of the intermediate tree, and human-in-the-loop repair.

This artifact contains the runnable TLCrafter web application, source code, prompts, web UI files, documentation, an installation smoke test, an optional Dockerfile path, and an author-provided reviewer access credential. The submission is scoped for `Artifacts Available`: the tool should be archived with a DOI and made runnable for reviewers through the web interface.

## Badge

We request:

- Artifacts Available: the artifact will be uploaded to a persistent archival repository and assigned a DOI. The archived package contains source code, prompts, web UI files, documentation, a smoke test, a Dockerfile, and an author-provided reviewer access credential.

No additional badge category is requested for this package.

## Technology

The artifact targets x86-64 machines and requires Python 3.8+; Python 3.10 is recommended. No GPU is required. The web interface uses Flask and runs locally on port 7900. End-to-end LLM generation requires an OpenAI-compatible chat-completion endpoint such as DeepSeek. This package intentionally includes an author-provided reviewer access credential in `REVIEWER_ACCESS.txt`; before public archival upload, authors should ensure the credential is capped/revocable.

The included `Dockerfile` documents an optional container build path. The source-based Python workflow is the primary execution path for this Available-badge package.

## Provenance

The artifact is derived from the TLCrafter implementation accompanying the ASE 2026 paper. The package contains:

- `TLCrafter/`: source code, templates, static files, prompts, and dependencies.
- `REVIEWER_ACCESS.txt`: author-provided DeepSeek reviewer access credential.
- `WEB_USAGE.md`: reviewer-facing web interface walkthrough based on a local browser run.
- `scripts/run_smoke_tests.py`: quick installation check.
- `Dockerfile`: optional container build path.

## Instructions

1. Create a Python virtual environment, install `TLCrafter/requirements.txt`, and run the smoke test described in `README.md`.
2. Set `DEEPSEEK_API_KEY` from `REVIEWER_ACCESS.txt`.
3. Run `cd TLCrafter/src` and `python frontend.py`.
4. Open `http://127.0.0.1:7900`.
5. Follow `WEB_USAGE.md` to translate a natural-language requirement through the web interface.
