# Practical Note: Building a Standard AI Agent with Python + OpenAI

**Example used throughout:** an agent that checks monthly indicator submissions, flags data problems, calculates achievement and drafts a summary for human approval.

**Files that come with this note**

| File | What it is |
|---|---|
| `openai_connect.py` | Standard connection to OpenAI. Reuse it in every project. |
| `standard_agent.py` | A working agent template that follows Steps 5–9. |
| `indicators.csv` | Sample data with deliberate errors for testing. |
| `test_agent.py` | Free tests that make no OpenAI calls (Step 10). |

---

## Which OpenAI tools to use

| Need | Use |
|---|---|
| API key, billing, usage limits | **platform.openai.com** → API keys, Billing, Limits. This is *not* the same as a ChatGPT subscription. |
| Calling the model from code | The **`openai` Python library** (`pip install openai`) with the **Responses API** (`client.responses.create`). |
| Model | **`gpt-4o-mini`**: cheap and fast, and it worked in our tests. Switch to a stronger model only if quality is poor. You change it in one line (`MODEL = ...`). |
| Trying prompts without code | **platform.openai.com → Playground** |
| Bigger agents later | The **OpenAI Agents SDK** (`pip install openai-agents`). Learn the plain version below first. |
| Where to write code | **VS Code** for real projects. **Google Colab** for experiments and teaching. |

---

## Standard Python connection (use this every time)

```python
import os
from openai import OpenAI

MODEL = "gpt-4o-mini"

def get_client() -> OpenAI:
    key = os.environ.get("OPENAI_API_KEY")          # Windows / VS Code (set with setx)
    if not key:
        try:                                         # Google Colab Secrets (key icon)
            from google.colab import userdata
            key = userdata.get("OPENAI_API_KEY")
        except Exception:
            pass
    if not key:
        raise RuntimeError("OPENAI_API_KEY not found.")
    return OpenAI(api_key=key, timeout=60, max_retries=3)

def ask(prompt, system="You are a helpful assistant.", model=MODEL) -> str:
    r = get_client().responses.create(model=model, instructions=system, input=prompt)
    return r.output_text

print(ask("Reply with exactly: CONNECTED"))
```

**What each part does**

- `os.environ.get(...)` reads the key you saved with `setx`. The key is never written in the code.
- `userdata.get(...)` does the same in Colab, from the Secrets panel. Turn on "Notebook access" for each notebook.
- `timeout` and `max_retries` stop a slow network from hanging the program, and retry short failures automatically.
- `ask()` is the simplest way to use the model: one question in, one text answer out.

In a new project, copy `openai_connect.py` into the folder and add `from openai_connect import ask`.

---

## The steps (three added steps are marked ➕)

### ➕ Step 0: Set up the environment
- Install the library: `pip install openai`.
- Save the key with `setx OPENAI_API_KEY "sk-..."` on Windows, or in Colab Secrets.
- Set a **monthly budget limit** at platform.openai.com → Limits.
- Run `python openai_connect.py`. It should print `CONNECTED`.

### Step 1: Choose one real problem
Pick a narrow, repeated task with a measurable benefit. Example: "Check indicator submissions every month. It takes 2 days by hand."

### Step 2: Define the goal and boundaries
Write three lists: **Success** (for example, every error found and a draft ready in 10 minutes), **Out of scope** (for example, no donor reporting), and **Never** (for example, never edit the source data, never send email).

### Step 3: Map the process
Write it as a chain: inputs → checks → calculations → decisions → outputs → human review. Each box usually becomes one tool in Step 6.

### Step 4: Define the data
For each source, record its fields, definitions, frequency, owner, sensitivity and quality rules. In code, the rules become checks, for example "target and actual must be numbers ≥ 0" and "one row per indicator per period".

### ➕ Step 4b: Check data protection
- Remove or mask names, phone numbers and beneficiary IDs **before** sending anything to the API.
- Confirm that your organisation allows the data to go to OpenAI.
- Send only the columns the agent needs.

### Step 5: Design the architecture
Code: the settings block at the top of `standard_agent.py`.

```python
DATA_FILE = "indicators.csv"   # trusted source, read-only
MAX_STEPS = 8                  # stops endless loops
logging.basicConfig(filename="agent_log.txt", ...)  # audit trail
state = {"rows": []}           # what the agent has loaded (its memory for this run)
```

| Part | In this template |
|---|---|
| Model | `gpt-4o-mini` |
| Tools | three Python functions |
| Context | the instructions and the tool results |
| State | `state` |
| Loop | `run_agent()` |
| Logging | `agent_log.txt` |
| Approval | `input("Approve?")` |

### Step 6: Build the tools first
Write each tool as a plain Python function that does one job:

