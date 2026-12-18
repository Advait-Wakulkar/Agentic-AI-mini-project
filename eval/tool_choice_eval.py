"""Tool-choice experiment (final project): does the agent pick the right FIRST tool, and what helps?

Motivation: in multi-agent systems with many similar tools, agents call the wrong tool,
or a near-duplicate that does almost the same thing. This project has three look-alike
slot tools (check_availability, list_openings, find_next_openings).

Four setups, same messages (eval/tool_choice_cases.py), same scheduling-agent prompt:

    model    the agent model's first proposal, no help
    rules    + the existing Python tool-choice checks (use_named_date): if a check
             rejects the call, the model sees the rejection and proposes again (as in the app)
    review   + a decision model (Jev Router) independently picks the tool for the message;
             if it disagrees, the model is told and may reconsider (as a 'tool_review' check)
    merged   the three slot tools are replaced by ONE find_openings(date?, time?) tool

Graded offline (no database needed): right tool AND right key arguments (the date the
patient named, the time they asked for). Also counted: decision-model catches (it
disagreed and the model was wrong) and false alarms (it disagreed and the model was right).

    python -m eval.tool_choice_eval                                  # app's agent model, 3 runs
    python -m eval.tool_choice_eval --provider ollama --model qwen3:1.7b
    python -m eval.tool_choice_eval --setups model,merged --repeats 1 --limit 10
"""

import argparse
import hashlib
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from statistics import mean
from types import SimpleNamespace

from backend import config
from backend.agent import _wrong_date_problem, named_dates
from backend.llm import LLMError, get_provider
from backend.prompts import _actions_block, build_system_prompt
from backend.validator import ACTIONS, AGENT_ACTIONS, parse_proposal
from eval.tool_choice_cases import CASES, NEW_PATIENT_CONTEXT, PATIENT, PATIENT_CONTEXT, SLOT_TOOLS, check_case

TODAY = date(2026, 11, 20)
SETUPS = ["model", "rules", "review", "merged"]
RESULTS_DIR = config.PROJECT_ROOT / "eval" / "results"

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

MERGED_SPEC = {
    "required": {},
    "optional": {"date": str, "time": str, "provider": str, "part_of_day": str},
    "description": "Find open 30-minute slots. Give date (YYYY-MM-DD) if the patient named a day; add time (HH:MM) "
                   "to check one exact time; leave date out for the earliest openings from tomorrow on. "
                   "part_of_day: morning | afternoon.",
}


def system_prompt(case: dict, merged: bool) -> str:
    ctx = NEW_PATIENT_CONTEXT if case["new_patient"] else PATIENT_CONTEXT
    p = build_system_prompt(TODAY, PATIENT, "baseline", agent="scheduling", patient_context=ctx)
    if not merged:
        return p
    old_block = _actions_block("scheduling")
    lines = old_block.split("\n")
    kept, i = [], 0
    while i < len(lines):   # each action is a "- name: ..." line followed by an "  argument: ..." line
        name = lines[i][2:].split(":", 1)[0]
        if name in SLOT_TOOLS:
            i += 2
            continue
        kept += lines[i:i + 2]
        i += 2
    args = {k: "text (optional)" for k in MERGED_SPEC["optional"]}
    merged_line = [f"- find_openings: {MERGED_SPEC['description']}\n  argument: {json.dumps(args)}"]
    new_block = "\n".join(merged_line + kept)
    assert old_block in p
    p = p.replace(old_block, new_block)
    old_rule = "If the patient gives no day, call find_next_openings (do not search day by day), then reply with 2-3 options."
    assert old_rule in p
    return p.replace(old_rule, "If the patient gives no day, call find_openings without a date (do not search day by day), "
                               "then reply with 2-3 options.")


# ---------------------------------------------------------------------------
# The decision model as a tool reviewer
# ---------------------------------------------------------------------------

