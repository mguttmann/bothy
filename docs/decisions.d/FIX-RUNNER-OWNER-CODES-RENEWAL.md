# FIX-RUNNER-OWNER-CODES-RENEWAL New owner codes before the list of a run is used up

A run in background mode had 20 owner codes (FIX-RUNNER-TRUSTED-OWNER-FOLLOWUPS). It lasts as long
as the background work of its session, often many hours, and the person who triggered it writes
meanwhile. Normative text: 09 18.5 "New owner codes" (addendum of 2026-12-27). The threat model
of FIX-RUNNER-TRUSTED-OWNER-FOLLOWUPS holds unchanged.

## Evidence

- Eight runs logged `followup_owner_codes_used_up`; the largest needed 51 codes. From the 21st
  follow-up on the lead-in had no code, and the model rightly took none of them as an approval.
- Reproduced with Fake-Claude: the 21st follow-up of
  `test_every_follow_up_of_a_long_run_carries_a_valid_code` had no valid code.

## Rulings

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-RUNNER-OWNER-CODES-RENEWAL-1 | 2026-12-27 | A marked line can add 20 new codes to the list of the run by their digests. The model counts them only when that line's own code is valid. | The trust goes from the first message over each valid code to the next list; nobody else can write a line with a valid code that the runner does not stop. A longer first list would only move the limit and lengthen the first message of every run. |
| D-FIX-RUNNER-OWNER-CODES-RENEWAL-2 | 2026-12-27 | The new digests stand in the lead-in, between the code and the colon: `owner code <code>, new codes <digests>:`. The owner check says that nothing after that colon adds a code. | A paragraph after the lead-in could be imitated by a text that starts with the same words in a line without new codes. In a line without them the colon follows the code directly, so a quoted list always stands after it. |
| D-FIX-RUNNER-OWNER-CODES-RENEWAL-3 | 2026-12-27 | New codes are named from the line that leaves fewer than 10 unused ones, and every marked line repeats the same ones until the session took such a line. Only then are they used, after the rest of the old ones. | A line can be refused, dropped or not written, and then the model never saw its list. Ten follow-ups are enough for most runs, so their lines do not change. |
| D-FIX-RUNNER-OWNER-CODES-RENEWAL-4 | 2026-12-27 | When the old codes are used up before any of these lines was taken, the new ones are used if at least one of the lines was written; else the follow-up gets no code, with the log as before. | During one long tool call the session takes no line, and then all in their order, so it reads the list first. If it took none of these lines, a follow-up without a code would count for no more. |
| D-FIX-RUNNER-OWNER-CODES-RENEWAL-5 | 2026-12-27 | Unchanged: codes that are only listed so far are in no file, the turn record names a code from right before its line is written, an adopting runner has no codes, and a team member's input gets neither a code nor new ones. | The digests are part of the marked line's text, so the existing comparison stops a session that took a written code under another list. |

Evidence for the rulings: `tests/unit/test_ownercode.py` (section "new codes before the list runs
out") and `tests/scenarios/test_bg_owner_codes.py` (section "more follow-ups than the first list
has codes").

What stays open: whether a model follows the new sentence of the owner check was not run against a
real model. A run that started before the update keeps its rule and its 20 codes. After ten marked lines in
a row that could not be written, the rest of the run has no code. After a restart of the runner
the follow-ups of an adopted run still carry none. Until the owner's line comes, an adopting
runner cannot judge a forged line under a marked `uuid` (open minor of
FIX-RUNNER-TRUSTED-OWNER-FOLLOWUPS), and such a line could now also add codes.
