"""Final project report (2-4 pages) -> docs/Final_Report.pdf

    docs/.venv/bin/python docs/build_final_report.py
"""

from pathlib import Path

from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = Path(__file__).parent
OUT = HERE / "Final_Report.pdf"

AUTHOR = "Advait Wakulkar"
COURSE = "CSYE 7374: Agentic AI, Northeastern University"
REPO = "https://github.com/Advait-Wakulkar/Agentic-AI-mini-project"
TITLE = "Bright Smile Dental: A Scheduling Agent That Refills Cancelled Slots, With Human Approval"

# results of the final build (see eval/results/ and evidence/)
TESTS = "301 / 301"
BOOKING = "80 / 80, 0 false bookings"
EDGE = "28 / 28, 0 invariant failures"
WAITLIST = "50 / 50, 0 false bookings, 0 fallbacks"

body = ParagraphStyle("body", fontName="Times-Roman", fontSize=10.5, leading=13.2, spaceAfter=5)
center = ParagraphStyle("center", parent=body, alignment=TA_CENTER, spaceAfter=1)
title_st = ParagraphStyle("title", parent=center, fontName="Times-Bold", fontSize=14, leading=17, spaceAfter=4)
h1 = ParagraphStyle("h1", parent=body, fontName="Times-Bold", fontSize=12, leading=14, spaceBefore=6, spaceAfter=3,
                    keepWithNext=1)
cap = ParagraphStyle("cap", parent=body, fontName="Times-Italic", spaceBefore=2, spaceAfter=2, keepWithNext=1)
cell = ParagraphStyle("cell", fontName="Times-Roman", fontSize=9.5, leading=11.5)
cellb = ParagraphStyle("cellb", parent=cell, fontName="Times-Bold")
bullet = ParagraphStyle("bullet", parent=body, leftIndent=14, bulletIndent=4, spaceAfter=2)

story = []
P = lambda text, st=body: story.append(Paragraph(text, st))


def bullets(items):
    for it in items:
        story.append(Paragraph(it, bullet, bulletText="•"))
    story.append(Spacer(1, 3))


def table(title, rows, widths):
    data = [[Paragraph(c, cellb) for c in rows[0]]] + [[Paragraph(c, cell) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=[w * inch for w in widths], repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, "black"), ("LINEBELOW", (0, 0), (-1, 0), 0.5, "black"),
        ("LINEBELOW", (0, -1), (-1, -1), 0.8, "black"), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))
    story.append(Paragraph(title, cap))
    story.append(t)
    story.append(Spacer(1, 7))


def page_number(canvas, doc):
    canvas.saveState()
    canvas.setFont("Times-Roman", 9)
    canvas.drawCentredString(LETTER[0] / 2, 0.45 * inch, str(doc.page))
    canvas.restoreState()


# ---------------------------------------------------------------- header
P(TITLE, title_st)
P(f"{AUTHOR} · {COURSE} · Final project report", center)
P(f'Code, sample data and run instructions: <link href="{REPO}"><u>{REPO}</u></link>', center)
story.append(Spacer(1, 8))

# ---------------------------------------------------------------- 1
P("1. What the agent does", h1)
P("The project is a multi-agent front desk for a fictional dental office. Patients write in plain language to book, "
  "cancel or move a visit, ask about their history or insurance, or register as new patients. A router (a small "
  "decision model, with keyword rules as a backup) screens every message for intent, urgency, medical-advice "
  "requests and attempts to skip approval, and hands it to the right agent. Each agent runs a hand-written loop "
  "(no framework): the model proposes one JSON action, Python validates it, the tool runs, and the model reads the "
  "result and decides the next step. Booking, cancelling and rescheduling never happen on the model's word: they "
  "become pending requests that front-desk staff approve or deny, and the harness re-reads the database before the "
  "patient is told anything. All patients and data are fictional.")
P("The final build has <b>four agents plus the router</b>, which coordinate through the shared Postgres database "
  "(Supabase) rather than by calling each other: the <b>scheduling</b> agent (15 tools), the <b>FAQ</b> agent (5), "
  "and two background agents, <b>reminders</b> (3) and the new <b>waitlist</b> agent (2), for 21 distinct actions. "
  "Agents run on Claude Haiku 5.5 through OpenRouter; any provider can be swapped in through one "
  "<font face='Courier'>chat(messages)</font> interface, and a local qwen3:1.7b is used as the weak-model comparison.")

# ---------------------------------------------------------------- 2
P("2. What is new beyond the mini project", h1)
P("<b>(a) A waitlist agent that refills cancelled slots on its own.</b> In the mini project, a cancelled slot simply "
  "became free, and a patient who found no time that suited them was left with nothing. Now the scheduling agent can "
  "put that patient on a waitlist (<font face='Courier'>join_waitlist</font>: dentist, date window, morning or "
  "afternoon). When staff approve a cancellation and the database confirms it, the harness fires a "
  "<i>slot freed</i> event that wakes the background worker at once; the 60-second polling tick remains only as a "
  "backup. The loop is:")