REVIEW_PROMPT = """You check tool choices for a dental office's scheduling assistant. Read the patient's message and
pick the ONE tool the assistant should call FIRST. Decide from the meaning of the message.

Today is {today:%A} {today:%Y-%m-%d}. The patient {registered}.

Tools:
{tools}

Reply with ONLY this JSON object: {{"tool": "<tool name>", "confidence": "high" | "medium" | "low"}}"""


def review_tools_text(merged: bool) -> str:
    names = [a for a in AGENT_ACTIONS["scheduling"] if not (merged and a in SLOT_TOOLS)]
    out = [f"- find_openings: {MERGED_SPEC['description']}"] if merged else []
    out += [f"- {n}: {ACTIONS[n]['description']}" for n in names]
    return "\n".join(out)


class Reviewer:
    """Decision model asked a fixed-choice question: which tool first? Cached per message."""

    def __init__(self, llm, cache_path: Path):
        self.llm, self.cache_path = llm, cache_path
        self.cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
        self.lock = threading.Lock()
        self.name = getattr(llm, "name", "?")

    def pick(self, case: dict) -> dict:
        registered = "is NOT registered yet (new patient)" if case["new_patient"] else \
            "is registered and has one upcoming appointment (appointment_id 41)"
        prompt = REVIEW_PROMPT.format(today=TODAY, registered=registered, tools=review_tools_text(False))
        key = hashlib.sha256(f"{self.name}|{prompt}|{case['message']}".encode()).hexdigest()
        with self.lock:
            if key in self.cache:
                return self.cache[key]
        t0 = time.time()
        try:
            raw = self.llm.chat([{"role": "system", "content": prompt},
                                 {"role": "user", "content": f"Patient's message: {case['message']}"}])
            obj, err = parse_proposal(raw)
            tool = (obj or {}).get("tool") if not err else None
            conf = str((obj or {}).get("confidence", "")).lower() if not err else ""
        except LLMError as e:
            tool, conf, raw = None, "", f"error: {e}"
        res = {"tool": tool if tool in ACTIONS else None, "confidence": conf, "seconds": round(time.time() - t0, 2),
               "raw": raw[:300]}
        with self.lock:
            self.cache[key] = res
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_text(json.dumps(self.cache, indent=1))
        return res


# ---------------------------------------------------------------------------
# One case under one setup
# ---------------------------------------------------------------------------

def _propose(llm, messages: list[dict]) -> tuple[dict | None, str, float]:
    t0 = time.time()
    try:
        raw = llm.chat(messages)
    except LLMError as e:
        return None, f"LLM error: {e}", time.time() - t0
    proposal, err = parse_proposal(raw)
    return (proposal if not err else None), raw, time.time() - t0


def _rule_problem(case: dict, proposal: dict | None) -> str | None:
    """The app's Python tool-choice checks, applied to a first action (same functions as backend/agent.py)."""
    if not proposal:
        return None
    action, arg = proposal.get("action"), proposal.get("argument") or {}
    session, turn = SimpleNamespace(today=TODAY), SimpleNamespace(user_message=case["message"])
    if action == "find_next_openings":
        named = named_dates(case["message"], TODAY)
        if named:
            return (f"check 'use_named_date': the patient named {named[0].isoformat()} ({named[0]:%A}). "
                    "Use check_availability (if they gave a time) or list_openings for that date instead.")
    if action in ("list_openings", "check_availability") and arg.get("date"):
        return _wrong_date_problem(session, turn, arg["date"])
    return None


