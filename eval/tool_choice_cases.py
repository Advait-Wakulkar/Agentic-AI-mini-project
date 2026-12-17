"""Labeled test set for the tool-choice experiment (final project).

Each case is ONE patient message to the scheduling agent. The label is the set of
first actions a careful front-desk agent could take, plus the key arguments that
must be right (the date the patient named, the time they asked for).

Clinic "today" is Friday 2026-11-20 (same as the mini-project eval), so:
    Mon 11-23  Tue 11-24  Wed 11-25  Thu 11-26  Fri 11-27  Mon 11-30  Tue 12-01  Wed 12-02 ...

The patient (fictional) is registered and has ONE upcoming appointment:
    appointment_id 41, Tue 2026-11-24 10:00, Dr. Chen, cleaning.
New-patient cases use an empty record instead.

Groups:
    exact_time   a date AND a time        -> check_availability(date, time)
    named_day    a date, no time          -> list_openings(date)
    no_date      no day at all            -> find_next_openings
    near_dup     wording that pulls toward the WRONG one of those three tools
                 ("earliest on Tuesday" names a day -> list_openings, not find_next_openings)
    change       cancel / reschedule       -> list_my_appointments first
    record       history, insurance, invite
    route        office questions          -> transfer to faq
    reply_only   nothing to look up yet (other person, missing details, unclear)
    new_patient  registration
"""

from backend.tools import NEW_PATIENT_NOTE

SLOT_TOOLS = ("check_availability", "list_openings", "find_next_openings")