bullets([
    "<b>Python</b> finds the freed future slots and the waiting patients each one fits (dentist, window, part of day), "
    "excluding the person who cancelled, anyone already offered that slot, and anyone already booked that day.",
    "<b>The waitlist agent</b> decides who gets the offer (longest wait first, unless a note reports pain) and writes "
    "the text message, using <font face='Courier'>offer_slot(waitlist_id, message)</font>, or "
    "<font face='Courier'>skip(reason)</font> when the slot should not be offered.",
    "<b>Python checks the text</b>: it must state the right date, time and dentist, and must never say the visit is "
    "booked, reserved, held or confirmed. A rejected or failed proposal falls back to a template offer to the "
    "longest-waiting patient.",
    "<b>The patient</b> accepts in the chat (a normal booking request, so <b>staff still approve</b>), declines with "
    "<font face='Courier'>decline_offer</font>, or does not answer within "
    "<font face='Courier'>WAITLIST_OFFER_HOURS</font> (default 2). A decline or an expiry frees the offer and the "
    "next patient is offered at once. An offer is never a booking.",
])
P("Database constraints back the rules up: one active waitlist entry per patient, one open offer per slot, and never "
  "the same slot offered twice to the same patient. This is the part of the system where the agentic behaviour is "
  "clearest: no one asks the waitlist agent to act; a change in the world triggers it, it chooses among options, "
  "and it keeps going until the slot is filled or no one fits.")
P("<b>(b) A tool-choice experiment.</b> The mini-project poster listed a decision model that checks each tool "
  "choice as future work, motivated by a problem seen in earlier multi-agent work: agents sometimes call the wrong "
  "one of two tools that differ only slightly. Instead of adding it on faith, I measured it. I wrote 67 labelled "
  "patient messages in nine groups (exact time, named day, no date, near-duplicate wordings that pull toward the "
  "wrong one of the three look-alike slot tools, changes, records, routing, reply-only and new patients) and graded "
  "the agent's <i>first</i> action: the right tool <i>and</i> the right date and time arguments. Four setups were "
  "compared on a strong and a weak model: the model alone; plus the existing Python rule check (a named date must be "
  "looked up on that date, with one retry); plus a decision model (Jev) that reviews every tool choice and sends a "
  "rejection to the agent when it disagrees; and a version with the three slot tools merged into one.")

# ---------------------------------------------------------------- 3
P("3. Design and implementation", h1)
P("The design rule from the mini project carries over: <b>the model proposes, Python decides</b>. Every action "
  "passes a validator that checks the tool belongs to the calling agent (least privilege), required arguments and "
  "types, real ids, dates not in the past, and argument rules such as text length. Five safety layers sit around "
  "the model: the validator, an output guard that blocks replies claiming a booking that does not exist, the staff "
  "approval gate, a database re-read after every change, and grounded template fallbacks when the model fails. "
  "The waitlist agent reuses all of them and adds the offer-text check. Each agent sees only its own tools, so the "
  "background waitlist agent cannot book anything, and the chat agent cannot send offers.")
P("Agents do not message each other; they communicate through database state (a blackboard pattern). The scheduling "
  "agent writes a waitlist row; the cancellation approval writes a freed slot; the waitlist agent writes an offer; "
  "the scheduling agent reads that offer into the patient's context the next time they write. This keeps every "
  "hand-off visible in the audit log and survives restarts. New in the final build: three tables "
  "(<font face='Courier'>waitlist</font>, <font face='Courier'>waitlist_offers</font>, "
  "<font face='Courier'>waitlist_jobs</font>), four validated actions, an in-process event for freed slots, "
  "two staff endpoints, and the experiment harness in <font face='Courier'>eval/</font>.")

# ---------------------------------------------------------------- 4
P("4. How it was evaluated", h1)
P("Everything is graded from the database, not from the model's words, and every check runs against a private "
  "schema with the clinic's date pinned to Friday, 20 November 2026 so results are repeatable.")
