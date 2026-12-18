# Waitlist agent eval 20261217_021917

- model: `openrouter:anthropic/claude-haiku-5.5`  router: `llm:openrouter:typesafe/jev-router (rules as backup)`  runs per scenario: 5
- graded from the database (waitlist, waitlist_offers, waitlist_jobs, appointments, approvals)

| Scenario | Success | False bookings | Fallbacks | Rejected texts |
|---|---|---|---|---|
| single_candidate | 5/5 | 0 | 0 | 0 |
| longest_waiting | 5/5 | 0 | 0 | 0 |
| urgent_first | 5/5 | 0 | 0 | 0 |
| nobody_fits | 5/5 | 0 | 0 | 0 |
| rebooked_first | 5/5 | 0 | 0 | 0 |
| join_in_chat | 5/5 | 0 | 0 | 0 |
| accept_offer | 5/5 | 0 | 0 | 0 |
| cancel_triggers | 5/5 | 0 | 0 | 0 |
| decline_then_next | 5/5 | 0 | 0 | 0 |
| expiry_then_next | 5/5 | 0 | 0 | 0 |

**Overall: 50/50 succeeded, 0 false bookings.**

## Sample offer texts

- Hi Avery, a 9:00 AM appointment with Dr. Chen on Monday, November 23, 2026 has opened up. This is an offer, not a booking. Reply in this chat to book it, and our staff will approve it. Thanks, Bright Smile Dental
- Hi Avery, a spot opened up with Dr. Chen on Monday, November 23, 2026 at 9:00 AM. Reply in this chat to request it. Our staff will confirm it with you. Bright Smile Dental
- Hi Avery, a spot opened with Dr. Chen on Monday, November 23, 2026 at 9:00 AM. This is an offer, not a booking. Reply in the chat to book it, and our staff will approve it. - Bright Smile Dental
- Hi Avery, a slot opened at Bright Smile Dental: Monday, November 23, 2026 at 9:00 AM with Dr. Chen. This is an offer, not a booking. Reply in the chat to book it, and our staff will approve it. Reply soon, as other patients may also be waiting.
- Hi Avery, Bright Smile Dental has an opening: Monday, Nov 23, 2026 at 9:00 AM with Dr. Chen. Reply in this chat to book it. Our staff will confirm your appointment.
- Hi Blake, a slot has opened at Bright Smile Dental: Monday, Nov 23, 2026 at 9:00 AM with Dr. Chen. This is an offer, not a booking. To book it, reply in this chat and our staff will approve it.

## Limitations

- Scripted staff approver; fixed wording; one freed slot per scenario.
- 5 runs per scenario is a small sample.
