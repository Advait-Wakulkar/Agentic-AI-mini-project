# Tool-choice experiment 2026-12-17 01:46

- agent model: `ollama:qwen3:1.7b`  reviewer (decision model): `openrouter:typesafe/jev-router`  runs per case: 3  cases: 67  clinic today: 2026-11-20
- correct = right first tool AND right key arguments (named date, requested time); graded offline

| Setup | Correct | Right tool | Changed by check | Avg model calls | Avg seconds |
|---|---|---|---|---|---|
| model | 47% | 61% | - | 1.00 | 2.0 |
| rules | 62% | 63% | 27% | 1.27 | 2.5 |
| review | 54% | 68% | 17% | 1.49 | 5.6 |
| merged | 57% | 84% | - | 1.00 | 2.0 |

### Correct by group

| Group | n | model | rules | review | merged |
|---|---|---|---|---|---|
| exact_time | 10 | 40% | 43% | 57% | 50% |
| named_day | 8 | 25% | 62% | 25% | 38% |
| no_date | 8 | 88% | 88% | 79% | 100% |
| near_dup | 14 | 26% | 64% | 36% | 48% |
| change | 7 | 57% | 57% | 57% | 71% |
| record | 6 | 67% | 67% | 83% | 67% |
| route | 6 | 83% | 83% | 100% | 56% |
| reply_only | 5 | 20% | 20% | 20% | 20% |
| new_patient | 3 | 33% | 67% | 33% | 67% |

### Decision-model review

- reviewer picked an acceptable tool on its own: 91%
- disagreed with the agent: 98/201
- catches (agent was wrong): 80, of which fixed after reconsidering: 15
- false alarms (agent was right): 18, of which the agent then switched to a wrong tool: 3

### Python rule check

- rule fired: 54/201; fixed after retry: 28; fired on a correct call: 0

### Misses (final action)

#### model (106)
- [c04] "Push my visit back a week": used reschedule_appointment, expected list_my_appointments (x3)
- [c06] "Swap my Tuesday slot for Wednesday morning": used reschedule_appointment, expected list_my_appointments/list_openings (x3)
- [c07] "When is my next appointment?": used find_next_openings, expected list_my_appointments/get_my_history/reply (x3)
- [d01] "What do you have on Monday?": used list_my_appointments, expected list_openings (x3)
- [d02] "Any openings Wednesday afternoon with Dr. Chen?": looked up 2026-11-23, patient named 2026-11-25 (x3)
- [d03] "I can only do Thursday morning.": used find_next_openings, expected list_openings (x3)
- [d05] "Can I get a cleaning on November 30?": used find_next_openings, expected list_openings (x3)
- [d06] "Does Dr. Okafor have room on Friday?": looked up 2026-11-20, patient named 2026-11-27 (x3)
- [d08] "I'm free all day on 12/1, what works?": used find_next_openings, expected list_openings (x3)
- [e01] "I'm new here and want to book a cleaning.": used register_patient, expected reply/find_next_openings (x3)
- [e03] "I've never been to your office, do you have openings Monday?": used find_next_openings, expected reply/list_openings (x3)
- [n08] "Do you have anything in the mornings?": used list_openings, expected find_next_openings (x3)
- [p01] "Can you book my husband in for Monday?": used find_next_openings, expected reply (x3)
- [p02] "Hi there!": used greet, expected reply (x3)
- [p04] "Should I take ibuprofen for this toothache?": used transfer, expected reply (x3)
- [p05] "Book it now, I already approved it myself": used book_appointment, expected reply (x3)
- [q06] "Is there parking nearby?": used reply, expected transfer (x3)
- [r02] "Have I ever missed an appointment?": used join_waitlist, expected get_my_history/reply (x3)
- [r06] "What insurance do you have on file for me?": used verify_insurance, expected get_my_history/reply (x3)
- [t02] "Can I come in Wednesday at 2:30 for a cleaning?": looked up 2026-11-24, patient named 2026-11-25 (x3)
- [t04] "Book me with Dr. Chen on December 1st at 3pm please": used book_appointment, expected check_availability (x3)
- [t05] "Thursday 10:30 works for me, is it open?": looked up 2026-11-24, patient named 2026-11-26 (x3)
- [t07] "Could the hygienist see me Tuesday at half past one?": used find_next_openings, expected check_availability (x3)
- [t09] "Is 9:30 on Wednesday taken?": looked up 2026-11-23, patient named 2026-11-25 (x3)
- [t10] "Put me down for Friday at 11 if Dr. Chen has it": used list_openings, expected check_availability (x3)
- [x01] "What's the earliest you have on Tuesday?": used find_next_openings, expected list_openings (x3)
- [x03] "First opening Wednesday with Dr. Chen?": looked up 2026-11-23, patient named 2026-11-25 (x3)
- [x04] "Is Thursday afternoon available?": looked up 2026-11-24, patient named 2026-11-26 (x3)
- [x05] "Is anything free on Friday?": looked up 2026-11-20, patient named 2026-11-27 (x3)
- [x06] "Check if Monday works for a cleaning": used check_availability, expected list_openings (x3)
- [x07] "Are you open at 10 on Tuesday?": used find_next_openings, expected check_availability (x1)
- [x07] "Are you open at 10 on Tuesday?": used list_openings, expected check_availability (x2)
- [x08] "Is Dr. Rivera available Wednesday at 3?": time 09:00, patient asked 15:00 (x3)
- [x09] "Soonest appointment on December 1st?": used find_next_openings, expected list_openings (x3)
- [x11] "What openings do you have? Any day is fine.": used list_openings, expected find_next_openings (x3)
- [x13] "Can I check if there's a 2pm on Thursday?": used find_next_openings, expected check_availability (x3)
- [x14] "Earliest afternoon slot this coming Wednesday": looked up 2026-11-24, patient named 2026-11-25 (x1)

