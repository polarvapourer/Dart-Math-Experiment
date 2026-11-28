# DART Math Experiment

A small empirical comparison of **Strategy A (Independent Retries)** vs. **Strategy B (DART-Style Branching)** on multi-step maths problems using `qwen3.5:4b` served locally via Ollama.

Inspired by Aichberger et al. (2026), *Diverse Alternative Reasoning Traces for Hard Math Problems* (arXiv:2611.34928).

## Experiment Overview

- **Strategy A (Independent Retries):** Samples multiple full reasoning attempts independently from scratch for each problem.
- **Strategy B (DART-Style Branching):** Branches from partial reasoning prefixes to explore alternative continuation paths on hard multi-step problems.
- **Model & Runtime:** `qwen3.5:4b` via Ollama's local `/api/generate` endpoint (`http://localhost:11434/api/generate`) with `"think": False` and `"num_predict": 800`.

## Core Lessons

1. **Measure distinct problems recovered, not just total passing solutions.**
   Counting total passing traces can make a strategy look stronger simply by repeating easy wins on problems it already solves. Tracking the number of *distinct problems* solved at least once measures true coverage recovery on hard problems.

2. **Audit intermediate steps by hand and enforce strict final-answer extraction.**
   A correct final number does not guarantee valid reasoning—manual inspection of intermediate steps is essential to catch lucky guesses or flawed derivations. In addition, requiring a strict `FINAL ANSWER: <number>` regex prevents truncated responses (for example, outputs cut off at `num_predict: 800` whose intermediate numbers happen to match the target) from falsely counting as passes.

## Setup & Running

### Prerequisites

- Python 3.10+
- [Ollama](https://ollama.com/) installed and running locally

### 1. Create a virtual environment and install dependencies

**Windows (PowerShell):**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install requests
```

**macOS / Linux:**

```bash
python -m venv venv
source venv/bin/activate
pip install requests
```

### 2. Pull the model

```bash
ollama pull qwen3.5:4b
```

### 3. Run the experiment

```bash
python dart-math-experiment.py
```

### 4. Windows Standalone Executable (Releases)

You can download [dart-math-experiment.exe](https://github.com/polarvapourer/Dart-Math-Experiment/releases/download/v1.0.0/dart-math-experiment.exe) directly from the [Releases](../../releases) page instead of setting up Python.

1. Install [Ollama](https://ollama.com/) and pull the model:

   ```powershell
   ollama pull qwen3.5:4b
   ```

2. With Ollama running, run the executable from PowerShell or Command Prompt (so the summary stays visible when it finishes):

   ```powershell
   .\dart-math-experiment.exe
   ```

#### Build the `.exe` yourself

```powershell
pip install pyinstaller pillow
pyinstaller --onefile --icon="dart-math-experiment.ico" --name="dart-math-experiment" dart-math-experiment.py
```