# FIX-CLOUD-RESULT-SPAM Cloud agents: the end of an order is for the agent, never for the chat

Owner report: long messages "Cloud order X ended after its run" pile up in the chat, also for orders that
the agent had long worked with. The owner's words (2026-12-31): results are for the agent and never belong
in the chat, and what is finished should activate the agent.

Two causes. Only an answer of `result` counted as told, so the ends that a long run saw with `list` or
`status` were posted after it. And an open order did not hold a Hermes run, so every order that took longer
than the last turn ended after its run and was posted by design.

Rulings on [28-cloud-agents.md](../spec/28-cloud-agents.md) sections 19.2 and 19.6.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-CLOUD-RESULT-SPAM-1 | 2026-12-31 | Owner decision: no message about an ended cloud order is posted in the chat, also no short one. Replaces the posting of D-CA-21-7 and of D-CA-08-6, D-CA-08-17, D-CA-08-18 and D-CA-TEAM-5, and the use of D-CA-TR-9 to D-CA-TR-11 for cloud orders. | The person wants the work of the agent, not the state of its tools. |
| D-FIX-CLOUD-RESULT-SPAM-2 | 2026-12-31 | An end is told by every answer that shows the order as ended (`list`, `status`, `result`), and settled by the rules that held for `result`. Replaces "read" in D-CA-RS-1 and D-CA-RS-2. | A run that saw the end and answered needs no second word about it. |
| D-FIX-CLOUD-RESULT-SPAM-3 | 2026-12-31 | Owner decision: an open order holds a Hermes run open as background work, and its end starts a turn in this run. Replaces D-CA-21-6 and D-CA-21-8. | The way exists: the hold of 09 17.12 already starts turns for follow-ups. Each end starts at most one turn of a run, so nothing runs in a circle. |
| D-FIX-CLOUD-RESULT-SPAM-4 | 2026-12-31 | Every open order of the thread holds the open Hermes run, not only those the run gave itself. | The runner does the same (19.2), and an order whose run is lost activates the agent again as soon as a next run is there. |
| D-FIX-CLOUD-RESULT-SPAM-5 | 2026-12-31 | What is owed when no run is open goes in one note to the next run that may use the tools, on the side of the input that the adapter writes. | Nothing vanishes without a word when a run fails or a gateway restarts. |
| D-FIX-CLOUD-RESULT-SPAM-6 | 2026-12-31 | The note names the title of an order, which the agent wrote itself, and never a text of the cloud session. | A next run must know what an order was about. The report stays behind the call `result` (R-CA-62). |
| D-FIX-CLOUD-RESULT-SPAM-7 | 2026-12-31 | The answers name the time of the end (`ended 2026-12-31T13:04:05Z`), and the runner reads it from the stream of the session. | The runner sees only these texts. With the time it knows which end was told when an order ended twice. |
| D-FIX-CLOUD-RESULT-SPAM-8 | 2026-12-31 | A silent service holds a Hermes run for 15 minutes, without a setting. | It is the default of the runner. Nobody asked for another value. |
| D-FIX-CLOUD-RESULT-SPAM-9 | 2026-12-31 | The record keeps its form. A post ID without `done` counts as owed; `done` stays settled. | An update tells no old end again and loses none. |
| D-FIX-CLOUD-RESULT-SPAM-10 | 2026-12-31 | `result_of_run_id` of `createMessage` stays in the server and in the outbox of the SDK. | It is a feature of the protocol (CA-TEAM-RESULT), not of cloud orders alone. |
| D-FIX-CLOUD-RESULT-SPAM-11 | 2026-12-31 | A turn of the adapter whose loop Hermes reports as failed (`on_session_end`) settles no end, although the gateway calls it a success. The run still ends `completed`, as in [FIX-hermes-result-turn-end.md](FIX-hermes-result-turn-end.md). | The error text of Hermes is the message of that turn. A run that failed as well would show the same failure a second time in its live box ("The runtime reported an error"), and would cancel its other work. |
| D-FIX-CLOUD-RESULT-SPAM-12 | 2026-12-31 | An end whose turn failed that way starts no second turn of the same run. | The next request would most likely meet the same limit, and each try would post an error text. |
| D-FIX-CLOUD-RESULT-SPAM-13 | 2026-12-31 | A turn that the note started may stay silent (`NO_REPLY`, `[SILENT]`): it posts nothing, and the end is told for good as by an answer. Hermes takes the note for a message of a person and sends a warning in place of the marker. The adapter drops a send of that turn only when all of this holds: Hermes named an empty text as the end of the turn, the send begins with the text of Hermes' own function `gateway.run_turn:_unexpected_silence_reply`, and no follow-up of a person waited for the reply without a message of the run. Where Hermes lacks that function the warning is posted. Place: `handler.py` (`on_answer`, `_unanswered`), `hermes_internals.py` (`is_silence_notice`). | The note says that the person need not hear of the end, so silence is a likely and good answer. An empty end of the turn alone is no safe sign: an error text of a failed request meets it too. The function gives the text in the language of the profile and exists in every tested release (read in the source of `v1.0.0`, `v1.0.6`, `v1.0.8`, `v1.1.0`, `v1.1.1` and `v1.1.2`). Its text is compared at the beginning only because Hermes can put its runtime footer behind it. `reply_expected=False` on the event was refused: Hermes then drops a long answer beside a tool call (found by the review). |
| D-FIX-CLOUD-RESULT-SPAM-14 | 2027-01-01 | A Hermes run waits at its end until the server took its answer (D-ADAPTER-INTERIM-3). When the server never took one, the end of the run settles no end of an order, also when the run is `completed`. | The answer was lost in an outage of the server and the end counted as told, so nobody heard of it. |

## Open

When the run is gone while its order is open (restart of the gateway or the runner, a failed run), the end
starts no new run; the next run of the thread gets the note. The server has a way for it,
`run.wake.recover` (09 5.8.2), without a new right. What is missing in the adapters:

- The SDK closes the entry of a started run after a restart and calls nothing (`Adapter._recover` in
  `sdk/python/src/bothy_sdk/adapter.py`). It would have to ask for the recovery run once the server has
  ended the source run; before that the server answers `run_not_ended`.
- The Hermes adapter refuses a run with the trigger kind `wake` (`HermesHandler.prepare` in
  `plugins/hermes-adapter/src/bothy_hermes_adapter/handler.py`). Such a run has no triggering message, so
  its context and the check of who may use the cloud tools need a rule of their own.
- The runner builds recovery runs with AR-06 (09 18.19.9), which is not built yet.
- A run that a person stopped gets none: the server refuses it with `run_not_failed` and would post a note
  in the thread, so an adapter must not ask for it.
