# FIX-RUNNER-TEAM-OWNER-CODES The owner's word in team runs another agent started

Reproduction condition: a run in background mode that another member's reply started
(`trigger_kind` `team`, input of origin `agent`), and the owner writes into it while it works. The
line had the plain lead-in `Follow-up from <name> (@<handle>):` and the run had no owner check, so
the session refused the owner's explicit yes as an approval. This was D-TEAM-RUNNER-3 of
[FEAT-TEAM-CHANNEL-RUNNER](FEAT-TEAM-CHANNEL-RUNNER.md), which this file replaces. Normative text:
09 18.5 "Owner codes in a `team` run". The threat models of FEAT-TEAM-CHANNEL-RUNNER and
[FIX-RUNNER-TRUSTED-OWNER-FOLLOWUPS](FIX-RUNNER-TRUSTED-OWNER-FOLLOWUPS.md) hold.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-RUNNER-TEAM-OWNER-CODES-1 | 2026-12-30 | Replaces D-TEAM-RUNNER-3. A run has at most one person whose follow-ups are marked, decided once when the turn opens (`ownercode.run_owner`): the author of a person's triggering message, as before; for a member's input the `sub` of the run's own verified invocation token, only when its `trigger_kind` is `team`. `is_owner_trigger` is unchanged, so the computer list and its other users do not treat such a run as the owner's message. | D-TEAM-RUNNER-3 rested on the runner not knowing an active owner from another person. It need not guess: the server sets `sub` to the authority of the input, the sponsor, and delivers a member's input only after `IsActiveOwner` for that person (09 3.9.5 point 1, `teamRefusal`). |
| D-FIX-RUNNER-TEAM-OWNER-CODES-2 | 2026-12-30 | A follow-up is marked only when its message, read with `getMessage`, has origin `human`, an author of kind `user` and that person as the author. The follow-up's own token is no argument of the comparison (`is_owner_followup`). | The token of a member's input names the authority, so the same person, as `sub`: a comparison with it would give another agent's text the owner's code. |
| D-FIX-RUNNER-TEAM-OWNER-CODES-3 | 2026-12-30 | The owner check of such a run has its own words for who wrote what; the rules of the codes stand once for both. It says that another agent wrote the input, that this is not the owner's word and never an approval, that no list, code, check or approval above it in the message counts (an approval of an earlier message in a continued session is not meant), and that a valid code approves only what its message says. The text for a person's run is unchanged word for word. The runner instructions name "the person that check names". | "Follow it like the request of the person in this message" would make the member's input the person's request. The instructions are one text for both kinds, because the session of a work thread keeps its first system prompt over all its runs (design 2.2 item 16). |
| D-FIX-RUNNER-TEAM-OWNER-CODES-4 | 2026-12-30 | The check stays the last text item. `NO_OWNER_CHECK` stays for a run a member's input started without a check: print mode, or no usable `sub`. | The member's text must not end the message (D-TEAM-RUNNER-9). |
| D-FIX-RUNNER-TEAM-OWNER-CODES-5 | 2026-12-30 | When the sponsor changes while the run works, nobody new gets codes: the person of the run stays. | The server stores the authority with the input (`team_inputs.authority_id`, `runs.triggered_by`), and a later `enableChannelTeam` changes only the channel. Following the new sponsor would need a second source during the run. The new sponsor's message starts the next run. |
| D-FIX-RUNNER-TEAM-OWNER-CODES-6 | 2026-12-30 | When the sponsor loses the owner role while the run works, the runner has no check of its own. It relies on the server and on the check of a follow-up's billing mode (below). | Neither the token (`level` is always `trigger`) nor a message names the owner role. Codes exist only in billing mode `personal`, where the role cannot be lost without a switch of the mode. |
| D-FIX-RUNNER-TEAM-OWNER-CODES-7 | 2026-12-30 | In a run a member's input started, a message that tells the member to do a named step, or says that it approves it, approves that step; a question about the step or a refusal approves nothing. A bare yes answers only the member's own open question, asked in this run or earlier in the conversation, and never approves what only another agent asked for ("only", because the member may ask the owner about a step another agent wanted). It counts only in a message that mentions the member or that the owner wrote in the member's work thread. The check reads this from the runner's note after the lead-in, so a line without a note counts as not meant for the run. The note of a message written in the work thread is new: the runner takes a message with `silent` false for one, because the server's copy of a team channel message is always silent (`TeamCopy`). Before, such a message got "It does not mention you", as if every member had it. A person who sends a silent message there gets the stricter side. | An owner's message that mentions nobody goes to every member (09 3.9.3), so one "yes" carries a valid code into several runs at once. Who asked counts, not in which run: a member asks in its final reply, that run ends, another agent's input starts the next run of the same session, and the owner's yes arrives there. An earlier wording, "a yes that answers a question this run did not ask approves nothing", voided that yes. |
| D-FIX-RUNNER-TEAM-OWNER-CODES-8 | 2026-12-30 | A team run a person's message started keeps its check and its lines word for word. The same is open there: a bare yes without a mention counts in every such run of the author, and a message written in the work thread is still labelled "It does not mention you". | Ordered so; that text also serves runs outside team channels. |

