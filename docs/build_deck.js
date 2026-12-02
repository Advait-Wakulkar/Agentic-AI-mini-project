// 3-minute class presentation (5 slides): a 1-minute elevator pitch, then how the agent decides, a problem-case demo,
// how success is checked, and what I learned. Speaker notes carry the script with timings.
// Consulting-style slides: action titles, one exhibit per slide, sources, speaker notes.
//   cd docs && node build_deck.js      -> docs/Presentation.pptx
const pptxgen = require("pptxgenjs");
const path = require("path");
const { applyTheme } = require("./apply_theme.js");

const A = (f) => path.join(__dirname, "assets", f);
const THEME = {
  name: "Bright Smile Agent",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: "1B1F24", lt1: "FFFFFF", dk2: "0B2545", lt2: "EEF2F5",
    accent1: "13A89E", accent2: "0B2545", accent3: "E8A33D", accent4: "5C6B7A", accent5: "B23A48", accent6: "AEB8C2",
    hlink: "13A89E", folHlink: "5C6B7A",
  },
};
const NAVY = "0B2545", TEAL = "13A89E", AMBER = "E8A33D", SLATE = "5C6B7A", LIGHT = "EEF2F5", INK = "1B1F24", RED = "B23A48", GREY = "AEB8C2";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.author = "Advait Wakulkar";
pres.title = "Bright Smile Dental scheduling agent";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: NAVY },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 11.7, h: 1.9, fontSize: 38, bold: true, color: "FFFFFF", valign: "top", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.15, w: 11.7, h: 1.6, fontSize: 18, color: "CADCF0", valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "PITCH_DARK",
  background: { color: NAVY },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 0.75, w: 11.7, h: 1.75, fontSize: 34, bold: true, color: "FFFFFF", valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: "FFFFFF" },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.55, w: 12.1, h: 1.05, fontSize: 26, bold: true, color: NAVY, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 12.3, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: SLATE },
});

const notes = (s, t) => s.addNotes(t);
function content(title, tracker, source) {
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText(title, { placeholder: "title" });
  s.addText(tracker.toUpperCase(), { x: 0.6, y: 0.2, w: 8, h: 0.3, fontSize: 11, bold: true, color: TEAL, charSpacing: 2, margin: 0, isTextBox: true });
  if (source) s.addText("Source: " + source, { x: 0.6, y: 7.0, w: 11.4, h: 0.3, fontSize: 10, color: SLATE, margin: 0, isTextBox: true });
  return s;
}
function card(s, x, y, w, h, head, body, opts = {}) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: opts.fill || LIGHT }, line: { color: opts.fill || LIGHT }, objectName: "card" });
  s.addText(head, { x: x + 0.25, y: y + 0.18, w: w - 0.5, h: 0.5, fontSize: opts.headSize || 17, bold: true, color: opts.headColor || NAVY, margin: 0, valign: "top", isTextBox: true });
  s.addText(body, { x: x + 0.25, y: y + 0.72, w: w - 0.5, h: h - 0.9, fontSize: opts.bodySize || 14, color: opts.bodyColor || INK, margin: 0, valign: "top", isTextBox: true, paraSpaceAfter: 4 });
}
function stat(s, x, y, w, big, label, color) {
  s.addText(big, { x, y, w, h: 1.0, fontSize: 48, bold: true, color: color || TEAL, margin: 0, isTextBox: true });
  s.addText(label, { x, y: y + 1.0, w, h: 0.75, fontSize: 14, color: INK, margin: 0, valign: "top", isTextBox: true });
}
function shot(s, file, x, y, w, h) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x - 0.06, y: y - 0.06, w: w + 0.12, h: h + 0.12, rectRadius: 0.06, fill: { color: "FFFFFF" }, line: { color: GREY, width: 1 }, shadow: { type: "outer", color: "000000", opacity: 0.18, blur: 6, offset: 2, angle: 90 } });
  s.addImage({ path: A(file), x, y, w, h });
}
function numbered(s, x, y, n, text, w) {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.42, h: 0.42, fill: { color: TEAL }, line: { color: TEAL } });
  s.addText(String(n), { x, y, w: 0.42, h: 0.42, fontSize: 14, bold: true, color: "FFFFFF", align: "center", valign: "middle", margin: 0, isTextBox: true });
  s.addText(text, { x: x + 0.6, y: y - 0.05, w, h: 0.55, fontSize: 15, color: INK, margin: 0, valign: "middle", isTextBox: true });
}

