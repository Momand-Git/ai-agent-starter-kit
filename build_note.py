"""Rebuild AI_Agent_Complete_Note.pdf from GitHub_Work_Log.md + AI_Agent_Practical_Note.md.
Run: python build_note.py   (needs: pip install markdown, and Google Chrome)"""
import pathlib
import re
import subprocess
from datetime import date

import markdown

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
here = pathlib.Path(__file__).parent
log = (here / "GitHub_Work_Log.md").read_text(encoding="utf-8")
note = (here / "AI_Agent_Practical_Note.md").read_text(encoding="utf-8")

md = (f"# AI Agent Starter Kit: Complete Note\n\nNazar Mohammad Momand · {date.today():%d %B %Y}\n\n"
      "**Part 1:** GitHub work log  \n**Part 2:** 12-step guide to building a standard AI agent\n\n"
      "<div class='pb'></div>\n\n# Part 1 · " + log.lstrip("# ") +
      "\n\n<div class='pb'></div>\n\n# Part 2 · " + note.lstrip("# "))
body = markdown.markdown(md, extensions=["tables", "fenced_code"])
# keep each section heading on the same page as the block under it
body = re.sub(r"(<h2>.*?</h2>\s*)(<(table|pre|p|ul|ol)\b.*?</\3>)",
              r"<div style='break-inside:avoid'>\1\2</div>", body, flags=re.S)
css = """@page{size:A4;margin:16mm 14mm}
body{font-family:'Segoe UI',Arial,sans-serif;font-size:10.5pt;line-height:1.45;color:#1a1a1a}
h1{font-size:19pt;color:#0b3d66;border-bottom:2px solid #0b3d66;padding-bottom:4px;margin-top:0}
h2{font-size:14pt;color:#0b3d66;margin-top:18px;break-after:avoid}
h3{font-size:12pt;color:#174f80;margin:14px 0 4px;break-after:avoid}
table{border-collapse:collapse;width:100%;margin:6px 0 10px;break-inside:avoid;font-size:9.5pt}
th,td{border:1px solid #b9c6d3;padding:4px 6px;vertical-align:top;text-align:left}
th{background:#e8eef5}
pre{background:#f4f6f8;border:1px solid #d5dde5;padding:7px 9px;font-size:8.8pt;white-space:pre-wrap;break-inside:avoid}
code{font-family:Consolas,monospace;font-size:9pt}
.pb{break-after:page}"""
html = here / "AI_Agent_Complete_Note.html"
html.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>AI Agent Starter Kit - Complete Note"
                f"</title><style>{css}</style></head><body>{body}</body></html>", encoding="utf-8")
pdf = here / "AI_Agent_Complete_Note.pdf"
subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                f"--print-to-pdf={pdf}", html.as_uri()], check=True, capture_output=True)
print("Saved", pdf)
