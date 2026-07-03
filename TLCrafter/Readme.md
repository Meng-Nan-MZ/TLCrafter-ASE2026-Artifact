## Overview

> **TLCrafter** is an advanced interactive framework designed to bridge the gap between ambiguous natural language (NL) requirements and rigorous formal temporal logic specifications.

By utilizing the **OnionL** intermediate representation, TLCrafter systematically "peels" the complexity of human language into structured logic layers. The tool excels at detecting and resolving inherent ambiguity by using Large Language Models (LLMs) to map formal subformulas back to their corresponding natural language fragments, allowing users to iteratively refine their formalizations.

------

## Key Features

- **Multi-Logic Support:** Seamlessly translates natural language into **STL** (Signal Temporal Logic), **LTL** (Linear Temporal Logic), and **CTL** (Computation Tree Logic).
- **OnionL Representation:** Employs a structured, object-oriented intermediate tree (including nodes like `MetricScope`, `Relation`, and `ASP`) to ensure mathematical rigor.
- **Self-Fixing Loop:** Features an automated **[Check-Fix-Check]** cycle that captures syntax errors via a dedicated grammar checker and repairs them iteratively.
- **Layered Visualization:** Integrates `Mermaid.js` to render abstract logic trees into intuitive, visual diagrams directly within the web interface.
- **Intelligent Logic Detection:** Includes an AI-powered classifier that recommends the most appropriate temporal logic type based on the input sentence.
- **Extensible Backend:** Built to support multiple LLM providers, including **DeepSeek** and **GPT-4**, via a unified `config.json` management system.

------

## Installation

### 1. Prerequisites

Ensure you have **Python 3.8+** installed. You can install all necessary dependencies using the provided `requirements.txt` file:

```bash
pip install -r requirements.txt
```

Alternatively, you can install the core packages manually:

```bash
pip install flask pandas numpy openai==0.27.4 ltlf2dfa tabulate pdfplumber PyPDF2
```

> [!IMPORTANT] This project currently utilizes the `openai 0.27.x` API interface for model communication. Ensure you do not upgrade to 1.0.0+ unless you update the implementation.

### 2. Configuration

API keys and model parameters (temperature, retry limits, etc.) can be configured through the **Settings** modal in the Web UI or by editing the `config.json` file:

- **DeepSeek:** Requires an API key and compatible base URL.
- **OpenAI:** Requires a standard API key and optional organization ID.

For local testing without writing secrets into `config.json`, set an environment variable before starting the server:

```bash
export DEEPSEEK_API_KEY=your_key_here
```

On Windows PowerShell:

```powershell
$env:DEEPSEEK_API_KEY="your_key_here"
```

------

## Usage

### Web Interface

To launch the interactive dashboard, navigate to the `src` directory and run the Flask application:

```bash
cd src
python3 frontend.py
```

Access the tool locally at: `http://127.0.0.1:7900`

For reviewer-facing web usage instructions, see the top-level `WEB_USAGE.md` in the artifact package.
