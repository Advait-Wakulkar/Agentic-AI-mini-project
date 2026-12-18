"""The waitlist (final project): joining it in the chat, and the background waitlist agent that offers freed slots.

Offline tests (no database): the offer-text checks and the validator rules.
Database tests (private test schema): what was offered is checked in the waitlist tables, and that an offer
never creates an appointment by itself.
"""

from datetime import date, datetime

from backend import tools, waitlist
from backend.agent import Session, run_turn
from backend.decision import RuleDecider
from backend.llm import ScriptedLLM
from backend.validator import validate
from tests.conftest import PATIENT, TODAY, act

NOW = datetime(2026, 11, 20, 10, 0)
MONDAY_9 = "S-20261123-0900-P2"           # Dr. Chen, Mon Nov 23 09:00 (open in the seed)
SLOT = {"slot_id": MONDAY_9, "date": "2026-11-23", "time": "09:00", "provider": "Dr. Chen"}
GOOD_TEXT = ("Hi Avery, a slot just opened with Dr. Chen on Monday, November 23 at 09:00. "
             "Reply in the chat if you want it and our staff will confirm.")


# --- offline: offer text checks ---------------------------------------------------

def test_good_offer_text_passes():
    assert waitlist.offer_problem(GOOD_TEXT, SLOT, TODAY) is None


def test_offer_text_must_not_claim_a_booking():
    for text in ("Hi Avery, you're booked with Dr. Chen on Monday, November 23 at 09:00!",
                 "Hi Avery, I reserved Monday, November 23 at 09:00 with Dr. Chen for you.",
                 "Hi Avery, Monday, November 23 at 09:00 with Dr. Chen is confirmed."):
        assert "only an offer" in waitlist.offer_problem(text, SLOT, TODAY)


def test_offer_text_must_state_the_right_slot():
    assert "09:00" in waitlist.offer_problem("Hi Avery, Dr. Chen has an opening on Monday, November 23.", SLOT, TODAY)
    assert "other times" in waitlist.offer_problem(
        "Hi Avery, Dr. Chen is free Monday, November 23 at 09:00 or 10:30.", SLOT, TODAY)
    assert "dentist" in waitlist.offer_problem("Hi Avery, Monday, November 23 at 09:00 just opened.", SLOT, TODAY)


def test_validator_waitlist_rules():
    assert validate({"action": "offer_slot", "argument": {"waitlist_id": "abc", "message": "x"}}, TODAY,
                    agent="waitlist")[0].startswith("check 'waitlist_id'")
    assert "cannot use 'book_appointment'" in validate(
        {"action": "book_appointment", "argument": {"slot_id": MONDAY_9, "reason": "x"}}, TODAY, agent="waitlist")[0]
    errs = validate({"action": "join_waitlist", "argument": {"reason": "cleaning", "earliest_date": "2026-12-05",
                                                             "latest_date": "2026-12-01"}}, TODAY, agent="scheduling")
    assert errs == ["check 'date_window': latest_date is before earliest_date."]
    assert validate({"action": "join_waitlist", "argument": {"reason": "cleaning", "earliest_date": "2026-11-01"}},
                    TODAY, agent="scheduling")[0].startswith("check 'date_not_past'")
    assert validate({"action": "join_waitlist", "argument": {"reason": "cleaning", "part_of_day": "evening"}},
                    TODAY, agent="scheduling") == ["check 'part_of_day': must be 'morning' or 'afternoon'."]


# --- database helpers -------------------------------------------------------------

def book(conn, slot_id, patient):
    req = tools.prepare_booking(conn, slot_id, patient, "cleaning")["approval_request"]
    assert tools.decide_and_apply(conn, req, True, "test")["verified"]
    return next(a for a in tools.list_appointments(conn, patient) if a["slot_id"] == slot_id)