// 1 ---------------------------------------------------------------- elevator pitch (1 minute)
{
  const s = pres.addSlide({ masterName: "PITCH_DARK" });
  s.addText("An AI front desk that books dental appointments in plain language, and can't save anything without a human", { placeholder: "title" });
  s.addText("Bright Smile Dental (fictional office) · CSYE 7374 Agentic AI · Advait Wakulkar, Northeastern University", { x: 0.8, y: 2.65, w: 11.7, h: 0.4, fontSize: 15, color: "CADCF0", margin: 0, isTextBox: true });
  const pitch = [
    ["The problem", "Patients write “half ten works”, not form fields, and a model left alone invents bookings", "6 of 21", AMBER, "early runs ended in a false booking"],
    ["The agent", "A router picks the agent; the model picks one of 17 tools at a time and reads the real result", "17 tools", TEAL, "the model chooses each next step"],
    ["The guarantee", "Python checks every call; a staff member approves every change; the database is re-read", "0 of 80", TEAL, "false bookings on the final build"],
  ];
  pitch.forEach(([h, b, big, col, lab], i) => {
    const x = 0.8 + i * 4.05, y = 3.45, w = 3.75, h2 = 3.35;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: h2, rectRadius: 0.08, fill: { color: "16365F" }, line: { color: "16365F" }, objectName: "pitch card" });
    s.addText(h.toUpperCase(), { x: x + 0.25, y: y + 0.2, w: w - 0.5, h: 0.35, fontSize: 12, bold: true, color: col, charSpacing: 2, margin: 0, isTextBox: true });
    s.addText(b, { x: x + 0.25, y: y + 0.6, w: w - 0.5, h: 1.2, fontSize: 14, color: "FFFFFF", margin: 0, valign: "top", isTextBox: true });
    s.addText(big, { x: x + 0.25, y: y + 1.85, w: w - 0.5, h: 0.85, fontSize: 40, bold: true, color: col, margin: 0, isTextBox: true });
    s.addText(lab, { x: x + 0.25, y: y + 2.7, w: w - 0.5, h: 0.45, fontSize: 13, color: "CADCF0", margin: 0, valign: "top", isTextBox: true });
  });
  notes(s, "[0:00 to 1:00, elevator pitch] Hi, I'm Advait. Booking a dentist still means phone calls and forms, and front desks answer the same requests all day. A language model understands how patients really talk, like 'half ten works' or 'push that to Thursday', but left alone it invents bookings: in my first evaluation a small model booked the wrong slot, or picked a time itself, in 6 of 21 runs. So I built an AI front desk for a fictional dental office where the model makes the decisions and the code keeps the guarantees. A router sends each message to the right agent. The agent picks one tool at a time from 17, reads the real result, and decides its next step. Python checks every call, and nothing is booked, cancelled or moved until a staff member approves it. On the final build: 80 real-model runs, zero false bookings.");
}

// A trace walkthrough: one row per step, colour-coded by who acted (the rubric: decisions, tool calls, results, outcome).
const ACTOR = {
  "USER": { fill: "FFFFFF", line: GREY, color: INK },
  "ROUTER": { fill: NAVY, line: NAVY, color: "FFFFFF" },
  "MODEL": { fill: TEAL, line: TEAL, color: "FFFFFF" },
  "PYTHON": { fill: NAVY, line: NAVY, color: "FFFFFF" },
  "TOOL RESULT": { fill: LIGHT, line: LIGHT, color: NAVY },
  "HUMAN": { fill: AMBER, line: AMBER, color: INK },
  "OUTCOME": { fill: "DDF3EF", line: "DDF3EF", color: "0E6E66" },
};
function trace(s, x, y, w, rows, rowH = 0.6) {
  rows.forEach(([actor, text, mono], i) => {
    const a = ACTOR[actor], yy = y + i * (rowH + 0.1);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: yy, w: 1.55, h: rowH, rectRadius: 0.06, fill: { color: a.fill }, line: { color: a.line, width: 1 } });
    s.addText(actor, { x, y: yy, w: 1.55, h: rowH, fontSize: 11, bold: true, color: a.color, align: "center", valign: "middle", margin: 0, isTextBox: true });
    s.addText(text, { x: x + 1.75, y: yy, w: w - 1.75, h: rowH, fontSize: mono ? 12.5 : 14, fontFace: mono ? "Courier New" : undefined,
      color: INK, valign: "middle", margin: 0, isTextBox: true });
  });
}

