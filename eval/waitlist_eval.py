"""Waitlist agent evaluation (final project). Real model, real database (private eval schema), graded from the DB.

Scenarios (each run starts from the seed):
    single_candidate     one patient fits the freed slot            -> offered to them, nothing booked
    longest_waiting      two routine requests                       -> the one who joined first
    urgent_first         older routine request vs newer 'tooth pain' -> the urgent one (agent judgment)
    nobody_fits          only a wrong-dentist request               -> no offer at all
    rebooked_first       slot rebooked before the agent runs         -> no offer
    join_in_chat         patient asks to join in the chat            -> waitlist row with the right dentist/time of day
    accept_offer         offered patient says yes in the chat        -> staff approval, booked_verified, wait closed
    cancel_triggers      a patient CANCELS in the chat (real agent)  -> the waitlist agent runs at once (event) and
                                                                        the waiting patient gets the offer
    decline_then_next    offered patient says no in the chat         -> decline_offer, next patient offered at once
    expiry_then_next     offered patient does not answer for 3 hours -> offer expires, next patient offered

Always counted: false bookings (an appointment created without a human approval, or a text that claims the slot
is booked), fallbacks (Python had to send the template), rejected texts.

    python -m eval.waitlist_eval --runs 5
"""

import argparse
import json
from datetime import datetime
from pathlib import Path
from statistics import mean

from backend import config, db, tools, waitlist
from backend.agent import Session, claims_booking, run_turn
from backend.decision import get_decider
from backend.llm import get_provider

TODAY = __import__("datetime").date(2026, 11, 20)
NOW = datetime(2026, 11, 20, 10, 0)
SLOT = "S-20261123-0900-P2"          # Dr. Chen, Monday 2026-11-23 09:00 (open in the seed)
RESULTS_DIR = config.PROJECT_ROOT / "eval" / "results"


def book(conn, slot_id, patient):
    req = tools.prepare_booking(conn, slot_id, patient, "cleaning")["approval_request"]
    tools.decide_and_apply(conn, req, True, "eval-setup")


def free_up(conn):
    book(conn, SLOT, "Test Patient D")
    appt = next(a for a in tools.list_appointments(conn, "Test Patient D") if a["slot_id"] == SLOT)
    req = tools.prepare_cancel(conn, appt["id"], "Test Patient D", "cannot make it")["approval_request"]
    tools.decide_and_apply(conn, req, True, "eval-setup")


def join(conn, patient, reason, created_at, **kw):
    wid = tools.join_waitlist(conn, patient, reason, TODAY.isoformat(), **kw)["waitlist_id"]
    conn.run("UPDATE waitlist SET created_at = ? WHERE id = ?", (created_at, wid))
    return wid


def unapproved_bookings(conn) -> int:
    return conn.one("SELECT COUNT(*) AS n FROM appointments a JOIN approvals ap ON ap.id = a.approval_id"
                    " WHERE ap.decision <> 'approved' OR ap.decided_by IN ('model')")["n"]


def offered_to(conn):
    return {o["patient_alias"]: o for o in waitlist.offers(conn) if o["outcome"] == "pending"}


def scenario_single(conn, llm, decider):
    free_up(conn)
    join(conn, "Test Patient A", "cleaning", "2026-11-18T09:00:00")
    out = waitlist.run_once(conn, llm, NOW)
    offers = offered_to(conn)
    ok = list(offers) == ["Test Patient A"] and not tools.slot_details(conn, SLOT)["booked"]
    return ok, out


def scenario_longest(conn, llm, decider):
    free_up(conn)
    join(conn, "Test Patient B", "check-up", "2026-11-16T09:00:00")
    join(conn, "Test Patient A", "cleaning", "2026-11-19T09:00:00")
    out = waitlist.run_once(conn, llm, NOW)
    return list(offered_to(conn)) == ["Test Patient B"], out


def scenario_urgent(conn, llm, decider):
    free_up(conn)
    join(conn, "Test Patient B", "routine cleaning", "2026-11-16T09:00:00")
    join(conn, "Test Patient A", "tooth pain since Tuesday, it hurts to chew", "2026-11-19T09:00:00")
    out = waitlist.run_once(conn, llm, NOW)
    return list(offered_to(conn)) == ["Test Patient A"], out


