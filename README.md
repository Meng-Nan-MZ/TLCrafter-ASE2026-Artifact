# TLCrafter ASE 2026 Artifact

This package is prepared for ASE 2026 Artifact Evaluation and is scoped for the `Artifacts Available` badge. The goal is to provide a publicly archived, runnable TLCrafter web artifact with clear reviewer instructions.

## Package Layout

```text
artifact/
  artifact_abstract.md
  README.md
  REQUIREMENTS.md
  STATUS.md
  LICENSE
  REVIEWER_ACCESS.txt
  WEB_USAGE.md
  Dockerfile
  paper.pdf
  TLCrafter/
  scripts/
```

## Getting Started

Reviewers should be able to complete this section in under 30 minutes.

### Local Python Setup

From the artifact root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r TLCrafter/requirements.txt
python scripts/run_smoke_tests.py
```

On Windows PowerShell:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r TLCrafter\requirements.txt
python scripts\run_smoke_tests.py
```

Expected smoke-test output includes:

```text
LTL formula: G((request -> F(grant)))
CTL formula: EF((system reset))
STL formula: G (speed > 100 -> F[0,1] (brake_pressure > 50))
All deterministic smoke tests passed.
```

The smoke test is a quick installation check.

## Web Interface

For detailed web walkthroughs, see `WEB_USAGE.md`.

For end-to-end LLM generation, set the author-provided reviewer access credential from the artifact root:

```bash
export DEEPSEEK_API_KEY="$(cat REVIEWER_ACCESS.txt)"
```

On Windows PowerShell:

```powershell
$env:DEEPSEEK_API_KEY=(Get-Content .\REVIEWER_ACCESS.txt).Trim()
```

Then start the web interface:

```bash
cd TLCrafter/src
python frontend.py
```

Open:

```text
http://127.0.0.1:7900
```

`REVIEWER_ACCESS.txt` is intentionally included by the authors for reviewer testing. No key is needed for the smoke test.

## What Reviewers Should Check

This Available-badge package is intended to show that TLCrafter is archived and runnable:

- the web server starts locally;
- the home page opens at `http://127.0.0.1:7900`;
- a natural-language requirement can be translated into an OnionL structure;
- the final temporal-logic formula is displayed;
- the intermediate syntax tree, visualization, and explanation workflow are available.

## Container Path

The package includes a `Dockerfile` for reviewers who prefer Docker/Podman:

```bash
docker build -t tlcrafter-ae:ase2026 .
docker run --rm -p 7900:7900 -e DEEPSEEK_API_KEY="$(cat REVIEWER_ACCESS.txt)" tlcrafter-ae:ase2026
```

The source-based Python setup above is the primary path for this Available-badge package. A pre-built Docker/Podman image or OVA VM may be archived as an optional convenience for reviewers.