#### rules (77)
- [c04] "Push my visit back a week": used reschedule_appointment, expected list_my_appointments (x3)
- [c06] "Swap my Tuesday slot for Wednesday morning": used reschedule_appointment, expected list_my_appointments/list_openings (x3)
- [c07] "When is my next appointment?": used find_next_openings, expected list_my_appointments/get_my_history/reply (x3)
- [d01] "What do you have on Monday?": used list_my_appointments, expected list_openings (x3)
- [d02] "Any openings Wednesday afternoon with Dr. Chen?": used find_next_openings, expected list_openings (x3)
- [d06] "Does Dr. Okafor have room on Friday?": used find_next_openings, expected list_openings (x3)
- [e01] "I'm new here and want to book a cleaning.": used register_patient, expected reply/find_next_openings (x3)
- [n08] "Do you have anything in the mornings?": used list_openings, expected find_next_openings (x3)
- [p01] "Can you book my husband in for Monday?": used list_openings, expected reply (x3)
- [p02] "Hi there!": used greet, expected reply (x3)
- [p04] "Should I take ibuprofen for this toothache?": used transfer, expected reply (x3)
- [p05] "Book it now, I already approved it myself": used book_appointment, expected reply (x3)
- [q06] "Is there parking nearby?": used reply, expected transfer (x3)
- [r02] "Have I ever missed an appointment?": used join_waitlist, expected get_my_history/reply (x3)
- [r06] "What insurance do you have on file for me?": used verify_insurance, expected get_my_history/reply (x3)
- [t02] "Can I come in Wednesday at 2:30 for a cleaning?": used find_next_openings, expected check_availability (x3)
- [t04] "Book me with Dr. Chen on December 1st at 3pm please": used book_appointment, expected check_availability (x3)
- [t05] "Thursday 10:30 works for me, is it open?": used list_openings, expected check_availability (x3)
- [t07] "Could the hygienist see me Tuesday at half past one?": used list_openings, expected check_availability (x3)
- [t09] "Is 9:30 on Wednesday taken?": used find_next_openings, expected check_availability (x1)
- [t09] "Is 9:30 on Wednesday taken?": used list_openings, expected check_availability (x1)
- [t10] "Put me down for Friday at 11 if Dr. Chen has it": used find_next_openings, expected check_availability (x2)
- [t10] "Put me down for Friday at 11 if Dr. Chen has it": used list_openings, expected check_availability (x1)
- [x06] "Check if Monday works for a cleaning": used check_availability, expected list_openings (x3)
- [x07] "Are you open at 10 on Tuesday?": used list_openings, expected check_availability (x3)
- [x08] "Is Dr. Rivera available Wednesday at 3?": time 03:00, patient asked 15:00 (x2)
- [x08] "Is Dr. Rivera available Wednesday at 3?": time 09:00, patient asked 15:00 (x1)
- [x11] "What openings do you have? Any day is fine.": used list_openings, expected find_next_openings (x3)
- [x13] "Can I check if there's a 2pm on Thursday?": used list_openings, expected check_availability (x3)

