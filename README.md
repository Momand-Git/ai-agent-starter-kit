# AI Agent Starter Kit

A practical, tested starting point for building a **standard AI agent with Python and OpenAI**.
The example agent checks monthly indicator submissions: it flags data-quality problems, calculates achievement, drafts a summary and asks a human to approve it before saving.

## What's inside

| File | Purpose |
|---|---|
| [`AI_Agent_Practical_Note.md`](AI_Agent_Practical_Note.md) | Step-by-step guide (Steps 0–13), with code and a short explanation for each step |
| [`openai_connect.py`](openai_connect.py) | Standard OpenAI connection for Python, VS Code and Google Colab; reuse it in any project |
| [`standard_agent.py`](standard_agent.py) | Working agent template: tools, instructions, control loop, guardrails, logging, human approval |
| [`test_agent.py`](test_agent.py) | Offline tests that make no API calls and cost nothing |
| [`beneficiary_agent.py`](beneficiary_agent.py) | Second agent: data-quality checks for a beneficiary list in Excel (duplicates, missing IDs, phone format, household size, return dates). Names, IDs and phones never leave your PC. |
| [`test_beneficiary_agent.py`](test_beneficiary_agent.py) | Offline tests for the beneficiary agent, using made-up data |
| [`AI_Agent_Complete_Note.pdf`](AI_Agent_Complete_Note.pdf) | Printable note: GitHub work log plus the 12-step guide |
| [`run_agent_in_colab.ipynb`](run_agent_in_colab.ipynb) | Google Colab notebook: upload the files, run the tests and run the agent |
| [`indicators.csv`](indicators.csv) | Sample data with deliberate errors (duplicate, missing, negative, unusual and wrong-period values) |

## Quick start

**1. Install the OpenAI library and save your key once.** Get the key from [platform.openai.com](https://platform.openai.com/api-keys), and never put it in code.

```powershell
pip install openai
setx OPENAI_API_KEY "sk-..."
```

Restart VS Code or PowerShell after `setx`. In Google Colab, add `OPENAI_API_KEY` under **Secrets** (the key icon) and turn on notebook access.

**2. Check the connection and run the tests**

```powershell
python openai_connect.py
python test_agent.py
```

The first command should print `CONNECTED`. The second should print `All tests passed`.

**3. Run the agent**

```powershell
python standard_agent.py 2026-11
```

The agent reads `indicators.csv` and shows a draft summary. It saves `summary_2026-11.md` only if you approve it.

## Beneficiary data-quality agent

```powershell
pip install pandas openpyxl
python test_beneficiary_agent.py
python beneficiary_agent.py "C:\path\to\Beneficiary Data.xlsx"
```

The agent expects the 25-column beneficiary survey form (name … female PWDs). OpenAI only sees row numbers, problem types and counts. After you approve, it saves `beneficiary_report.md` and `beneficiary_problems.xlsx` on your PC. Excel files are blocked from GitHub by `.gitignore`.

## Run it in Google Colab

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Momand-Git/ai-agent-starter-kit/blob/main/run_agent_in_colab.ipynb)

Click the badge, or in Colab go to **File → Open notebook → GitHub** and choose this repository. Then follow the steps at the top of the notebook.

## Use the connection in your own code

```python
from openai_connect import ask
print(ask("Summarise the main risks in this report: ..."))
```

## How the agent works

```
task → model picks an approved tool → Python runs it → result goes back to model → … → draft summary → human approval
```

- **Tools do the facts.** Python handles reading, validating and calculating, so the numbers are never invented.
- **The model decides and writes.** It picks the next tool and drafts the summary.
- **Guardrails:**
  - read-only tools
  - an allow-list of tools
  - a limit of 8 steps
  - timeouts and retries
  - a log file (`agent_log.txt`)
  - human approval before saving

## Adapting it to your own task

1. Replace `indicators.csv` with your data. Remove or mask personal data first.
2. Edit the tools in `standard_agent.py` (`read_tracker`, `validate_rows`, `calculate_achievement`).
3. Update `TOOL_SCHEMAS` and `INSTRUCTIONS` to match.
4. Add a test to `test_agent.py` for each new rule, and run it.

The full method is in [AI_Agent_Practical_Note.md](AI_Agent_Practical_Note.md).

## Requirements

- Python 3.9+
- `openai` Python library
- An OpenAI API key with billing set up. Set a monthly budget limit at platform.openai.com → Limits.
- Default model: `gpt-4o-mini`. Change `MODEL` in `openai_connect.py` to switch.