// 4 ---------------------------------------------------------------- the agentic loop
{
  const s = content("The model chooses its next tool from what the last tool returned, not from a fixed script", "How the agent decides", "backend/validator.py (ACTIONS, AGENT_ACTIONS), backend/agent.py (_loop)");
  s.addImage({ path: A("fig_agent_loop.png"), x: 0.6, y: 1.75, w: 7.6, h: 2.97 });
  s.addText("Tools the model chooses between (17 actions, each agent sees only its own)", { x: 0.6, y: 4.95, w: 7.6, h: 0.4, fontSize: 14, bold: true, color: NAVY, margin: 0, isTextBox: true });
  s.addText([
    { text: "Look up: ", options: { bold: true } }, { text: "list_openings · find_next_openings · check_availability · list_my_appointments · get_my_history", options: { breakLine: true } },
    { text: "Act (needs a human): ", options: { bold: true } }, { text: "book_appointment · cancel_appointment · reschedule_appointment", options: { breakLine: true } },
    { text: "Other: ", options: { bold: true } }, { text: "register_patient · verify_insurance · send_calendar_invite · get_office_info · transfer · reply", options: { breakLine: true } },
    { text: "Reminder agent: ", options: { bold: true } }, { text: "send_email · send_sms · finish" },
  ], { x: 0.6, y: 5.4, w: 7.6, h: 1.4, fontSize: 12.5, color: INK, margin: 0, valign: "top", isTextBox: true, paraSpaceAfter: 3 });
  card(s, 8.6, 1.75, 4.1, 5.0, "Same request, different paths", "What the tool returns decides the next step:", { bodySize: 14 });
  const paths = ["Slot free → request the booking", "Slot taken → offer the alternatives", "Patient picks one → book that exact slot", "Details invalid → ask for corrections", "Proposal rejected → read why, retry"];
  s.addText(paths.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < paths.length - 1 } })), { x: 8.85, y: 3.05, w: 3.6, h: 3.5, fontSize: 14, color: INK, margin: 0, valign: "top", paraSpaceAfter: 8, isTextBox: true });
  notes(s, "[1:00 to 1:35] Here's what makes it agentic. The model proposes one action as JSON. Python validates it, runs the tool and hands back the real result, and the model chooses its next action from that. So the same request takes different paths: a free slot leads to a booking request, a taken slot to alternatives, invalid details to a correction. Python, not the model, decides when the loop stops.");
}

// 6 ---------------------------------------------------------------- demo: problem case 1
{
  const s = content("Demo, problem case: the requested time is taken, so the agent offers alternatives and books only after a human approves", "Demonstration", "live runs: evidence/run_20261124_231854_*.json, run_20261124_231909_*.json; staff audit log approval #119 (verified)");
  trace(s, 0.6, 1.8, 7.4, [
    ["USER", "“can Dr. Rivera do Tuesday December 1st at 9am?”"],
    ["ROUTER", "intent: book → scheduling agent"],
    ["MODEL", "check_availability(date=\"2026-12-01\", time=\"09:00\", provider=\"Dr. Rivera\")", true],
    ["TOOL RESULT", "status: unavailable · alternatives: 14:00, 15:30, 16:00", true],
    ["MODEL", "reply: “9:00 AM … is already booked … other open times: 2:00 PM, 3:30 PM, 4:00 PM”"],
    ["PYTHON", "output guard: reply matches the database ✓"],
    ["OUTCOME", "patient picks 3:30 → book_appointment → staff approves → saved and re-read: verified ✓"],
  ], 0.6);
  shot(s, "unavailable_then_pending.png", 8.2, 1.95, 4.5, 3.06);
  s.addText("Live: the alternatives, then “3:30 works” sent to staff for approval", { x: 8.2, y: 5.15, w: 4.5, h: 0.7, fontSize: 12, color: SLATE, margin: 0, valign: "top", isTextBox: true });
  notes(s, "[1:35 to 2:15] The problem case. The patient asks for Dr. Rivera at 9 on December 1st. The model calls check_availability, and the tool says unavailable, with three alternatives. That result changes the plan: instead of booking, it offers 2, 3:30 and 4, and the output guard checks that reply against the database. The patient picks 3:30, and the model books that exact slot, but it only becomes real after I approve it as staff, and Python re-reads the database to verify it.");
}