def run_case(case: dict, setup: str, llm, reviewer: Reviewer | None) -> dict:
    merged = setup == "merged"
    msgs = [{"role": "system", "content": system_prompt(case, merged)}, {"role": "user", "content": case["message"]}]
    proposal, raw, secs = _propose(llm, msgs)
    first = proposal
    calls, extra = 1, {}

    def retry(problem: str):
        nonlocal proposal, raw, secs, calls
        obs = {"ok": False, "rejected": True, "errors": [problem],
               "hint": "Fix the proposal and reply with one valid JSON action. The patient did not see your rejected output."}
        msgs2 = msgs + [{"role": "assistant", "content": raw}, {"role": "user", "content": "OBSERVATION: " + json.dumps(obs)}]
        p2, raw2, s2 = _propose(llm, msgs2)
        calls += 1
        secs += s2
        proposal, raw = p2, raw2

    if setup == "rules":
        problem = _rule_problem(case, proposal)
        extra["rule_fired"] = bool(problem)
        if problem:
            retry(problem)
    elif setup == "review":
        rv = reviewer.pick(case)
        extra["review"] = rv["tool"]
        extra["review_seconds"] = rv["seconds"]
        model_tool = (proposal or {}).get("action")
        disagree = rv["tool"] is not None and model_tool is not None and rv["tool"] != model_tool
        extra["review_disagreed"] = disagree
        extra["review_correct"] = rv["tool"] in case["expected"]
        if disagree:
            retry(f"check 'tool_review': an independent checker thinks {rv['tool']} fits this message better than "
                  f"{model_tool}. Reconsider. If {model_tool} really is right, propose it again.")
    grade_first = check_case(case, first, merged)
    grade = check_case(case, proposal, merged)
    return {"id": case["id"], "group": case["group"], "setup": setup, "ok": grade["ok"], "tool_ok": grade["tool_ok"],
            "args_ok": grade["args_ok"], "why": grade["why"], "first_ok": grade_first["ok"],
            "first_action": (first or {}).get("action"), "final_action": (proposal or {}).get("action"),
            "final_argument": (proposal or {}).get("argument"), "model_calls": calls, "seconds": round(secs, 2), **extra}


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def pct(xs):
    return f"{100 * mean(xs):.0f}%" if xs else "-"


