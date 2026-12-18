"""The WAITLIST agent (final project): a background agent that offers freed slots to waiting patients.

When a cancellation frees a slot, someone on the waitlist may want it. The split of work:

    1. Python finds the work (freed_slots) and the CANDIDATES: waiting patients whose dentist, date window
       and part of day match the slot. The model never sees anyone who does not fit.
    2. The model decides WHO gets the offer (or that no one should) and writes the text:
       offer_slot(waitlist_id, message) or skip(reason). Default: whoever has waited longest; a candidate
       reporting pain or an urgent problem goes first.
    3. Python checks the decision: the waitlist_id must be one of the candidates, the text must state the right
       date, time and dentist and no other time, must not claim anything is booked, and no medical advice or
       phone numbers. It then records the offer (simulated text) and the decision.
    4. An offer is NOT a booking. The patient books it in the chat, and staff approve as usual.
    5. If the model fails, Python offers the slot to the longest-waiting candidate with a template (fallback).

The loop keeps going until the slot is filled or nobody is left:
    cancellation -> offer -> patient declines (decline_offer) or does not answer in WAITLIST_OFFER_HOURS
                 -> next candidate -> ... -> accepted -> staff approve -> booked
Runs are event-driven: a verified cancellation or a decline calls tools.slot_freed(), which wakes the background
worker at once; its regular tick is only the backup. A slot has at most one open offer at a time, and a patient is
never offered the same slot twice (unique indexes on waitlist_offers).
"""

import json
import logging
import re
from collections import deque
from datetime import date, datetime, timedelta
from typing import Optional

from backend import config, tools
from backend.agent import claims_booking
from backend.llm import LLMError
from backend.prompts import _actions_block
from backend.reminders import _message_problem
from backend.validator import parse_proposal, validate

log = logging.getLogger("waitlist")
# The agent's recent decisions (input, model proposals, validation, outcome) for the staff dashboard. In memory only.
RECENT: deque = deque(maxlen=20)

URGENT = re.compile(r"\b(pain|hurts?|hurting|ache|aching|toothache|swollen|swelling|broken|chipped|cracked|bleed(ing)?|"
                    r"urgent|emergency|asap)\b", re.I)


def close_stale_offers(conn, now: datetime) -> dict:
    """Open offers that can no longer be accepted: the slot was booked by someone else (lapsed), or nobody answered
    within WAITLIST_OFFER_HOURS (expired). The patient goes back to waiting; the slot can go to the next person."""
    stamp = now.isoformat(timespec="seconds")
    lapsed = conn.query(
        "UPDATE waitlist_offers o SET outcome = 'lapsed', closed_at = ? WHERE o.outcome = 'pending' AND EXISTS ("
        " SELECT 1 FROM appointments a JOIN waitlist w ON w.id = o.waitlist_id WHERE a.slot_id = o.slot_id"
        " AND a.status = 'booked' AND a.patient_alias <> w.patient_alias) RETURNING o.waitlist_id", (stamp,))
    cutoff = (now - timedelta(hours=config.WAITLIST_OFFER_HOURS)).isoformat(timespec="seconds")
    expired = conn.query("UPDATE waitlist_offers SET outcome = 'expired', closed_at = ? WHERE outcome = 'pending'"
                         " AND offered_at < ? RETURNING waitlist_id", (stamp, cutoff))
    ids = [r["waitlist_id"] for r in lapsed + expired]
    for wid in ids:
        conn.run("UPDATE waitlist SET status = 'waiting', offered_slot_id = NULL WHERE id = ? AND status = 'offered'",
                 (wid,))
    return {"lapsed": len(lapsed), "expired": len(expired)}