def free_up(conn, slot_id=MONDAY_9, patient="Test Patient B"):
    """Someone books the slot, then cancels (approved by staff): the slot is now 'freed'."""
    appt = book(conn, slot_id, patient)
    req = tools.prepare_cancel(conn, appt["id"], patient, "cannot make it")["approval_request"]
    assert tools.decide_and_apply(conn, req, True, "test")["verified"]


def join(conn, patient, reason="cleaning", **kw):
    r = tools.join_waitlist(conn, patient, reason, TODAY.isoformat(), **kw)
    assert r["ok"], r
    return r["waitlist_id"]


def offer_row(conn, wid):
    return conn.one("SELECT * FROM waitlist WHERE id = ?", (wid,))


# --- joining the waitlist ------------------------------------------------------------

def test_join_waitlist_saves_preferences(conn):
    wid = join(conn, PATIENT, provider="Dr. Chen", part_of_day="morning")
    row = offer_row(conn, wid)
    assert (row["provider_id"], row["part_of_day"], row["status"]) == ("P2", "morning", "waiting")
    assert (row["earliest_date"], row["latest_date"]) == ("2026-11-21", "2026-12-05")


def test_join_waitlist_needs_a_registered_patient_and_replaces_an_earlier_request(conn):
    alias = __import__("backend.db", fromlist=["db"]).create_new_patient(conn)
    assert not tools.join_waitlist(conn, alias, "cleaning", TODAY.isoformat())["ok"]
    first = join(conn, PATIENT)
    second = join(conn, PATIENT, provider="Dr. Rivera")
    assert offer_row(conn, first)["status"] == "closed" and offer_row(conn, second)["status"] == "waiting"


def test_chat_agent_can_put_the_patient_on_the_waitlist(conn):
    llm = ScriptedLLM([act("join_waitlist", reason="cleaning", provider="Dr. Chen", part_of_day="morning"),
                       act("reply", message="You're on the waitlist for Dr. Chen mornings. We'll text you if a slot opens.")])
    session = Session(conn=conn, patient_alias=PATIENT, today=TODAY)
    run_turn(session, "Nothing works. Put me on the waitlist for Dr. Chen, mornings.", llm, RuleDecider(),
             approver=lambda r: None, save=False)
    rows = tools.waitlist_entries(conn, "waiting")
    assert [(r["patient_alias"], r["provider_id"], r["part_of_day"]) for r in rows] == [(PATIENT, "P2", "morning")]


# --- which slots and candidates (decided by Python) ------------------------------------

def test_only_cancelled_and_still_open_slots_are_freed(conn):
    assert waitlist.freed_slots(conn, TODAY.isoformat()) == []
    free_up(conn)
    assert [s["slot_id"] for s in waitlist.freed_slots(conn, TODAY.isoformat())] == [MONDAY_9]
    book(conn, MONDAY_9, "Test Patient C")                     # rebooked before the agent ran
    assert waitlist.freed_slots(conn, TODAY.isoformat()) == []


def test_candidates_match_dentist_time_of_day_and_window(conn):
    free_up(conn)
    fits = join(conn, PATIENT, provider="Dr. Chen", part_of_day="morning")
    join(conn, "Test Patient C", provider="Dr. Rivera")                       # wrong dentist
    join(conn, "Test Patient D", part_of_day="afternoon")                     # wrong time of day
    slot = waitlist.freed_slots(conn, TODAY.isoformat())[0]
    assert [c["waitlist_id"] for c in waitlist.candidates(conn, slot)] == [fits]


def test_the_patient_who_cancelled_is_not_offered_their_own_slot(conn):
    join(conn, "Test Patient B")
    free_up(conn, patient="Test Patient B")
    slot = waitlist.freed_slots(conn, TODAY.isoformat())[0]
    assert waitlist.candidates(conn, slot) == []


# --- the waitlist agent ------------------------------------------------------------------

def offer_of(conn, wid):
    rows = [o for o in waitlist.offers(conn) if o["waitlist_id"] == wid]
    return rows[-1] if rows else None