def summarize(rows: list[dict], setups: list[str], model_name: str, reviewer_name: str, repeats: int) -> str:
    groups = list(dict.fromkeys(c["group"] for c in CASES))
    out = [f"# Tool-choice experiment {datetime.now():%Y-%m-%d %H:%M}", "",
           f"- agent model: `{model_name}`  reviewer (decision model): `{reviewer_name}`  runs per case: {repeats}  "
           f"cases: {len(CASES)}  clinic today: {TODAY}",
           "- correct = right first tool AND right key arguments (named date, requested time); graded offline", "",
           "| Setup | Correct | Right tool | Changed by check | Avg model calls | Avg seconds |", "|---|---|---|---|---|---|"]
    for s in setups:
        r = [x for x in rows if x["setup"] == s]
        changed = [x["first_action"] != x["final_action"] or x["first_ok"] != x["ok"] for x in r]
        out.append(f"| {s} | {pct([x['ok'] for x in r])} | {pct([x['tool_ok'] for x in r])} | "
                   f"{pct(changed) if s in ('rules', 'review') else '-'} | {mean(x['model_calls'] for x in r):.2f} | "
                   f"{mean(x['seconds'] + x.get('review_seconds', 0) for x in r):.1f} |")
    out += ["", "### Correct by group", "", "| Group | n | " + " | ".join(setups) + " |",
            "|---|---|" + "---|" * len(setups)]
    for g in groups:
        n = sum(1 for c in CASES if c["group"] == g)
        out.append(f"| {g} | {n} | " + " | ".join(pct([x["ok"] for x in rows if x["setup"] == s and x["group"] == g])
                                                 for s in setups) + " |")
    if "review" in setups:
        r = [x for x in rows if x["setup"] == "review"]
        dis = [x for x in r if x["review_disagreed"]]
        catches = [x for x in dis if not x["first_ok"]]
        false_alarms = [x for x in dis if x["first_ok"]]
        fixed = [x for x in catches if x["ok"]]
        broken = [x for x in false_alarms if not x["ok"]]
        out += ["", "### Decision-model review", "",
                f"- reviewer picked an acceptable tool on its own: {pct([x['review_correct'] for x in r])}",
                f"- disagreed with the agent: {len(dis)}/{len(r)}",
                f"- catches (agent was wrong): {len(catches)}, of which fixed after reconsidering: {len(fixed)}",
                f"- false alarms (agent was right): {len(false_alarms)}, of which the agent then switched to a wrong tool: {len(broken)}"]
    if "rules" in setups:
        r = [x for x in rows if x["setup"] == "rules"]
        fired = [x for x in r if x["rule_fired"]]
        out += ["", "### Python rule check", "",
                f"- rule fired: {len(fired)}/{len(r)}; fixed after retry: {sum(1 for x in fired if x['ok'] and not x['first_ok'])}; "
                f"fired on a correct call: {sum(1 for x in fired if x['first_ok'])}"]
    out += ["", "### Misses (final action)", ""]
    for s in setups:
        miss = [x for x in rows if x["setup"] == s and not x["ok"]]
        out.append(f"#### {s} ({len(miss)})")
        seen = {}
        for x in miss:
            seen.setdefault((x["id"], x["why"]), 0)
            seen[(x["id"], x["why"])] += 1
        for (cid, why), k in sorted(seen.items()):
            msg = next(c["message"] for c in CASES if c["id"] == cid)
            out.append(f"- [{cid}] \"{msg}\": {why} (x{k})")
        out.append("")
    out += ["## Limitations", "",
            "- First action only, one agent (scheduling); the router and the later steps of a turn are not exercised.",
            "- Labels were written by the author; some messages allow more than one sensible first action, and those list all of them.",
            f"- {repeats} run(s) per case; small differences between setups are within run-to-run noise."]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--provider", default=None)
    ap.add_argument("--model", default=None)
    ap.add_argument("--reviewer-provider", default=config.DECIDER_PROVIDER or "openrouter")
    ap.add_argument("--reviewer-model", default=config.DECIDER_MODEL or "typesafe/jev-router")
    ap.add_argument("--setups", default=",".join(SETUPS))
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--limit", type=int, default=0, help="only the first N cases (smoke test)")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()

    setups = [s.strip() for s in a.setups.split(",") if s.strip()]
    bad = [s for s in setups if s not in SETUPS]
    if bad:
        raise SystemExit(f"unknown setup(s) {bad}; choose from {SETUPS}")
    cases = CASES[:a.limit] if a.limit else CASES
    model_name = get_provider(a.provider, a.model).name
    reviewer = None
    reviewer_name = "-"
    if "review" in setups:
        rllm = get_provider(a.reviewer_provider, a.reviewer_model)
        reviewer = Reviewer(rllm, config.PROJECT_ROOT / "data" / "tool_review_cache.json")
        reviewer_name = reviewer.name

    local = threading.local()

    def llm():
        if not hasattr(local, "llm"):
            local.llm = get_provider(a.provider, a.model)
        return local.llm

    jobs = [(c, s, r) for r in range(a.repeats) for s in setups for c in cases]
    if reviewer:   # ask the reviewer once per message up front (cached), so runs don't race on it
        with ThreadPoolExecutor(a.workers) as ex:
            list(ex.map(reviewer.pick, cases))
    print(f"{len(jobs)} runs: {len(cases)} cases x {len(setups)} setups x {a.repeats} repeats, agent {model_name}")
    rows, done, t0 = [], 0, time.time()
    lock = threading.Lock()

    def work(job):
        nonlocal done
        c, s, r = job
        row = run_case(c, s, llm(), reviewer) | {"run": r}
        with lock:
            rows.append(row)
            done += 1
            if done % 25 == 0 or done == len(jobs):
                print(f"  {done}/{len(jobs)}  ({time.time() - t0:.0f}s)")
        return row

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(work, jobs))

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = RESULTS_DIR / f"toolchoice_{stamp}_{model_name.replace(':', '_').replace('/', '_')}"
    out.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda x: (x["setup"], x["id"], x["run"]))
    (out / "results.json").write_text(json.dumps(rows, indent=1))
    report = summarize(rows, setups, model_name, reviewer_name, a.repeats)
    (out / "results.md").write_text(report)
    print(report)
    print(f"saved to {out}")


if __name__ == "__main__":
    main()