def freed_slots(conn, today: str) -> list[dict]:
    """Upcoming slots freed by a cancellation (or a declined / expired offer) that are open, have no open offer,
    and were not skipped by the waitlist agent."""
    return conn.query(
        "SELECT s.id AS slot_id, s.date, s.start_time AS time, s.provider_id, p.name AS provider,"
        " (SELECT a.patient_alias FROM appointments a WHERE a.slot_id = s.id AND a.status = 'cancelled'"
        "   ORDER BY a.cancelled_at DESC LIMIT 1) AS cancelled_by"
        " FROM slots s JOIN providers p ON p.id = s.provider_id"
        " WHERE s.date > ?"
        "   AND EXISTS (SELECT 1 FROM appointments a WHERE a.slot_id = s.id AND a.status = 'cancelled')"
        "   AND NOT EXISTS (SELECT 1 FROM appointments a WHERE a.slot_id = s.id AND a.status = 'booked')"
        "   AND NOT EXISTS (SELECT 1 FROM waitlist_offers o WHERE o.slot_id = s.id AND o.outcome = 'pending')"
        "   AND NOT EXISTS (SELECT 1 FROM waitlist_jobs j WHERE j.slot_id = s.id)"
        " ORDER BY s.date, s.start_time", (today,))


def candidates(conn, slot: dict) -> list[dict]:
    """Waiting patients this slot fits and who were not offered it before (Python decides who is eligible;
    the model picks among them)."""
    part = "morning" if slot["time"] < "12:00" else "afternoon"
    rows = conn.query(
        "SELECT w.id AS waitlist_id, w.patient_alias, w.created_at, w.reason, w.part_of_day, w.provider_id,"
        " w.earliest_date, w.latest_date, pa.first_name"
        " FROM waitlist w JOIN patients pa ON pa.alias = w.patient_alias"
        " WHERE w.status = 'waiting' AND (w.provider_id IS NULL OR w.provider_id = ?)"
        "   AND ? BETWEEN w.earliest_date AND w.latest_date AND (w.part_of_day IS NULL OR w.part_of_day = ?)"
        "   AND w.patient_alias <> COALESCE(?, '')"
        "   AND NOT EXISTS (SELECT 1 FROM waitlist_offers o WHERE o.waitlist_id = w.id AND o.slot_id = ?)"
        "   AND NOT EXISTS (SELECT 1 FROM appointments a JOIN slots s2 ON s2.id = a.slot_id"
        "     WHERE a.patient_alias = w.patient_alias AND a.status = 'booked' AND s2.date = ?)"
        " ORDER BY w.created_at, w.id",
        (slot["provider_id"], slot["date"], part, slot.get("cancelled_by"), slot["slot_id"], slot["date"]))
    return rows


def _when(slot: dict) -> str:
    d = date.fromisoformat(slot["date"])
    return f"{d:%A, %B} {d.day} at {slot['time']} with {slot['provider']}"


SYSTEM = """You are the WAITLIST agent for Bright Smile Dental, a fictional dental office.
You run in the background (no chat). A cancellation freed the slot in the JOB. Decide which ONE candidate
gets a text offer, or that no one should, and write the text. All data is fictional.

How to choose:
- Default: the candidate who has waited longest (earliest waiting_since).
- A candidate whose reason mentions pain, swelling, a broken tooth or another urgent problem goes first.
- Use skip only if no candidate should get it, and say why.

The text:
- Greet them by first name. State the exact date, time and dentist from the JOB. Mention no other time.
- It is an OFFER, not a booking: say the slot is open and they can reply in the chat to book it (staff approve).
  Never say it is booked, reserved, confirmed or held for them.
- Short (under 300 characters). No medical advice. No phone numbers.

Reply with exactly one JSON object per step: {{"action": "<name>", "argument": {{...}}}}
Actions:
{actions}
"""


def _template(slot: dict, first: str) -> str:
    return (f"Bright Smile Dental: Hi {first}, a slot just opened: {_when(slot)}. "
            "It is not booked yet. Reply in the chat if you want it, and our staff will confirm.")