table("Table 1. Results of the final build (Claude Haiku 5.5 agents, Jev router)", [
    ["Check", "What it covers", "Result"],
    ["Automated tests (pytest)", "Scripted good and bad model behaviour, validator, guards, database; 24 new waitlist "
     "tests (offer, decline, expiry, cancel trigger, worker wakes at once, never offered twice)", TESTS],
    ["Waitlist eval, 10 scenarios × 5", "Real model, real database: who is offered, nobody fits, slot rebooked first, "
     "join in chat, accept → staff approve, cancel triggers, decline → next, expiry → next", WAITLIST],
    ["Booking regression, 16 scenarios × 5", "Mini-project scenarios rerun after the changes", BOOKING],
    ["Adversarial edge battery, 28 cases", "Closed days, injections, skip-approval attempts; 5 database invariants "
     "checked after every case", EDGE],
], [1.65, 3.85, 1.5])
table("Table 2. Tool-choice experiment: correct first tool and key arguments (67 messages)", [
    ["Setup", "Claude Haiku 5.5 (5 runs, 335 calls)", "qwen3:1.7b, local (3 runs, 201 calls)"],
    ["Model alone", "<b>99%</b> · 1.0 s", "47% · 2.0 s"],
    ["+ Python rule check", "98% · rule never fired", "<b>62%</b> · fired 54×, fixed 28, 0 false alarms"],
    ["+ decision model reviews each choice", "97% · 5 catches, 55 false alarms, 11 switched to a wrong tool · 4.0 s",
     "54% · 80 catches, only 15 fixed · 5.6 s"],
    ["Three slot tools merged", "99%", "57% · right tool 84%, but wrong dates"],
], [1.9, 2.55, 2.55])
P("<b>Reading the results.</b> With a strong model, the agent alone is already at 99%; every added check can only "
  "add false alarms and latency, and the decision model added both (55 false alarms, 11 of which talked a correct "
  "agent into a wrong tool, at four times the time). With a weak model, the cheap deterministic rule helped most "
  "(+15 points, no false alarms). The decision model was good at <i>spotting</i> mistakes (91% accurate on its own, "
  "80 catches) but the weak agent fixed only 15 of them when told: detection is not correction. Merging the three "
  "look-alike tools removed most tool confusion (84% right tool) but moved the errors into the date arguments. "
  "These are negative results for the idea on the poster, and they changed the plan: the decision model stays in "
  "the router, where it screens messages, and is not used to second-guess tool calls.")

# ---------------------------------------------------------------- 5
P("5. Problems and reliability issues", h1)
bullets([
    "<b>Ambiguous wording, not tool confusion, caused the strong model's misses.</b> Haiku read "
    "“Are you open at 10 on Tuesday?” as an office-hours question and answered or handed off to the FAQ "
    "agent instead of checking the slot. The merged-tool setup avoided some of these; the honest fix is to ask, which "
    "the agent already does in most other ambiguous cases.",
    "<b>The reviewer can make a right answer wrong.</b> When the decision model disagreed with a correct choice, "
    "the agent sometimes gave in. A second opinion is only useful if it is right more often than the agent; for "
    "Haiku it was not (91% vs 99%).",
    "<b>Grading needs care.</b> One label (a new patient asking to book) first accepted only one first action; "
    "the agent's other reasonable choice was counted as a miss until the label was fixed. Messages that allow more "
    "than one sensible first step now list all of them.",
    "<b>Time-based behaviour is hard to test.</b> The background worker used the real clock, so a test of the "
    "immediate wake-up found no future slot until the clinic date was pinned for the worker as well.",
    "<b>Offer wording is a safety issue.</b> A model writing “your slot is reserved” would tell a patient "
    "they have a visit they do not have. The offer-text check rejects these words; in the 50 evaluation runs no "
    "text was rejected and no fallback was needed, but the check exists because the mini project showed models do "
    "write “confirmed” with nothing saved.",
    "<b>Infrastructure.</b> The free Supabase project paused during testing; every result above was rerun after "
    "it was restored.",
])

# ---------------------------------------------------------------- 6
P("6. What I learned", h1)
bullets([
    "<b>Measure before adding a component.</b> The decision-model reviewer sounded like an obvious safety gain. It "
    "made the strong model slightly worse and four times slower, and helped the weak model less than a ten-line "
    "Python rule.",
    "<b>Deterministic checks give the best return.</b> Cheap rules with no false alarms beat a second model, "
    "especially when they return a precise reason the agent can act on.",
    "<b>Event-driven agents need the same guardrails as chat agents, plus idempotency.</b> Most of the waitlist work "
    "was not the prompt but the edge cases: a slot rebooked before the offer, a declined patient offered again, "
    "two offers for one slot. Database constraints turned these from bugs into impossible states.",
    "<b>Keep the human where the risk is.</b> The waitlist agent acts on its own, but only to send an offer; the "
    "booking still goes through staff approval, so autonomy did not cost safety.",
])

# ---------------------------------------------------------------- 7
P("7. Remaining limitations", h1)
bullets([
    "The waitlist has no screen yet: staff see it through the API, and an offer is stored in the database and "
    "given to the chat agent when the patient next writes, but it is not shown in the patient's Messages panel or "
    "sent as a real SMS.",
    "The slot-freed event is in-process; several server processes would need a database notification "
    "(Postgres LISTEN/NOTIFY) or a queue instead.",
    "The tool-choice experiment grades the first action of one agent with labels I wrote; differences of a point "
    "or two between setups are within run-to-run noise.",
    "Only one strong and one weak model were compared, on fictional data and a fixed calendar; real patients would "
    "write messier messages than the labelled set.",
])
P("Future work follows from the results: improve the weak model with more deterministic rules rather than another "
  "reviewer, show the waitlist in the staff dashboard, and add voice transcription so patients can call in.")


def build():
    doc = SimpleDocTemplate(str(OUT), pagesize=LETTER, leftMargin=0.75 * inch, rightMargin=0.75 * inch,
                            topMargin=0.7 * inch, bottomMargin=0.7 * inch, title=TITLE, author=AUTHOR)
    doc.build(story, onFirstPage=page_number, onLaterPages=page_number)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
