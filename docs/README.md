# Project documents

| File | What it is |
|---|---|
| `Project_Report.pdf` | Project document, APA 7th edition (student paper): problem statement, workflow with diagrams, tools, testing, how to run, individual contribution, references |
| `Presentation.pptx` | 3-minute class presentation (5 slides): 1 a one-minute elevator pitch (problem, the agent, the guarantee) · 2 how the agent decides (the loop and its 17 tools) · 3 demo of a problem case as a real trace (decision → tool call → tool result → approved, verified outcome) · 4 how success is checked · 5 what I learned. Speaker notes hold the script with timings |
| `assets/` | Figures (generated) and screenshots from live runs of the app |

The repository URL is set in `REPO` at the top of `build_report.py`.

## Rebuild

```bash
python3 -m venv docs/.venv
docs/.venv/bin/pip install reportlab matplotlib pymupdf
docs/.venv/bin/python docs/build_figures.py     # diagrams and chart -> docs/assets/
docs/.venv/bin/python docs/build_report.py      # -> docs/Project_Report.pdf
cd docs && npm install && node build_deck.js    # -> docs/Presentation.pptx
```

`docs/.venv/` and `docs/node_modules/` are not committed.