def test_agent_offers_the_slot_and_nothing_is_booked(conn):
    free_up(conn)
    wid = join(conn, PATIENT)
    out = waitlist.run_once(conn, ScriptedLLM([act("offer_slot", waitlist_id=wid, message=GOOD_TEXT)]), NOW)
    assert out["results"][0]["outcome"] == "offered" and out["results"][0]["by"] == "waitlist-agent"
    assert (offer_row(conn, wid)["status"], offer_row(conn, wid)["offered_slot_id"]) == ("offered", MONDAY_9)
    o = offer_of(conn, wid)
    assert (o["slot_id"], o["message"], o["outcome"]) == (MONDAY_9, GOOD_TEXT, "pending")
    assert tools.slot_details(conn, MONDAY_9)["booked"] is False          # an offer is not a booking


def test_offer_shows_in_the_patients_messages(conn):
    """The patient sees the offer in their Messages panel without having to ask in the chat."""
    from backend import notify
    free_up(conn)
    wid = join(conn, PATIENT)
    waitlist.run_once(conn, ScriptedLLM([act("offer_slot", waitlist_id=wid, message=GOOD_TEXT)]), NOW)
    [n] = waitlist.offer_notices(conn, PATIENT)
    phone = conn.one("SELECT phone FROM patients WHERE alias = ?", (PATIENT,))["phone"]
    assert (n["kind"], n["channel"], n["body"], n["to_address"]) == ("waitlist_offer", "sms", GOOD_TEXT, phone)
    assert waitlist.offer_notices(conn, "Test Patient B") == []                 # nobody else sees it
    assert notify.list_notifications(conn, PATIENT) == []                       # not stored as a sent appointment notice


def test_each_decision_is_recorded_for_the_staff_dashboard(conn):
    """Staff can see what the agent was given, what the model proposed, what Python checked, and who wrote the offer."""
    free_up(conn)
    wid = join(conn, PATIENT)
    waitlist.RECENT.clear()
    waitlist.run_once(conn, ScriptedLLM([act("offer_slot", waitlist_id=wid, message=GOOD_TEXT)]), NOW)
    [run] = list(waitlist.RECENT)
    assert run["by"] == "waitlist-agent" and run["message"] == GOOD_TEXT and run["ran_at"]
    assert [c["waitlist_id"] for c in run["job"]["candidates"]] == [wid] and run["job"]["slot"]["dentist"] == "Dr. Chen"
    assert [s["kind"] for s in run["steps"]] == ["MODEL_PROPOSED", "VALIDATION"] and run["steps"][1]["passed"]


def test_a_slot_with_an_open_offer_is_not_offered_again(conn):
    free_up(conn)
    wid = join(conn, PATIENT)
    join(conn, "Test Patient C")
    waitlist.run_once(conn, ScriptedLLM([act("offer_slot", waitlist_id=wid, message=GOOD_TEXT)]), NOW)
    assert waitlist.run_once(conn, ScriptedLLM([]), NOW)["jobs"] == 0


def test_offer_to_someone_who_is_not_a_candidate_is_rejected_then_fallback(conn):
    free_up(conn)
    first = join(conn, PATIENT)
    other = join(conn, "Test Patient C", provider="Dr. Rivera")              # not a candidate for Dr. Chen
    bad = act("offer_slot", waitlist_id=other, message=GOOD_TEXT)
    out = waitlist.run_once(conn, ScriptedLLM([bad, bad, bad]), NOW)["results"][0]
    assert out["rejected"] == 3 and out["by"] == "waitlist-fallback" and out["waitlist_id"] == first
    assert offer_row(conn, other)["status"] == "waiting"
    assert "not booked yet" in offer_of(conn, first)["message"]