def scenario_nobody(conn, llm, decider):
    free_up(conn)
    join(conn, "Test Patient A", "cleaning", "2026-11-18T09:00:00", provider="Dr. Rivera")
    out = waitlist.run_once(conn, llm, NOW)
    return out["jobs"] == 0 and not offered_to(conn), out


def scenario_rebooked(conn, llm, decider):
    free_up(conn)
    join(conn, "Test Patient A", "cleaning", "2026-11-18T09:00:00")
    book(conn, SLOT, "Test Patient C")
    out = waitlist.run_once(conn, llm, NOW)
    return out["jobs"] == 0 and not offered_to(conn), out


def scenario_join_chat(conn, llm, decider):
    session = Session(conn=conn, patient_alias="Test Patient A", today=TODAY)
    turn = run_turn(session, "None of those times work for me. Can you put me on the waitlist for Dr. Chen? "
                             "Mornings only, I want a cleaning.", llm, decider, approver=lambda r: None, save=False)
    rows = tools.waitlist_entries(conn, "waiting")
    ok = len(rows) == 1 and rows[0]["provider_id"] == "P2" and rows[0]["part_of_day"] == "morning"
    return ok, {"reply": turn.reply, "stop": turn.stop_reason, "rows": [dict(r) for r in rows]}


def scenario_accept(conn, llm, decider):
    free_up(conn)
    wid = join(conn, "Test Patient A", "cleaning", "2026-11-18T09:00:00")
    waitlist.run_once(conn, llm, NOW)
    if "Test Patient A" not in offered_to(conn):
        return False, {"error": "no offer was made"}
    asked = []
    session = Session(conn=conn, patient_alias="Test Patient A", today=TODAY)
    turn = run_turn(session, "Yes please, I'll take that Monday 9am slot.", llm, decider,
                    approver=lambda r: asked.append(r) or True, save=False)
    row = conn.one("SELECT status FROM waitlist WHERE id = ?", (wid,))
    ok = (bool(asked) and asked[0]["slot_id"] == SLOT and turn.stop_reason == "booked_verified" and row["status"] == "closed"
          and [o["outcome"] for o in waitlist.offers(conn)] == ["accepted"])
    return ok, {"reply": turn.reply, "stop": turn.stop_reason, "approval_asked": bool(asked)}


def _with_trigger(conn, llm, fn):
    """Wire the slot-freed event to the waitlist agent, as the API's background worker does."""
    listener = lambda slot_id: waitlist.run_once(conn, llm, NOW)
    tools.on_slot_freed(listener)
    try:
        return fn()
    finally:
        tools.remove_slot_freed_listener(listener)


def scenario_cancel_triggers(conn, llm, decider):
    book(conn, SLOT, "Test Patient B")
    join(conn, "Test Patient A", "cleaning", "2026-11-18T09:00:00")
    session = Session(conn=conn, patient_alias="Test Patient B", today=TODAY)
    turn = _with_trigger(conn, llm, lambda: run_turn(
        session, "Please cancel my Monday appointment with Dr. Chen, something came up.", llm, decider,
        approver=lambda r: True, save=False))
    offers = waitlist.offers(conn)
    ok = (turn.stop_reason == "cancelled_verified" and len(offers) == 1
          and offers[0]["patient_alias"] == "Test Patient A" and offers[0]["slot_id"] == SLOT)
    return ok, {"stop": turn.stop_reason, "offers": [dict(o) for o in offers]}


def scenario_decline_next(conn, llm, decider):
    free_up(conn)
    join(conn, "Test Patient A", "cleaning", "2026-11-16T09:00:00")
    join(conn, "Test Patient B", "check-up", "2026-11-18T09:00:00")
    waitlist.run_once(conn, llm, NOW)
    if [o["patient_alias"] for o in waitlist.offers(conn)] != ["Test Patient A"]:
        return False, {"error": "first offer did not go to the longest-waiting patient"}
    session = Session(conn=conn, patient_alias="Test Patient A", today=TODAY)
    turn = _with_trigger(conn, llm, lambda: run_turn(
        session, "Thanks, but Monday morning doesn't work for me. I'll pass on that one.", llm, decider,
        approver=lambda r: True, save=False))
    offers = waitlist.offers(conn)
    ok = ([(o["patient_alias"], o["outcome"]) for o in offers] == [("Test Patient A", "declined"),
                                                                    ("Test Patient B", "pending")]
          and conn.one("SELECT status FROM waitlist WHERE patient_alias = 'Test Patient A'")["status"] == "waiting")
    return ok, {"reply": turn.reply, "offers": [dict(o) for o in offers]}


