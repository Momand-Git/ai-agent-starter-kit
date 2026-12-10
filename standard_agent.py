"""Standard AI agent template: monthly indicator-check agent (Steps 5-9 of the note).

Run:  python standard_agent.py 2026-11
Needs: openai_connect.py and indicators.csv in the same folder.
"""
import csv
import json
import logging
import sys

from openai_connect import MODEL, get_client

# ---- Step 5: architecture settings -------------------------------------------
DATA_FILE = "indicators.csv"   # trusted source (read-only)
MAX_STEPS = 8                  # Step 9: step limit, stops endless loops
logging.basicConfig(filename="agent_log.txt", level=logging.INFO,
                    format="%(asctime)s %(message)s")   # Step 12: audit trail

state = {"rows": []}           # what the agent has loaded so far


# ---- Step 6: tools (plain, small, testable functions) ------------------------
def read_tracker(period: str) -> dict:
    """Load rows for one reporting period, e.g. '2026-11'."""
    with open(DATA_FILE, newline="", encoding="utf-8") as f:
        state["rows"] = [r for r in csv.DictReader(f) if r["period"] == period]
    return {"period": period, "rows_found": len(state["rows"])}


def validate_rows() -> dict:
    """Find duplicates, missing values, negatives and wrong periods."""
    problems, seen = [], set()
    for r in state["rows"]:
        key = (r["indicator_id"], r["period"])
        if key in seen:
            problems.append(f"{r['indicator_id']}: duplicate row")
        seen.add(key)
        for field in ("target", "actual"):
            try:
                if float(r[field]) < 0:
                    problems.append(f"{r['indicator_id']}: {field} is negative")
            except (TypeError, ValueError):
                problems.append(f"{r['indicator_id']}: {field} missing or not a number")
    return {"problems": problems}


def calculate_achievement() -> dict:
    """Achievement % = actual / target x 100, flags unusual values (>150% or negative)."""
    results = []
    for r in state["rows"]:
        try:
            target, actual = float(r["target"]), float(r["actual"])
        except (TypeError, ValueError):
            continue  # already reported by validate_rows
        pct = round(actual / target * 100, 1) if target else None
        results.append({"indicator": r["indicator_id"], "name": r["name"],
                        "achievement_pct": pct, "unusual": pct is not None and (pct > 150 or pct < 0)})
    return {"results": results}


TOOLS = {"read_tracker": read_tracker, "validate_rows": validate_rows,
         "calculate_achievement": calculate_achievement}

# The menu the model may choose from (Step 8)
TOOL_SCHEMAS = [
    {"type": "function", "name": "read_tracker",
     "description": "Load indicator rows for one reporting period.",
     "parameters": {"type": "object",
                    "properties": {"period": {"type": "string", "description": "YYYY-MM"}},
                    "required": ["period"], "additionalProperties": False}},
    {"type": "function", "name": "validate_rows",
     "description": "Check loaded rows for data-quality problems.",
     "parameters": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"type": "function", "name": "calculate_achievement",
     "description": "Calculate achievement % for loaded rows.",
     "parameters": {"type": "object", "properties": {}, "additionalProperties": False}},
]

# ---- Step 7: instructions ----------------------------------------------------
INSTRUCTIONS = """You are a MEAL data-quality assistant.
Task: check one month's indicator submissions and draft a short summary.
Always: 1) read_tracker, 2) validate_rows, 3) calculate_achievement, then write the summary.
Use ONLY numbers returned by the tools. Never invent or guess figures.
If data is missing or a tool fails, say so clearly and mark it 'NEEDS HUMAN REVIEW'.
Every value the tools flag as unusual must appear in the table and in the follow-up actions.
Output format: 'Data quality' (bullet list), 'Achievement' (table with an 'Unusual' column),
'Follow-up actions' (bullets)."""


# ---- Step 8 + 9: controlled tool call ----------------------------------------
def call_tool(name: str, arguments: str) -> dict:
    if name not in TOOLS:                      # only approved actions
        return {"error": f"tool '{name}' is not allowed"}
    try:
        args = json.loads(arguments or "{}")
        return TOOLS[name](**args)
    except Exception as e:                     # a tool failure must not crash the agent
        return {"error": f"{type(e).__name__}: {e}"}


# ---- Control loop: think -> act -> observe -> repeat -------------------------
def run_agent(task: str) -> str:
    client = get_client()
    history = [{"role": "user", "content": task}]
    for step in range(1, MAX_STEPS + 1):
        response = client.responses.create(model=MODEL, instructions=INSTRUCTIONS,
                                           input=history, tools=TOOL_SCHEMAS)
        calls = [item for item in response.output if item.type == "function_call"]
        if not calls:                          # no more tools needed: final answer
            return response.output_text
        history += response.output
        for c in calls:
            result = call_tool(c.name, c.arguments)
            logging.info("step %s | %s(%s) -> %s", step, c.name, c.arguments, str(result)[:300])
            history.append({"type": "function_call_output", "call_id": c.call_id,
                            "output": json.dumps(result)})
    return "STOPPED: step limit reached - NEEDS HUMAN REVIEW."


if __name__ == "__main__":
    period = sys.argv[1] if len(sys.argv) > 1 else "2026-11"
    draft = run_agent(f"Check the indicator submissions for {period}.")
    print(draft)
    # Step 9/11: human approval before anything is saved or shared
    # strip("﻿"): PowerShell pipes can put an invisible BOM before the answer
    if input("\nApprove and save this summary? (y/n): ").strip("﻿ \t").lower() == "y":
        with open(f"summary_{period}.md", "w", encoding="utf-8") as f:
            f.write(draft)
        print(f"Saved summary_{period}.md")
    else:
        print("Not saved. Correct the data or instructions and run again.")