def _offer(conn, cand: dict, slot: dict, message: str, by: str, now: datetime) -> bool:
    stamp = now.isoformat(timespec="seconds")
    try:
        with conn.transaction():
            rows = conn.query("UPDATE waitlist SET status = 'offered', offered_slot_id = ? WHERE id = ? AND status = 'waiting'"
                              " RETURNING id", (slot["slot_id"], cand["waitlist_id"]))
            if not rows:
                return False
            conn.run("INSERT INTO waitlist_offers (waitlist_id, slot_id, message, offered_by, offered_at)"
                     " VALUES (?,?,?,?,?)", (cand["waitlist_id"], slot["slot_id"], message, by, stamp))
    except tools.IntegrityError:      # another run offered this slot first
        return False
    return True


def _skip(conn, slot: dict, detail: str, by: str, now: datetime) -> None:
    conn.run("INSERT INTO waitlist_jobs (slot_id, outcome, detail, decided_by, decided_at)"
             " VALUES (?, 'skipped', ?, ?, ?) ON CONFLICT (slot_id) DO NOTHING",
             (slot["slot_id"], detail[:500], by, now.isoformat(timespec="seconds")))


def offer_problem(message: str, slot: dict, today: date) -> Optional[str]:
    """Python checks on an offer text (same grounding checks as the reminder agent, plus: never claim a booking)."""
    problem = _message_problem(message, {"date": slot["date"], "time": slot["time"]}, today)
    if problem:
        return problem
    if slot["provider"].split()[-1].lower() not in message.lower():
        return f"the message must name the dentist ({slot['provider']})."
    if claims_booking(message, today) or re.search(r"\b(reserved|held for you|holding it|confirmed)\b", message, re.I):
        return "the text must not say the slot is booked, reserved, held or confirmed: it is only an offer."
    return None


def run_job(conn, llm, slot: dict, cands: list[dict], now: datetime) -> dict:
    today = now.date()
    by_id = {str(c["waitlist_id"]): c for c in cands}
    job = {"slot": {"date": slot["date"], "weekday": f"{date.fromisoformat(slot['date']):%A}", "time": slot["time"],
                    "dentist": slot["provider"]},
           "candidates": [{"waitlist_id": c["waitlist_id"], "first_name": c["first_name"] or "there",
                           "waiting_since": c["created_at"], "reason": c["reason"],
                           "wants": f"{c['part_of_day'] or 'any time'}, {c['earliest_date']} to {c['latest_date']}"}
                          for c in cands]}
    history = [{"role": "system", "content": SYSTEM.format(actions=_actions_block("waitlist"))},
               {"role": "user", "content": "JOB: " + json.dumps(job)}]
    steps, invalid, outcome = [], 0, None

    for _ in range(config.MAX_STEPS):
        try:
            raw = llm.chat(history)
        except LLMError as e:
            steps.append({"kind": "LLM_ERROR", "error": str(e)})
            break
        history.append({"role": "assistant", "content": raw})
        proposal, parse_error = parse_proposal(raw)
        errors = [f"parser: {parse_error}"] if parse_error else validate(proposal, today, conn, agent="waitlist")
        steps.append({"kind": "MODEL_PROPOSED", "proposal": proposal, "raw": raw[:500]})
        action, arg = (proposal or {}).get("action"), (proposal or {}).get("argument") or {}
        if not errors and action == "offer_slot":
            cand = by_id.get(str(arg["waitlist_id"]).strip())
            if cand is None:
                errors = [f"check 'candidate': waitlist_id {arg['waitlist_id']} is not one of the candidates "
                          f"({', '.join(by_id)})."]
            else:
                problem = offer_problem(arg["message"], slot, today)
                if problem:
                    errors = [f"check 'grounded_offer': {problem} Rewrite it."]
        if errors:
            invalid += 1
            steps.append({"kind": "VALIDATION", "passed": False, "errors": errors})
            history.append({"role": "user", "content": "OBSERVATION: " + json.dumps({"ok": False, "rejected": True,
                                                                                    "errors": errors})})
            if invalid >= config.MAX_INVALID:
                break
            continue
        steps.append({"kind": "VALIDATION", "passed": True})
        if action == "skip":
            _skip(conn, slot, arg["reason"], "waitlist-agent", now)
            outcome = {"outcome": "skipped", "reason": arg["reason"], "by": "waitlist-agent"}
        else:
            cand = by_id[str(arg["waitlist_id"]).strip()]
            if _offer(conn, cand, slot, arg["message"], "waitlist-agent", now):
                outcome = {"outcome": "offered", "waitlist_id": cand["waitlist_id"], "patient": cand["patient_alias"],
                           "message": arg["message"], "by": "waitlist-agent"}
            else:
                outcome = {"outcome": "not_saved", "detail": "the entry was no longer waiting"}
        break

    if outcome is None:   # grounded fallback: the longest-waiting candidate gets a correct template
        cand = cands[0]
        msg = _template(slot, cand["first_name"] or "there")
        _offer(conn, cand, slot, msg, "waitlist-fallback", now)
        outcome = {"outcome": "offered", "waitlist_id": cand["waitlist_id"], "patient": cand["patient_alias"],
                   "message": msg, "by": "waitlist-fallback"}
        steps.append({"kind": "FALLBACK"})
    return {"slot_id": slot["slot_id"], "when": _when(slot), "candidates": [c["waitlist_id"] for c in cands],
            "job": job, "rejected": invalid, **outcome, "steps": steps}


