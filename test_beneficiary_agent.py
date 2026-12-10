"""Tests for beneficiary_agent.py with FAKE data (no OpenAI call, no real people).
Run: python test_beneficiary_agent.py"""
import os
import tempfile

import pandas as pd

import beneficiary_agent as b

base = ["Ali", "Karim", "Nadir", "۴۵", "1234567", "771234567", "Nangarhar", "Khogyani", "V1",
        "Nangarhar", "District 4", "V2", "Pakistan پاکستان", None, "21-11-2025", "Yes", "5",
        "1", "1", "0", "0", "2", "1", "0", "0"]
rows = [list(base) for _ in range(7)]
rows[1][4], rows[1][5] = "1234567", "0771234567"        # same ID, same phone (leading 0) as row 0
rows[2][3] = "۱۲"                                       # age 12
rows[3][5] = "7712"                                     # short phone
rows[4][16] = "9"                                       # size 9, groups sum to 5
rows[5][14] = "۰"                                       # returned from Pakistan, no date
rows[6][12], rows[6][13] = "Other نور", None            # Other without explanation
rows[6][4], rows[6][5] = "0", "781112223"               # ID missing (0), unique phone
for i in range(2, 6):                                   # give rows 2-5 unique ID and phone
    rows[i][4] = f"99{i}"
    rows[i][5] = rows[i][5] if i == 3 else f"70000000{i}"

path = os.path.join(tempfile.mkdtemp(), "fake.xlsx")
pd.DataFrame(rows, columns=[f"c{i}" for i in range(25)]).to_excel(path, index=False)

assert b.load_beneficiaries(path) == {"households": 7, "columns": 25}
res = b.validate_rows()
found = {(p["excel_row"], p["check"]) for p in b.state["problems"]}
expected = {(2, "duplicate national_id"), (3, "duplicate national_id"),
            (4, "age out of range (18-100)"),
            (5, "phone not 9 digits starting with 7"),
            (6, "household size != sum of age groups"),
            (7, "return date missing or invalid"),
            (8, "'Other' country without explanation"), (8, "missing national_id")}
assert expected <= found, expected - found
assert {(2, "duplicate phone"), (3, "duplicate phone")} <= found   # 771234567 = 0771234567
assert res["households"] == 7 and res["rows_with_problems"] == 7

loc = b.summarize_by_location()
assert loc["by_current_district"][0] == {"district": "District 4", "households": 7, "members": 39, "pwd": 0}

# privacy: nothing sent to OpenAI contains names, IDs or phones
sent = str(res) + str(loc)
for secret in ("Ali", "Karim", "1234567", "771234567"):
    assert secret not in sent, secret

assert "not allowed" in b.call_tool("delete_file", "{}")["error"]
assert "error" in b.call_tool("load_beneficiaries", '{"path": "missing.xlsx"}')   # bad file handled
print("All beneficiary tests passed")