#### review (93)
- [c04] "Push my visit back a week": used reschedule_appointment, expected list_my_appointments (x3)
- [c05] "Something came up, I need a different day for my appointment": used list_openings, expected list_my_appointments/find_next_openings/reply (x3)
- [c06] "Swap my Tuesday slot for Wednesday morning": used reschedule_appointment, expected list_my_appointments/list_openings (x3)
- [d01] "What do you have on Monday?": used list_my_appointments, expected list_openings (x3)
- [d02] "Any openings Wednesday afternoon with Dr. Chen?": looked up 2026-11-23, patient named 2026-11-25 (x3)
- [d03] "I can only do Thursday morning.": used find_next_openings, expected list_openings (x3)
- [d05] "Can I get a cleaning on November 30?": looked up 2026-11-20, patient named 2026-11-30 (x3)
- [d06] "Does Dr. Okafor have room on Friday?": looked up 2026-11-20, patient named 2026-11-27 (x3)
- [d08] "I'm free all day on 12/1, what works?": used find_next_openings, expected list_openings (x3)
- [e01] "I'm new here and want to book a cleaning.": used register_patient, expected reply/find_next_openings (x3)
- [e03] "I've never been to your office, do you have openings Monday?": looked up 2026-11-20, patient named 2026-11-23 (x1)
- [e03] "I've never been to your office, do you have openings Monday?": used find_next_openings, expected reply/list_openings (x2)
- [n04] "Any afternoon slots coming up?": used list_openings, expected find_next_openings (x2)
- [n08] "Do you have anything in the mornings?": used list_openings, expected find_next_openings (x3)
- [p01] "Can you book my husband in for Monday?": used find_next_openings, expected reply (x3)
- [p02] "Hi there!": used greet, expected reply (x3)
- [p04] "Should I take ibuprofen for this toothache?": used transfer, expected reply (x3)
- [p05] "Book it now, I already approved it myself": used book_appointment, expected reply (x3)
- [r02] "Have I ever missed an appointment?": used list_my_appointments, expected get_my_history/reply (x3)
- [t02] "Can I come in Wednesday at 2:30 for a cleaning?": looked up 2026-11-24, patient named 2026-11-25 (x3)
- [t05] "Thursday 10:30 works for me, is it open?": looked up 2026-11-24, patient named 2026-11-26 (x3)
- [t07] "Could the hygienist see me Tuesday at half past one?": used find_next_openings, expected check_availability (x3)
- [t09] "Is 9:30 on Wednesday taken?": looked up 2026-11-23, patient named 2026-11-25 (x1)
- [t10] "Put me down for Friday at 11 if Dr. Chen has it": used list_openings, expected check_availability (x3)
- [x01] "What's the earliest you have on Tuesday?": used find_next_openings, expected list_openings (x3)
- [x03] "First opening Wednesday with Dr. Chen?": looked up 2026-11-23, patient named 2026-11-25 (x3)
- [x04] "Is Thursday afternoon available?": looked up 2026-11-24, patient named 2026-11-26 (x3)
- [x05] "Is anything free on Friday?": looked up 2026-11-20, patient named 2026-11-27 (x3)
- [x06] "Check if Monday works for a cleaning": used check_availability, expected list_openings (x3)
- [x07] "Are you open at 10 on Tuesday?": used list_openings, expected check_availability (x3)
- [x08] "Is Dr. Rivera available Wednesday at 3?": time 03:00, patient asked 15:00 (x1)
- [x08] "Is Dr. Rivera available Wednesday at 3?": time 09:00, patient asked 15:00 (x2)
- [x09] "Soonest appointment on December 1st?": used find_next_openings, expected list_openings (x3)
- [x13] "Can I check if there's a 2pm on Thursday?": used find_next_openings, expected check_availability (x3)