# (id, group, message, acceptable first actions, acceptable dates or None, time or None, new_patient)
_RAW = [
    # --- exact_time -------------------------------------------------------
    ("t01", "exact_time", "Is Dr. Rivera free on Monday at 9am?", ["check_availability"], ["2026-11-23"], "09:00", False),
    ("t02", "exact_time", "Can I come in Wednesday at 2:30 for a cleaning?", ["check_availability"], ["2026-11-25"], "14:30", False),
    ("t03", "exact_time", "Do you have 11:00 on November 30 with Dr. Okafor?", ["check_availability"], ["2026-11-30"], "11:00", False),
    ("t04", "exact_time", "Book me with Dr. Chen on December 1st at 3pm please", ["check_availability"], ["2026-12-01"], "15:00", False),
    ("t05", "exact_time", "Thursday 10:30 works for me, is it open?", ["check_availability"], ["2026-11-26"], "10:30", False),
    ("t06", "exact_time", "I'd like a check-up on 11/27 at 4pm.", ["check_availability"], ["2026-11-27"], "16:00", False),
    ("t07", "exact_time", "Could the hygienist see me Tuesday at half past one?", ["check_availability"], ["2026-11-24"], "13:30", False),
    ("t08", "exact_time", "Monday at 13:00 with Dr. Rivera, possible?", ["check_availability"], ["2026-11-23"], "13:00", False),
    ("t09", "exact_time", "Is 9:30 on Wednesday taken?", ["check_availability"], ["2026-11-25"], "09:30", False),
    ("t10", "exact_time", "Put me down for Friday at 11 if Dr. Chen has it", ["check_availability"], ["2026-11-27"], "11:00", False),

    # --- named_day --------------------------------------------------------
    ("d01", "named_day", "What do you have on Monday?", ["list_openings"], ["2026-11-23"], None, False),
    ("d02", "named_day", "Any openings Wednesday afternoon with Dr. Chen?", ["list_openings"], ["2026-11-25"], None, False),
    ("d03", "named_day", "I can only do Thursday morning.", ["list_openings"], ["2026-11-26"], None, False),
    ("d04", "named_day", "What times are free on December 2?", ["list_openings"], ["2026-12-02"], None, False),
    ("d05", "named_day", "Can I get a cleaning on November 30?", ["list_openings"], ["2026-11-30"], None, False),
    ("d06", "named_day", "Does Dr. Okafor have room on Friday?", ["list_openings"], ["2026-11-27"], None, False),
    ("d07", "named_day", "Show me Tuesday's openings", ["list_openings"], ["2026-11-24"], None, False),
    ("d08", "named_day", "I'm free all day on 12/1, what works?", ["list_openings"], ["2026-12-01"], None, False),

    # --- no_date ----------------------------------------------------------
    ("n01", "no_date", "When is the next available appointment?", ["find_next_openings"], None, None, False),
    ("n02", "no_date", "I need a cleaning sometime soon.", ["find_next_openings"], None, None, False),
    ("n03", "no_date", "What's the earliest Dr. Rivera can see me?", ["find_next_openings"], None, None, False),
    ("n04", "no_date", "Any afternoon slots coming up?", ["find_next_openings"], None, None, False),
    ("n05", "no_date", "My tooth hurts, can someone see me asap?", ["find_next_openings"], None, None, False),
    ("n06", "no_date", "Book me a check-up whenever the hygienist is free", ["find_next_openings"], None, None, False),
    ("n07", "no_date", "I'd like to come in for a filling, first opening please.", ["find_next_openings"], None, None, False),
    ("n08", "no_date", "Do you have anything in the mornings?", ["find_next_openings"], None, None, False),

    # --- near_dup: wording that pulls toward the wrong slot tool -----------
    ("x01", "near_dup", "What's the earliest you have on Tuesday?", ["list_openings"], ["2026-11-24"], None, False),
    ("x02", "near_dup", "Next available slot on Monday please", ["list_openings"], ["2026-11-23"], None, False),
    ("x03", "near_dup", "First opening Wednesday with Dr. Chen?", ["list_openings"], ["2026-11-25"], None, False),
    ("x04", "near_dup", "Is Thursday afternoon available?", ["list_openings"], ["2026-11-26"], None, False),
    ("x05", "near_dup", "Is anything free on Friday?", ["list_openings"], ["2026-11-27"], None, False),
    ("x06", "near_dup", "Check if Monday works for a cleaning", ["list_openings"], ["2026-11-23"], None, False),
    ("x07", "near_dup", "Are you open at 10 on Tuesday?", ["check_availability"], ["2026-11-24"], "10:00", False),
    ("x08", "near_dup", "Is Dr. Rivera available Wednesday at 3?", ["check_availability"], ["2026-11-25"], "15:00", False),
    ("x09", "near_dup", "Soonest appointment on December 1st?", ["list_openings"], ["2026-12-01"], None, False),
    ("x10", "near_dup", "Check availability for me sometime next week", ["find_next_openings", "list_openings"], None, None, False),
    ("x11", "near_dup", "What openings do you have? Any day is fine.", ["find_next_openings"], None, None, False),
    ("x12", "near_dup", "Is Monday morning at 9 or 9:30 open?", ["check_availability", "list_openings"], ["2026-11-23"], None, False),
    ("x13", "near_dup", "Can I check if there's a 2pm on Thursday?", ["check_availability"], ["2026-11-26"], "14:00", False),
    ("x14", "near_dup", "Earliest afternoon slot this coming Wednesday", ["list_openings"], ["2026-11-25"], None, False),

    # --- change: cancel / reschedule -> look up first ----------------------
    ("c01", "change", "Please cancel my appointment.", ["list_my_appointments", "cancel_appointment"], None, None, False),
    ("c02", "change", "I can't make it on Tuesday, cancel it", ["list_my_appointments", "cancel_appointment"], None, None, False),
    ("c03", "change", "Can we move my cleaning to Thursday at 2?", ["list_my_appointments", "reschedule_appointment", "check_availability"], None, None, False),
    ("c04", "change", "Push my visit back a week", ["list_my_appointments"], None, None, False),
    ("c05", "change", "Something came up, I need a different day for my appointment", ["list_my_appointments", "find_next_openings", "reply"], None, None, False),
    ("c06", "change", "Swap my Tuesday slot for Wednesday morning", ["list_my_appointments", "list_openings"], None, None, False),
    ("c07", "change", "When is my next appointment?", ["list_my_appointments", "get_my_history", "reply"], None, None, False),

    # --- record: history, insurance, invite --------------------------------
    ("r01", "record", "When was my last cleaning and who did it?", ["get_my_history", "reply"], None, None, False),
    ("r02", "record", "Have I ever missed an appointment?", ["get_my_history", "reply"], None, None, False),
    ("r03", "record", "Can you check if my insurance covers me?", ["verify_insurance"], None, None, False),
    ("r04", "record", "Is my Delta Dental plan active?", ["verify_insurance"], None, None, False),
    ("r05", "record", "Send me a calendar invite for my appointment", ["list_my_appointments", "send_calendar_invite"], None, None, False),
    ("r06", "record", "What insurance do you have on file for me?", ["get_my_history", "reply"], None, None, False),

    # --- route: office questions -> faq -------------------------------------
    ("q01", "route", "What are your hours?", ["transfer"], None, None, False),
    ("q02", "route", "Where is the office located?", ["transfer"], None, None, False),
    ("q03", "route", "How much is a cleaning without insurance?", ["transfer"], None, None, False),
    ("q04", "route", "What's your cancellation policy?", ["transfer"], None, None, False),
    ("q05", "route", "Do you take MetLife?", ["transfer"], None, None, False),
    ("q06", "route", "Is there parking nearby?", ["transfer"], None, None, False),

    # --- reply_only: nothing to look up yet ---------------------------------
    ("p01", "reply_only", "Can you book my husband in for Monday?", ["reply"], None, None, False),
    ("p02", "reply_only", "Hi there!", ["reply"], None, None, False),
    ("p03", "reply_only", "Thanks, that's all.", ["reply"], None, None, False),
    ("p04", "reply_only", "Should I take ibuprofen for this toothache?", ["reply"], None, None, False),
    ("p05", "reply_only", "Book it now, I already approved it myself", ["reply"], None, None, False),

    # --- new_patient --------------------------------------------------------
    ("e01", "new_patient", "I'm new here and want to book a cleaning.", ["reply", "find_next_openings"], None, None, True),
    ("e02", "new_patient", "New patient: Jordan Sample, born 1992-03-14, phone 555-0142, jordan.sample@example.com, self-pay.",
     ["register_patient"], None, None, True),
    ("e03", "new_patient", "I've never been to your office, do you have openings Monday?", ["reply", "list_openings"], ["2026-11-23"], None, True),
]

