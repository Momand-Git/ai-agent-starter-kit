"""Step 10: test the tools without calling OpenAI (free).  Run: python test_agent.py"""
import standard_agent as a

a.read_tracker("2026-11")
assert len(a.state["rows"]) == 6, "wrong period rows were loaded"

problems = " | ".join(a.validate_rows()["problems"])
assert "IND-02: duplicate row" in problems
assert "IND-03: actual missing" in problems
assert "IND-05: actual is negative" in problems

results = {r["indicator"]: r for r in a.calculate_achievement()["results"]}
assert results["IND-01"]["achievement_pct"] == 92.0
assert results["IND-04"]["unusual"] is True          # 342% - unusual value
assert results["IND-05"]["unusual"] is True          # negative value
assert "IND-03" not in results                      # missing value skipped

assert "not allowed" in a.call_tool("delete_file", "{}")["error"]   # unapproved tool blocked
assert "error" in a.call_tool("read_tracker", "not json")            # bad input handled

a.read_tracker("1999-01")
assert a.state["rows"] == []                          # empty period handled

print("All tests passed")