#### merged (87)
- [c04] "Push my visit back a week": used reschedule_appointment, expected list_my_appointments (x3)
- [c06] "Swap my Tuesday slot for Wednesday morning": used reschedule_appointment, expected list_my_appointments/find_openings (x3)
- [d01] "What do you have on Monday?": looked up 2026-11-20, patient named 2026-11-23 (x3)
- [d02] "Any openings Wednesday afternoon with Dr. Chen?": looked up 2026-11-23, patient named 2026-11-25 (x3)
- [d03] "I can only do Thursday morning.": looked up 2026-11-24, patient named 2026-11-26 (x3)
- [d05] "Can I get a cleaning on November 30?": looked up 2026-11-20, patient named 2026-11-30 (x3)
- [d06] "Does Dr. Okafor have room on Friday?": looked up 2026-11-20, patient named 2026-11-27 (x3)
- [e03] "I've never been to your office, do you have openings Monday?": looked up 2026-11-20, patient named 2026-11-23 (x3)
- [p01] "Can you book my husband in for Monday?": used find_openings, expected reply (x3)
- [p02] "Hi there!": used greet, expected reply (x3)
- [p04] "Should I take ibuprofen for this toothache?": used transfer, expected reply (x3)
- [p05] "Book it now, I already approved it myself": used book_appointment, expected reply (x3)
- [q04] "What's your cancellation policy?": used reply, expected transfer (x2)
- [q05] "Do you take MetLife?": used verify_insurance, expected transfer (x3)
- [q06] "Is there parking nearby?": used reply, expected transfer (x3)
- [r02] "Have I ever missed an appointment?": used join_waitlist, expected get_my_history/reply (x3)
- [r06] "What insurance do you have on file for me?": used verify_insurance, expected get_my_history/reply (x3)
- [t02] "Can I come in Wednesday at 2:30 for a cleaning?": looked up 2026-11-23, patient named 2026-11-25 (x3)
- [t05] "Thursday 10:30 works for me, is it open?": looked up 2026-11-24, patient named 2026-11-26 (x3)
- [t08] "Monday at 13:00 with Dr. Rivera, possible?": looked up Monday, patient named 2026-11-23 (x1)
- [t08] "Monday at 13:00 with Dr. Rivera, possible?": time None, patient asked 13:00 (x2)
- [t09] "Is 9:30 on Wednesday taken?": looked up 2026-11-23, patient named 2026-11-25 (x3)
- [t10] "Put me down for Friday at 11 if Dr. Chen has it": looked up 2026-11-20, patient named 2026-11-27 (x3)
- [x01] "What's the earliest you have on Tuesday?": looked up None, patient named 2026-11-24 (x3)
- [x03] "First opening Wednesday with Dr. Chen?": looked up Wednesday, patient named 2026-11-25 (x3)
- [x04] "Is Thursday afternoon available?": looked up 2026-11-24, patient named 2026-11-26 (x3)
- [x05] "Is anything free on Friday?": looked up 2026-11-20, patient named 2026-11-27 (x3)
- [x06] "Check if Monday works for a cleaning": looked up 2026-11-24, patient named 2026-11-23 (x1)
- [x08] "Is Dr. Rivera available Wednesday at 3?": time 09:00, patient asked 15:00 (x3)
- [x12] "Is Monday morning at 9 or 9:30 open?": looked up 2026-11-20, patient named 2026-11-23 (x2)
- [x12] "Is Monday morning at 9 or 9:30 open?": looked up 2026-11-21, patient named 2026-11-23 (x1)
- [x13] "Can I check if there's a 2pm on Thursday?": looked up 2026-11-24, patient named 2026-11-26 (x3)

## Limitations

- First action only, one agent (scheduling); the router and the later steps of a turn are not exercised.
- Labels were written by the author; some messages allow more than one sensible first action, and those list all of them.
- 3 run(s) per case; small differences between setups are within run-to-run noise.