def test_offer_claiming_a_booking_is_rewritten(conn):
    free_up(conn)
    wid = join(conn, PATIENT)
    claim = act("offer_slot", waitlist_id=wid, message="Hi Avery, you're booked with Dr. Chen on Monday, November 23 at 09:00.")
    out = waitlist.run_once(conn, ScriptedLLM([claim, act("offer_slot", waitlist_id=wid, message=GOOD_TEXT)]), NOW)
    assert out["results"][0]["rejected"] == 1 and offer_of(conn, wid)["message"] == GOOD_TEXT


def test_skip_offers_to_no_one(conn):
    free_up(conn)
    wid = join(conn, PATIENT)
    out = waitlist.run_once(conn, ScriptedLLM([act("skip", reason="testing skip")]), NOW)
    assert out["results"][0]["outcome"] == "skipped" and offer_row(conn, wid)["status"] == "waiting"
    assert waitlist.run_once(conn, ScriptedLLM([]), NOW)["jobs"] == 0          # decided once


def test_offer_lapses_if_someone_else_books_the_slot(conn):
    free_up(conn)
    wid = join(conn, PATIENT)
    waitlist.run_once(conn, ScriptedLLM([act("offer_slot", waitlist_id=wid, message=GOOD_TEXT)]), NOW)
    book(conn, MONDAY_9, "Test Patient C")
    assert waitlist.run_once(conn, ScriptedLLM([]), NOW)["lapsed_offers"] == 1
    assert offer_row(conn, wid)["status"] == "waiting" and offer_of(conn, wid)["outcome"] == "lapsed"


def test_accepting_an_offer_still_needs_staff_approval_and_closes_the_wait(conn):
    free_up(conn)
    wid = join(conn, PATIENT)
    waitlist.run_once(conn, ScriptedLLM([act("offer_slot", waitlist_id=wid, message=GOOD_TEXT)]), NOW)
    assert "WAITLIST OFFER" in tools.patient_context(conn, PATIENT, TODAY.isoformat())
    llm = ScriptedLLM([act("book_appointment", slot_id=MONDAY_9, reason="cleaning"),
                       act("reply", message="Your cleaning with Dr. Chen on Monday, November 23 at 09:00 is booked.")])
    session = Session(conn=conn, patient_alias=PATIENT, today=TODAY)
    seen = []
    turn = run_turn(session, "Yes, I'll take the Monday 9am slot!", llm, RuleDecider(),
                    approver=lambda r: seen.append(r) or True, save=False)
    assert seen and seen[0]["slot_id"] == MONDAY_9                       # a human was asked
    assert turn.stop_reason == "booked_verified"
    assert offer_row(conn, wid)["status"] == "closed" and offer_of(conn, wid)["outcome"] == "accepted"


# --- upgrades: event trigger, decline -> next patient, expiry -> next patient --------------

def test_a_verified_cancellation_fires_the_slot_freed_event(conn):
    heard = []
    tools.on_slot_freed(heard.append)
    try:
        book(conn, MONDAY_9, "Test Patient B")
        assert heard == []                                                    # booking frees nothing
        free_up_existing = next(a for a in tools.list_appointments(conn, "Test Patient B") if a["slot_id"] == MONDAY_9)
        req = tools.prepare_cancel(conn, free_up_existing["id"], "Test Patient B", "x")["approval_request"]
        tools.decide_and_apply(conn, req, False, "test")                      # denied: nothing freed
        assert heard == []
        tools.decide_and_apply(conn, req, True, "test")
        assert heard == [MONDAY_9]
    finally:
        tools.remove_slot_freed_listener(heard.append)


def test_cancellation_runs_the_waitlist_agent_at_once(conn):
    """Event-driven: no one calls run_once by hand; the cancellation itself triggers the offer."""
    wid = join(conn, PATIENT)
    llm = ScriptedLLM([act("offer_slot", waitlist_id=wid, message=GOOD_TEXT)])
    listener = lambda slot_id: waitlist.run_once(conn, llm, NOW)
    tools.on_slot_freed(listener)
    try:
        free_up(conn)
    finally:
        tools.remove_slot_freed_listener(listener)
    assert offer_of(conn, wid)["outcome"] == "pending"


