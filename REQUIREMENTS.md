# REQUIREMENTS

## Architecture

- x86-64 CPU
- No GPU required
- No special hardware required

## Operating System

Recommended:

- Ubuntu 22.04/24.04 in Docker/Podman, or
- Windows 10/11 with Python 3.10

## Runtime

- Python 3.8+
- Python 3.10 recommended

## Python Dependencies

Install from:

```text
TLCrafter/requirements.txt
```

Core packages include Flask, OpenAI 0.27.x, pandas, numpy, tabulate, pdfplumber, PyPDF2, and ltlf2dfa.

## External Services

Deterministic smoke tests do not need network access.

End-to-end NL-to-TL generation and LLM-based judging require an OpenAI-compatible chat-completion endpoint. For DeepSeek, set:

```bash
DEEPSEEK_API_KEY
```

This package intentionally includes an author-provided reviewer access credential in `REVIEWER_ACCESS.txt`. The credential should be capped/revocable because the final Available-badge archive may become public.

## Storage

The source artifact is small. A built container or VM will be larger depending on the base image and Python package cache.

## Packaging Note

This package includes source-based setup instructions and a `Dockerfile`. For this Available-badge package, the source-based Python workflow is the primary execution path. A pre-built Docker/Podman image or OVA VM can be archived as an optional reviewer convenience.
