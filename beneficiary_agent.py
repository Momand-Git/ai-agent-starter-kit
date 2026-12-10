"""Beneficiary data-quality agent (built from the starter-kit template).

Checks a beneficiary list (Excel) for missing, duplicate, wrong and inconsistent values,
drafts a summary, and - after your approval - saves a problems sheet for the field team.

Privacy: names, father names, national IDs and phone numbers stay on your PC.
OpenAI only sees row numbers, problem types and counts.

Run:  python beneficiary_agent.py "C:\\path\\to\\Beneficiary Data.xlsx"
"""
import json
import logging
import sys
from datetime import date, datetime

import pandas as pd  # pip install pandas openpyxl

from openai_connect import MODEL, get_client

MAX_STEPS = 8
logging.basicConfig(filename="agent_log.txt", level=logging.INFO, format="%(asctime)s %(message)s")

# Short English names for the 25 columns, in file order (male groups first, then female)
COLUMNS = ["name", "father_name", "grandfather_name", "age", "national_id", "phone",
           "origin_province", "origin_district", "origin_village",
           "current_province", "current_district", "current_village",
           "returned_from", "other_specify", "return_date", "has_migration_doc", "hh_size",
           "m_children", "m_youth", "m_elders", "m_pwd", "f_children", "f_youth", "f_elders", "f_pwd"]
PERSONAL = ["name", "father_name", "grandfather_name", "national_id", "phone"]
GROUPS = ["m_children", "m_youth", "m_elders", "f_children", "f_youth", "f_elders"]
REQUIRED = ["name", "age", "national_id", "phone", "current_district", "hh_size"]
PLACEHOLDERS = {"", "0", ".", "-", "nan"}

state = {"df": None, "problems": []}


# ---- helpers -----------------------------------------------------------------
DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def clean(v) -> str:
    """Text with Persian/Arabic digits turned into 0-9 and spaces trimmed."""
    return "" if pd.isna(v) else str(v).translate(DIGITS).strip()


def to_int(v):
    s = clean(v)
    return int(float(s)) if s.replace(".", "", 1).isdigit() else None


def parse_date(v):
    s = clean(v).replace("/", "-")
    for fmt in ("%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


# ---- tools -------------------------------------------------------------------
def load_beneficiaries(path: str) -> dict:
    df = pd.read_excel(path, dtype=str)
    if df.shape[1] != len(COLUMNS):
        return {"error": f"expected {len(COLUMNS)} columns, found {df.shape[1]}"}
    df.columns = COLUMNS
    df = df.dropna(how="all")
    df.index = df.index + 2                     # index = Excel row number (row 1 is the header)
    state["df"], state["problems"] = df, []
    return {"households": len(df), "columns": len(COLUMNS)}


def add(row, check, detail=""):
    state["problems"].append({"excel_row": int(row), "check": check, "detail": detail})


def validate_rows() -> dict:
    df = state["df"]
    if df is None:
        return {"error": "load_beneficiaries first"}
    state["problems"] = []
    today = date.today()

    for col in ("national_id", "phone"):        # duplicates, ignoring empty/0
        vals = df[col].map(clean).str.lstrip("0")      # 0771... and 771... are the same phone
        dup = vals[~vals.isin(PLACEHOLDERS) & vals.duplicated(keep=False)]
        for row in dup.index:
            add(row, f"duplicate {col}")

    for row, r in df.iterrows():
        for col in REQUIRED:
            v = clean(r[col])
            if v in ("", ".", "-", "nan") or (col == "national_id" and v == "0"):
                add(row, f"missing {col}")
        age = to_int(r["age"])
        if age is not None and not 18 <= age <= 100:
            add(row, "age out of range (18-100)", str(age))
        phone = clean(r["phone"]).lstrip("0")
        if phone not in PLACEHOLDERS and not (len(phone) == 9 and phone.startswith("7")):
            add(row, "phone not 9 digits starting with 7", f"{len(phone)} digits")
        size, parts = to_int(r["hh_size"]), [to_int(r[c]) for c in GROUPS]
        if size is not None and None not in parts and size != sum(parts):
            add(row, "household size != sum of age groups", f"{size} vs {sum(parts)}")
        pwd = (to_int(r["m_pwd"]) or 0) + (to_int(r["f_pwd"]) or 0)
        if size is not None and pwd > size:
            add(row, "more PWDs than household members", f"{pwd} > {size}")
        returned = clean(r["returned_from"]).lower()
        if returned.startswith(("pakistan", "iran")):
            d = parse_date(r["return_date"])
            if d is None:
                add(row, "return date missing or invalid", clean(r["return_date"])[:12])
            elif d > today:
                add(row, "return date in the future", d.isoformat())
        if returned.startswith("other") and clean(r["other_specify"]) in PLACEHOLDERS:
            add(row, "'Other' country without explanation")

    counts = pd.Series([p["check"] for p in state["problems"]]).value_counts().to_dict()
    rows = sorted({p["excel_row"] for p in state["problems"]})
    return {"households": len(df), "rows_with_problems": len(rows),
            "problem_counts": counts, "example_rows": {k: [p["excel_row"] for p in state["problems"]
                                                         if p["check"] == k][:5] for k in counts}}


def summarize_by_location() -> dict:
    df = state["df"]
    if df is None:
        return {"error": "load_beneficiaries first"}
    t = df.assign(members=df["hh_size"].map(to_int),
                  pwd=df["m_pwd"].map(to_int).fillna(0) + df["f_pwd"].map(to_int).fillna(0),
                  district=df["current_district"].map(clean))
    by = t.groupby("district").agg(households=("members", "size"), members=("members", "sum"),
                                   pwd=("pwd", "sum")).sort_values("households", ascending=False)
    return {"by_current_district": by.astype(int).reset_index().to_dict("records"),
            "returned_from": df["returned_from"].map(clean).value_counts().to_dict()}


TOOLS = {"load_beneficiaries": load_beneficiaries, "validate_rows": validate_rows,
         "summarize_by_location": summarize_by_location}
NO_ARGS = {"type": "object", "properties": {}, "additionalProperties": False}
TOOL_SCHEMAS = [
    {"type": "function", "name": "load_beneficiaries", "description": "Load the beneficiary Excel file.",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                    "required": ["path"], "additionalProperties": False}},
    {"type": "function", "name": "validate_rows",
     "description": "Run all data-quality checks; returns counts and example Excel row numbers.",
     "parameters": NO_ARGS},
    {"type": "function", "name": "summarize_by_location",
     "description": "Households, members and PWDs per current district.", "parameters": NO_ARGS},
]