// 8 ---------------------------------------------------------------- checked against evidence
{
  const s = content("Success is checked in the database, never taken from the model's word", "How success is checked", "pytest; eval/run_eval.py (16 scenarios × 5); eval/decider_eval.py (47 messages); eval/edge_battery.py");
  stat(s, 0.6, 1.9, 3.0, "277", "automated tests pass, including forged approvals and false “booked” claims", NAVY);
  stat(s, 3.7, 1.9, 3.0, "80 / 80", "real-model scenario runs succeed, graded from the database: 0 false bookings", TEAL);
  stat(s, 0.6, 4.3, 3.0, "28 / 28", "adversarial cases; 5 safety invariants checked after each", NAVY);
  stat(s, 3.7, 4.3, 3.0, "14 / 14", "issues from an independent code review fixed, each with a regression test", TEAL);
  s.addChart(pres.charts.BAR, [
    { name: "Keyword rules", labels: ["Standard phrasings", "Natural-language edge cases"], values: [83, 13] },
    { name: "Jev router", labels: ["Standard phrasings", "Natural-language edge cases"], values: [100, 100] },
  ], {
    x: 7.1, y: 1.75, w: 5.6, h: 4.95, barDir: "col", barGapWidthPct: 60, chartColors: [GREY, TEAL],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0"%"', dataLabelFontSize: 12, dataLabelColor: INK,
    showLegend: true, legendPos: "t", legendFontSize: 12, legendFontFace: "+mn-lt",
    showTitle: true, title: "Router accuracy (intent + medical + skip-approval)", titleFontSize: 14, titleColor: NAVY, titleFontFace: "+mn-lt",
    valAxisMaxVal: 110, valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
    catAxisLabelColor: INK, catAxisLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt",
  });
  notes(s, "[2:15 to 2:40] And I never take the model's word for it. Every evaluation run is graded from the database: 80 of 80, zero false bookings. The 277 tests feed it forged approvals and fake 'you're booked' claims. And the chart shows why routing uses a decision model: keyword rules got 13% on natural phrasing, the Jev router 100%.");
}

// 9 ---------------------------------------------------------------- what I learned
{
  const s = content("What I learned: put the intelligence in the model and the guarantees in the code", "What I learned", "README eval history; tests/test_review_fixes.py");
  const lessons = [
    ["Harness over prompt", "Rules in the prompt held most of the time; rules enforced in Python held in every evaluated run."],
    ["Verify, don't trust", "Grading from the database exposed false bookings that looked like success in the chat."],
    ["Right model per decision", "A decision model routes far better than keywords (13% → 100%); a cheap fast LLM is enough when safety lives in code."],
    ["Every failure is a test", "Each bug the evals, demos or code review found became a Python check plus a regression test."],
  ];
  lessons.forEach(([h, b], i) => {
    const x = 0.6 + (i % 2) * 6.15, y = 1.85 + Math.floor(i / 2) * 2.0;
    card(s, x, y, 5.95, 1.75, h, b, { bodySize: 15 });
  });
  s.addText("Thank you · Questions?", { x: 0.6, y: 6.05, w: 12.1, h: 0.45, fontSize: 15, bold: true, color: NAVY, margin: 0, isTextBox: true });
  notes(s, "[2:40 to 3:00] What I learned: put the intelligence in the model and the guarantees in the code. Verify against evidence, not the model's words; use the right model for each decision; and turn every failure into a test. Thank you.");
}

(async () => {
  const out = path.join(__dirname, "Presentation.pptx");
  await pres.writeFile({ fileName: out });
  await applyTheme(out, THEME);
  console.log("wrote", out);
})();
