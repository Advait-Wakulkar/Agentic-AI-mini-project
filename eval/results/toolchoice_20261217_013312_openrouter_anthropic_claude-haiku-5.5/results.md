# Tool-choice experiment 2026-12-17 01:33

- agent model: `openrouter:anthropic/claude-haiku-5.5`  reviewer (decision model): `openrouter:typesafe/jev-router`  runs per case: 5  cases: 67  clinic today: 2026-11-20
- correct = right first tool AND right key arguments (named date, requested time); graded offline

| Setup | Correct | Right tool | Changed by check | Avg model calls | Avg seconds |
|---|---|---|---|---|---|
| model | 99% | 99% | - | 1.00 | 1.0 |
| rules | 98% | 98% | 0% | 1.00 | 0.9 |
| review | 97% | 97% | 10% | 1.18 | 4.0 |
| merged | 99% | 99% | - | 1.00 | 0.9 |

### Correct by group

| Group | n | model | rules | review | merged |
|---|---|---|---|---|---|
| exact_time | 10 | 100% | 98% | 96% | 100% |
| named_day | 8 | 100% | 100% | 90% | 100% |
| no_date | 8 | 100% | 100% | 100% | 100% |
| near_dup | 14 | 93% | 93% | 93% | 97% |
| change | 7 | 100% | 100% | 100% | 100% |
| record | 6 | 100% | 100% | 100% | 100% |
| route | 6 | 100% | 100% | 100% | 100% |
| reply_only | 5 | 100% | 100% | 100% | 100% |
| new_patient | 3 | 100% | 100% | 100% | 100% |

### Decision-model review

- reviewer picked an acceptable tool on its own: 91%
- disagreed with the agent: 60/335
- catches (agent was wrong): 5, of which fixed after reconsidering: 5
- false alarms (agent was right): 55, of which the agent then switched to a wrong tool: 11

### Python rule check

- rule fired: 0/335; fixed after retry: 0; fired on a correct call: 0

### Misses (final action)

#### model (5)
- [x07] "Are you open at 10 on Tuesday?": used reply, expected check_availability (x3)
- [x07] "Are you open at 10 on Tuesday?": used transfer, expected check_availability (x2)

#### rules (6)
- [t10] "Put me down for Friday at 11 if Dr. Chen has it": used None, expected check_availability (x1)
- [x07] "Are you open at 10 on Tuesday?": used transfer, expected check_availability (x5)

#### review (11)
- [d06] "Does Dr. Okafor have room on Friday?": used reply, expected list_openings (x4)
- [t10] "Put me down for Friday at 11 if Dr. Chen has it": used list_openings, expected check_availability (x2)
- [x10] "Check availability for me sometime next week": used reply, expected find_next_openings/list_openings (x5)

#### merged (2)
- [x07] "Are you open at 10 on Tuesday?": used transfer, expected find_openings (x2)

## Limitations

- First action only, one agent (scheduling); the router and the later steps of a turn are not exercised.
- Labels were written by the author; some messages allow more than one sensible first action, and those list all of them.
- 5 run(s) per case; small differences between setups are within run-to-run noise.