INSTRUCTIONS = """You are a MEAL data-quality assistant for a humanitarian beneficiary list.
Steps: 1) load_beneficiaries with the given path, 2) validate_rows, 3) summarize_by_location, then write the report.
Use ONLY numbers returned by the tools. Never invent figures. You never see names, IDs or phones; do not ask for them.
Report format:
'Overview' (households, rows with problems, % clean),
'Problems found' (table: check | count | example Excel rows), most frequent first,
'By district' (table of the top 10 current districts),
'Recommended fixes' (short, practical actions for the field team, most important first).
End with 'NEEDS HUMAN REVIEW' if any problem was found."""


def call_tool(name: str, arguments: str) -> dict:
    if name not in TOOLS:
        return {"error": f"tool '{name}' is not allowed"}
    try:
        return TOOLS[name](**json.loads(arguments or "{}"))
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def run_agent(path: str) -> str:
    client = get_client()
    history = [{"role": "user", "content": f"Check the beneficiary list at: {path}"}]
    for step in range(1, MAX_STEPS + 1):
        response = client.responses.create(model=MODEL, instructions=INSTRUCTIONS,
                                           input=history, tools=TOOL_SCHEMAS)
        calls = [i for i in response.output if i.type == "function_call"]
        if not calls:
            return response.output_text
        history += response.output
        for c in calls:
            result = call_tool(c.name, c.arguments)
            logging.info("step %s | %s -> %s", step, c.name, str(result)[:300])
            history.append({"type": "function_call_output", "call_id": c.call_id,
                            "output": json.dumps(result, ensure_ascii=False, default=int)})
    return "STOPPED: step limit reached - NEEDS HUMAN REVIEW."


def save_problem_sheet(out: str = "beneficiary_problems.xlsx") -> str:
    """Full rows (with names) for the field team - stays on this PC."""
    p = pd.DataFrame(state["problems"])
    detail = state["df"].loc[p["excel_row"]].reset_index(drop=True)
    pd.concat([p, detail], axis=1).to_excel(out, index=False)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit('Usage: python beneficiary_agent.py "path\\to\\beneficiaries.xlsx"')
    report = run_agent(sys.argv[1])
    print(report)
    # strip("﻿"): PowerShell pipes can put an invisible BOM before the answer
    if input("\nApprove and save the report + problem sheet? (y/n): ").strip("﻿ \t").lower() == "y":
        with open("beneficiary_report.md", "w", encoding="utf-8") as f:
            f.write(report)
        if state["problems"]:
            print("Saved beneficiary_report.md and", save_problem_sheet())
    else:
        print("Not saved.")