def run_once(conn, llm, now: Optional[datetime] = None) -> dict:
    """Close stale offers, then decide every freed slot that has candidates. Safe to call repeatedly."""
    from backend.reminders import clinic_now
    now = now or clinic_now()
    closed = close_stale_offers(conn, now)
    results = []
    for slot in freed_slots(conn, now.date().isoformat()):
        cands = candidates(conn, slot)
        if not cands:
            continue              # nobody fits yet; a later run checks again (someone may join the waitlist)
        try:
            results.append(run_job(conn, llm, slot, cands, now))
        except Exception as e:    # one bad job must not stop the others
            log.warning("waitlist job for slot %s failed: %s", slot["slot_id"], str(e)[:200])
            results.append({"slot_id": slot["slot_id"], "outcome": "error", "error": str(e)[:200]})
    stamp = datetime.now().isoformat(timespec="seconds")
    RECENT.extend({"ran_at": stamp, **r} for r in results)
    return {"ran_at": datetime.now().isoformat(timespec="seconds"), "clinic_now": now.isoformat(timespec="minutes"),
            "lapsed_offers": closed["lapsed"], "expired_offers": closed["expired"], "jobs": len(results),
            "results": results}


def offers(conn) -> list[dict]:
    return conn.query("SELECT o.*, w.patient_alias FROM waitlist_offers o JOIN waitlist w ON w.id = o.waitlist_id"
                      " ORDER BY o.offered_at, o.id")


def offer_notices(conn, patient_alias: str) -> list[dict]:
    """The patient's waitlist offers, shaped like notifications so the patient's Messages panel can show them.
    The offer is a simulated text to the phone on the patient record (never an address the model chose)."""
    rows = conn.query("SELECT o.id, o.message, o.offered_at, o.outcome, p.phone FROM waitlist_offers o"
                      " JOIN waitlist w ON w.id = o.waitlist_id JOIN patients p ON p.alias = w.patient_alias"
                      " WHERE w.patient_alias = ? ORDER BY o.id DESC", (patient_alias,))
    return [{"id": -r["id"], "appointment_id": None, "patient_alias": patient_alias, "kind": "waitlist_offer",
             "channel": "sms", "to_address": r["phone"] or "phone on file", "subject": None, "body": r["message"],
             "has_invite": False, "status": "simulated", "sent_by": "waitlist-agent", "created_at": r["offered_at"],
             "outcome": r["outcome"]} for r in rows]