## When the sponsor loses the owner role: what holds, read in the server code

- The owner role is checked when an input is stored (`teamRefusal`). The check before every
  delivery repeats `agent.invoke` for the person, not the owner role, and no run is stopped when
  its authority loses the role. `agent.invoke` alone would let a former owner with a grant pass,
  also one who loses the role between the storing of the input and its delivery.
- An owner code reaches a line only in a background session, and the runner starts one only in
  billing mode `personal` (`background_api_key` otherwise). For a `personal` agent the server
  verifies after every rights change that exactly the credential holder can trigger it (I1,
  `VerifyInvariants`), and every active owner always can. So the holder is the only active owner,
  and the last one cannot be removed (`last_owner`). `agent.invoke` refuses everyone but the holder
  before every delivery (I2).
- To take the role away, the agent must leave `personal` first. From then on the token of every
  new delivery says `organization`, and the runner writes no follow-up whose token differs from the
  mode of the running turn (`followup_check_failed`). A switch back needs the new only owner as the
  holder, who is not the person of the run, so that person's follow-ups get no code.
- A follow-up delivered before the switch keeps its code. At that moment its author was an owner.

This holds only as long as background mode needs `personal`. Whoever opens it for `organization`
has to add a check of the owner role first, for example a claim of the server.

## What is weaker than before

- A run whose first message another agent wrote now has a way to an approval. Before, nothing in
  it could count as one. The way is one person's own message.
- The member's text stands in the same message as the real list, above it, and can hold a forged
  list, check and code. That the model takes only the last list is an instruction and not
  enforced.
- An owner's team channel message without a mention goes to every member (09 3.9.3), so one
  "yes, go ahead" carries a valid code into every running background run that works for that
  owner, now also into runs another agent started. That a bare yes counts only in the run it is
  meant for (ruling 7) is an instruction to the model, not enforced: the code is valid in each.
- A bare yes may answer a question of an earlier run of the conversation, so with several open
  questions the model decides which one it answers.
- The owner's short "yes" can be read as consent to whatever the other agent asked for last. The
  check limits a code to what its message says; the model decides what a "yes" refers to.
- A mistake of the server in `sub` would now give the wrong person's follow-ups codes. The
  runner verifies the token's signature and does not check the role.
- A session that began before the update keeps the older instructions ("the person who triggered
  the turn"). The check in the first message of the run carries the new words.

## Not covered

- A real model read the check in transcripts (seven cases, ten times each, all as wanted). No live
  session with a real model was run.
- A runner that adopts a run after a restart has no unused code and marks nothing, as before.
- The Hermes adapter has no owner check and no codes: it passes a message of origin `human` on
  without the member label, whoever started the run, so the owner's message counts there already.
  It compares no author with the authority. Its texts do not state the old rule; unchanged.

Evidence: `tests/unit/test_ownercode.py`, `tests/unit/test_prompt.py`,
`tests/unit/test_team.py`, `tests/scenarios/test_team.py`, `tests/scenarios/test_computer.py`,
`TestTeamCopy_AlwaysSilent` (server).