```python
def read_tracker(period): ...        # loads the rows for one month
def validate_rows(): ...             # finds duplicates, missing values and negatives
def calculate_achievement(): ...     # actual / target × 100, and flags unusual values
```

**Why:** Python does the arithmetic and the checks reliably. The model only decides what to do and writes the summary. Never ask the model to calculate.

### Step 7: Write the agent instructions

```python
INSTRUCTIONS = """You are a MEAL data-quality assistant.
Task: check one month's indicator submissions and draft a short summary.
Always: 1) read_tracker, 2) validate_rows, 3) calculate_achievement, then write the summary.
Use ONLY numbers returned by the tools. Never invent or guess figures.
If data is missing or a tool fails, mark it 'NEEDS HUMAN REVIEW'.
Every value the tools flag as unusual must appear in the table and in the follow-up actions.
Output format: 'Data quality', 'Achievement' (table with an 'Unusual' column), 'Follow-up actions'."""
```

These instructions cover the role, the task, the trusted sources, the limits, the escalation and the ban on invented facts.

### Step 8: Let the model choose actions
- `TOOL_SCHEMAS` is the **menu** of approved actions. The model can only pick from it.
- `call_tool()` **checks every request**. An unknown tool is refused, and a crash in a tool is returned as an error message instead of stopping the program.
- `run_agent()` is the agent loop:

```python
for step in range(MAX_STEPS):
    response = client.responses.create(model=MODEL, instructions=INSTRUCTIONS,
                                       input=history, tools=TOOL_SCHEMAS)
    calls = [i for i in response.output if i.type == "function_call"]
    if not calls:                      # model finished: return its summary
        return response.output_text
    history += response.output         # remember what the model asked for
    for c in calls:                    # run each tool, send the result back
        result = call_tool(c.name, c.arguments)
        history.append({"type": "function_call_output", "call_id": c.call_id,
                        "output": json.dumps(result)})
```

Each pass is one cycle of think → act → observe → repeat. The loop ends when the model stops asking for tools.

### Step 9: Add guardrails

| Guardrail | Where it is in the code |
|---|---|
| Least privilege / read-only | The tools only *read* the CSV. No tool can write, delete or send. |
| Step limit | `MAX_STEPS = 8` |
| Timeout and retries | `OpenAI(timeout=60, max_retries=3)` |
| Approved actions only | the allow-list in `call_tool()` |
| Human approval | `input("Approve and save? (y/n)")` before anything is saved |
| Data masking | Step 4b: do it before the data reaches the tools |
| Spending limit | the budget limit on platform.openai.com |

### Step 10: Test normal and difficult cases
- Run `python test_agent.py`. It is free and makes no API calls.
- `indicators.csv` deliberately contains:
  - a duplicate
  - a missing value
  - a negative value
  - an unusual 342%
  - a row from the wrong month
- The tests also check that an unapproved tool is blocked, that bad input is handled, and that an empty period is handled.
- Add a test for every new problem you find.

### ➕ Step 10b: Keep a fixed evaluation set
Keep 10–20 real past months together with their **correct, human-checked results**. After every change to the instructions, model or code, re-run them and compare the agent's results. This is how you catch a change that makes the agent worse.

### Step 11: Pilot with human review
Run the agent alongside the manual process for 2–3 cycles. Record each correction in a simple sheet with these columns: date, what the agent said, what was correct, and the cause (data, instructions or tool). Change the instructions or tools based on the patterns you find.

### Step 12: Deploy and improve
Track these measures:
- **Accuracy:** taken from the correction sheet.
- **Cost:** platform.openai.com → Usage.
- **Failures and tool errors:** `agent_log.txt`.
- **Safety incidents** and user feedback.

Re-run the Step 10b evaluation set before each change.

### ➕ Step 13: Document and hand over
Put the code in a **private** GitHub repository, with a README covering purpose, setup, data owner and limits. Name an owner who maintains the agent, and record which model and instructions version is in use.

---

## How to run

**VS Code / PowerShell**
```powershell
pip install openai
python openai_connect.py
python test_agent.py
python standard_agent.py 2026-11
```

**Google Colab**
1. Upload the 4 files.
2. Add `OPENAI_API_KEY` in Secrets and turn on "Notebook access".
3. Run these in a cell:
```python
!pip install -q openai
!python test_agent.py
!python openai_connect.py
```
4. Then run the agent in a cell:
```python
import standard_agent as a
print(a.run_agent("Check the indicator submissions for 2026-11."))
```

## Test result (9 Dec 2026)
- `test_agent.py`: all tests passed.
- `openai_connect.py` returned `CONNECTED`.
- In the live agent run, the model called the three tools in order. It reported:
  - the duplicate (IND-02)
  - the missing value (IND-03)
  - the negative value (IND-05)
  - the unusual 342% (IND-04)

  It then asked for human approval before saving.