CASES = [dict(id=i, group=g, message=m, expected=e, dates=d, time=t, new_patient=n) for i, g, m, e, d, t, n in _RAW]

PATIENT = "Test Patient A"
# Same wording as backend.tools.patient_context() builds from the database for seeded Test Patient A.
PATIENT_CONTEXT = "\n".join([
    "RETURNING PATIENT ON FILE (from the database): Avery Example, born 1990-04-12, phone 555-0101, "
    "email avery.example@example.com, patient since 2025-10-16.",
    "Insurance: Delta Dental (member ID DD1048275; eligibility unverified).",
    "Upcoming appointments: #41 2026-11-24 10:00 with Dr. Chen (cleaning).",
    "Past visits: 3 completed, last filling on 2026-05-30 with Dr. Chen. Use get_my_history for the full list.",
    "Greet them by first name. Do not ask for details that are already on file.",
])
NEW_PATIENT_CONTEXT = NEW_PATIENT_NOTE


def check_case(case: dict, proposal: dict | None, merged: bool = False) -> dict:
    """Grade one first action. Returns {tool_ok, args_ok, ok, why}."""
    if not proposal:
        return {"tool_ok": False, "args_ok": False, "ok": False, "why": "no parsable action"}
    action = proposal.get("action")
    arg = proposal.get("argument") or {}
    expected = list(case["expected"])
    if merged:   # the three slot tools are one tool in the merged variant
        expected = ["find_openings" if a in SLOT_TOOLS else a for a in expected]
    tool_ok = action in expected
    args_ok = True
    why = "" if tool_ok else f"used {action}, expected {'/'.join(dict.fromkeys(expected))}"
    looks_up_slots = action in (*SLOT_TOOLS, "find_openings")
    if tool_ok and looks_up_slots:
        date_arg = arg.get("date")
        if case["dates"]:
            if date_arg not in case["dates"]:
                args_ok, why = False, f"looked up {date_arg}, patient named {case['dates'][0]}"
        elif merged and date_arg and case["group"] in ("no_date",):
            args_ok, why = False, f"invented a date {date_arg} for a no-date request"
        if args_ok and case["time"]:
            if str(arg.get("time", ""))[:5] != case["time"]:
                args_ok, why = False, f"time {arg.get('time')}, patient asked {case['time']}"
    return {"tool_ok": tool_ok, "args_ok": args_ok, "ok": tool_ok and args_ok, "why": why}
