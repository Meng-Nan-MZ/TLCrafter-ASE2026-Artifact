# Web Usage Guide

This guide explains how reviewers can exercise TLCrafter through the web interface. The main goal is to show that the archived artifact is available and runnable.

This workflow was checked against the running local web UI at `http://127.0.0.1:7900`.

## 1. Start The Web Interface

From the artifact root:

```bash
export DEEPSEEK_API_KEY="$(cat REVIEWER_ACCESS.txt)"
cd TLCrafter/src
python frontend.py
```

On Windows PowerShell:

```powershell
$env:DEEPSEEK_API_KEY=(Get-Content .\REVIEWER_ACCESS.txt).Trim()
cd TLCrafter\src
python frontend.py
```

Open:

```text
http://127.0.0.1:7900
```

The reviewer access credential is intentionally included in `REVIEWER_ACCESS.txt`. Deterministic smoke tests do not use the key, but web-based LLM generation does.

## 2. Single Requirement Workflow

Use the home page for one natural-language requirement at a time.

1. Enter a requirement in the `Natural Language` text area.
2. Select `deepseek-v3` in the `Model` dropdown. The UI may show another model first depending on the saved local configuration.
3. Select the target specification type:
   - `STL`
   - `LTL`
   - `CTL`
   - `nl2spec`
4. Optional: click `Auto Detect` to let the model recommend STL/LTL/CTL and show a short reason.
5. Click `Translate to OnionL`.
6. Inspect the generated `OnionL Syntax Tree`.
7. Inspect the `Visualization` panel.
8. Inspect the `Final Result` formula.

Recommended quick example:

```text
Whenever a request is issued, a grant should eventually be provided.
```

Use `LTL` as the specification type. The result should include an OnionL-style temporal structure and an LTL formula expressing a request-response property.

Observed result from a local browser run:

```text
OnionL Syntax Tree:
(Globally (Implies (Atomic: "request is issued") (Eventually (Atomic: "grant should eventually be provided"))))

Status:
Valid Syntax

Final Result:
G((request_is_issued -> F(grant_should_eventually_be_provided)))
```

When `Auto Detect` was clicked for the same requirement, the UI recommended `LTL` and explained that the requirement describes a discrete event-ordering property with an eventuality.

## 3. Human-In-The-Loop Repair

After translation, TLCrafter shows the generated OnionL structure and performs syntax checking/repair rounds when possible.

Use:

- `Feedback`: provide a short instruction when the generated structure is semantically wrong.
- `Explain Logic`: open the `Semantic Refinement` dialog and ask the model to explain ambiguity, temporal scope, and the meaning of the current structure.
- `Adopt`: accept a suggested semantic refinement from that dialog when it is appropriate.

This workflow is meant to demonstrate that the user can inspect and repair intermediate OnionL decisions instead of treating the LLM output as a black box.

## 4. Model Settings

Open `Settings` from the top navigation bar to inspect or edit model configuration.

Observed fields in the `Model Configuration` dialog:

- model tabs such as `deepseek-v3` and `gpt-4o`;
- `API Base URL`;
- `API Key / Token`;
- `Default Tries`;
- `Default Temperature`;
- `Save All Changes`.

For DeepSeek-compatible review use:

```text
API Base URL: https://api.deepseek.com/v1
API Key / Token: value from REVIEWER_ACCESS.txt
Default Tries: 1
Default Temperature: 0.2
```

The environment variable `DEEPSEEK_API_KEY` is the recommended path for reviewers because it avoids manual copy/paste into the UI.

## 5. Batch PDF Workflow

Use `Batch Upload` in the top navigation bar to process a PDF containing multiple requirements.

1. Click `Batch Upload`.
2. The page title should be `Batch Requirement Processing`, with the subtitle `Upload PDF -> Parse -> Auto-Detect -> Generate`.
3. Drag a PDF into the upload area or click to select a PDF.
4. Click `Extract`.
5. Review the extracted natural-language requirements in `Extracted Requirements`.
6. Click `Generate Logic`.
7. Inspect the generated formulas in `Generated Specifications`.
8. Click an item to view its formula, OnionL syntax tree, and visualization.
9. Click `Export` to download the generated CSV.

Batch mode is useful for demonstrating the tool workflow over a requirements document. It is not required for the Available-badge sanity check.

## 6. What Reviewers Should Verify

For the Available badge, reviewers can verify:

- The web server starts locally.
- The home page opens at `http://127.0.0.1:7900`.
- A requirement can be translated into an OnionL structure.
- The final temporal-logic formula is displayed.
- The intermediate syntax tree and visualization are shown.
- The included API key enables LLM-backed generation, subject to provider rate limits.

## 7. Troubleshooting

If model calls fail:

- Confirm `DEEPSEEK_API_KEY` is set in the same terminal that starts `frontend.py`.
- Confirm the configured API base is `https://api.deepseek.com/v1`.
- Retry with `Default Tries` set to `1` and `Default Temperature` set to `0.2`.
- Check whether the API key has reached its rate or quota limit.

If the page opens but no final formula appears:

- Try selecting a specific target logic type instead of `Auto Detect`.
- Use a shorter requirement.
- Check the `OnionL Syntax Tree` panel for an error message.
