# CA-RESULT-SETTLED Cloud agents: when a result counts as handed over

Rulings on the record of the hand-over ([28-cloud-agents.md](../spec/28-cloud-agents.md) sections 19.2 and
19.6). They replace "settled only when that very run completed" of D-CA-08-6 ([CA-08.md](CA-08.md)) for
results that were read and answered.

A run of several hours read six reports and answered the owner, then the runner restarted. The run ended
without `completed`, so all six counted as not handed over and were posted at once.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-CA-RS-1 | 2026-12-30 | A result that the session read is settled when an answer of the run reaches the thread afterwards. | The session worked with it and the owner has the answer. The end of the run says nothing about that. |
| D-CA-RS-2 | 2026-12-30 | A line that was taken without a reading is settled only by a completed run, as before. | An answer such as "I will read it next" is no hand-over, and a second message is better than a lost result. |
| D-CA-RS-3 | 2026-12-30 | A result read in a turn that failed is settled by the answer of a later turn of the same run. | The session still holds what it read. |
| D-CA-RS-4 | 2026-12-30 | A reading by a subagent alone settles nothing early. | A turn can end before a background subagent has reported. |
| D-CA-RS-5 | 2026-12-30 | The record keeps its form: a mark that is `taken` with an empty `line` was read, one with a `line` was told. | A new member would make an earlier version take the whole file for broken and post everything again. |

Marks that an earlier version wrote with a `line` do not say whether the result was read. They count as
told, so they are settled as before.