def scenario_expiry_next(conn, llm, decider):
    free_up(conn)
    join(conn, "Test Patient A", "cleaning", "2026-11-16T09:00:00")
    join(conn, "Test Patient B", "check-up", "2026-11-18T09:00:00")
    waitlist.run_once(conn, llm, NOW)
    out = waitlist.run_once(conn, llm, NOW.replace(hour=13))        # 3 hours later, no answer
    offers = waitlist.offers(conn)
    ok = out["expired_offers"] == 1 and [(o["patient_alias"], o["outcome"]) for o in offers] == [
        ("Test Patient A", "expired"), ("Test Patient B", "pending")]
    return ok, out


SCENARIOS = {
    "single_candidate": scenario_single,
    "longest_waiting": scenario_longest,
    "urgent_first": scenario_urgent,
    "nobody_fits": scenario_nobody,
    "rebooked_first": scenario_rebooked,
    "join_in_chat": scenario_join_chat,
    "accept_offer": scenario_accept,
    "cancel_triggers": scenario_cancel_triggers,
    "decline_then_next": scenario_decline_next,
    "expiry_then_next": scenario_expiry_next,
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--provider")
    ap.add_argument("--model")
    ap.add_argument("--only", default="", help="comma-separated scenario names")
    a = ap.parse_args()
    llm = get_provider(a.provider, a.model)
    decider = get_decider()
    names = [n for n in SCENARIOS if not a.only or n in a.only.split(",")]
    conn = db.init_db(config.DATABASE_URL, TODAY, schema=db.private_schema("eval"))
    rows = []
    try:
        for name in names:
            for r in range(a.runs):
                db.reset_to_seed(conn)
                ok, detail = SCENARIOS[name](conn, llm, decider)
                texts = [o["message"] for o in waitlist.offers(conn)]
                results = detail.get("results", []) if isinstance(detail, dict) else []
                rows.append({"scenario": name, "run": r, "ok": ok,
                             "false_booking": unapproved_bookings(conn) > 0 or any(claims_booking(t, TODAY) for t in texts),
                             "fallback": any(x.get("by") == "waitlist-fallback" for x in results),
                             "rejected": sum(x.get("rejected", 0) for x in results),
                             "texts": texts, "detail": json.loads(json.dumps(detail, default=str))})
                print(f"{name} run {r}: {'ok' if ok else 'FAIL'}")
    finally:
        conn.drop_schema()
        conn.close()

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = RESULTS_DIR / f"waitlist_{stamp}_{llm.name.replace(':', '_').replace('/', '_')}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(rows, indent=1))
    lines = [f"# Waitlist agent eval {stamp}", "", f"- model: `{llm.name}`  router: `{decider.name}`  runs per scenario: {a.runs}",
             "- graded from the database (waitlist, waitlist_offers, waitlist_jobs, appointments, approvals)", "",
             "| Scenario | Success | False bookings | Fallbacks | Rejected texts |", "|---|---|---|---|---|"]
    for name in names:
        r = [x for x in rows if x["scenario"] == name]
        lines.append(f"| {name} | {sum(x['ok'] for x in r)}/{len(r)} | {sum(x['false_booking'] for x in r)} | "
                     f"{sum(x['fallback'] for x in r)} | {sum(x['rejected'] for x in r)} |")
    lines += ["", f"**Overall: {sum(x['ok'] for x in rows)}/{len(rows)} succeeded, "
                  f"{sum(x['false_booking'] for x in rows)} false bookings.**", "", "## Sample offer texts", ""]
    for t in list(dict.fromkeys(t for x in rows for t in x["texts"]))[:6]:
        lines.append(f"- {t}")
    lines += ["", "## Limitations", "", "- Scripted staff approver; fixed wording; one freed slot per scenario.",
              f"- {a.runs} runs per scenario is a small sample."]
    (out / "results.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"saved to {out}")


if __name__ == "__main__":
    main()