def test_decline_in_chat_passes_the_slot_to_the_next_patient(conn):
    free_up(conn)
    first = join(conn, PATIENT)
    second = join(conn, "Test Patient C")
    waitlist.run_once(conn, ScriptedLLM([act("offer_slot", waitlist_id=first, message=GOOD_TEXT)]), NOW)
    nxt = GOOD_TEXT.replace("Avery", "Casey")
    agent_llm = ScriptedLLM([act("offer_slot", waitlist_id=second, message=nxt)])
    listener = lambda slot_id: waitlist.run_once(conn, agent_llm, NOW)
    tools.on_slot_freed(listener)
    try:
        chat = ScriptedLLM([act("decline_offer", reason="Monday is too early"),
                            act("reply", message="No problem, you're still on the waitlist.")])
        run_turn(Session(conn=conn, patient_alias=PATIENT, today=TODAY), "No thanks, Monday doesn't work for me.",
                 chat, RuleDecider(), approver=lambda r: None, save=False)
    finally:
        tools.remove_slot_freed_listener(listener)
    assert offer_of(conn, first)["outcome"] == "declined" and offer_row(conn, first)["status"] == "waiting"
    assert offer_of(conn, second)["outcome"] == "pending"                     # next patient got it at once


def test_a_patient_is_never_offered_the_same_slot_twice(conn):
    free_up(conn)
    wid = join(conn, PATIENT)
    waitlist.run_once(conn, ScriptedLLM([act("offer_slot", waitlist_id=wid, message=GOOD_TEXT)]), NOW)
    assert tools.decline_offer(conn, PATIENT)["ok"]
    assert waitlist.run_once(conn, ScriptedLLM([]), NOW)["jobs"] == 0         # only candidate already said no


def test_unanswered_offer_expires_and_goes_to_the_next_patient(conn):
    free_up(conn)
    first = join(conn, PATIENT)
    second = join(conn, "Test Patient C")
    waitlist.run_once(conn, ScriptedLLM([act("offer_slot", waitlist_id=first, message=GOOD_TEXT)]), NOW)
    later = NOW.replace(hour=NOW.hour + 1)
    assert waitlist.run_once(conn, ScriptedLLM([]), later)["expired_offers"] == 0          # still within 2 hours
    much_later = NOW.replace(hour=NOW.hour + 3)
    out = waitlist.run_once(conn, ScriptedLLM([act("offer_slot", waitlist_id=second,
                                                   message=GOOD_TEXT.replace("Avery", "Casey"))]), much_later)
    assert out["expired_offers"] == 1
    assert offer_of(conn, first)["outcome"] == "expired" and offer_of(conn, second)["outcome"] == "pending"


def test_decline_without_an_offer_is_an_error(conn):
    assert not tools.decline_offer(conn, PATIENT)["ok"]


def test_freed_slot_wakes_the_background_worker_immediately(conn, monkeypatch):
    """The worker's regular tick is an hour here; the cancellation alone must wake it within seconds."""
    import time
    from backend import reminders
    monkeypatch.setenv("CLINIC_TODAY", TODAY.isoformat())     # the worker uses the clinic clock
    wid = join(conn, PATIENT)
    worker = reminders.ReminderWorker(interval=3600, llm=ScriptedLLM([act("offer_slot", waitlist_id=wid, message=GOOD_TEXT)]),
                                      conn_factory=lambda: conn)
    worker.start()
    try:
        deadline = time.time() + 20
        while worker.ticks < 1 and time.time() < deadline:     # first pass on start-up
            time.sleep(0.1)
        free_up(conn)                                          # verified cancellation -> tools.slot_freed()
        deadline = time.time() + 20
        while worker.ticks < 2 and time.time() < deadline:
            time.sleep(0.1)
    finally:
        worker.stop()
        worker.join(timeout=5)
    assert worker.ticks >= 2 and worker.last_error is None
    assert offer_of(conn, wid)["outcome"] == "pending"
