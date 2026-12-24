# FIX-hermes-lost-turn-notice A chat turn lost in a crash no longer pauses the thread

`hermes-compat` of adapter commit `03187cedf` against Hermes main `ff37ad399d` (2026-12-22) failed
one scenario, the paused session of `tests/fake_hermes/test_paused_session.py`: the first message
after a crash got the model's answer instead of the pause notice. The same scenario fails against
the release `v1.0.8` in the pin workflow's run of 2026-12-21; against `v1.0.7` it passes.

Cause: an intended change upstream (pull request 172999, merge `91dbbc2087`, first commit
`49d79e09b0`, final form `016ae109eb` and `c46d33ad22`; in `v1.0.8`). A person's message of a
messaging platform whose turn was lost when Hermes died settles as `interrupted`
(`gateway/session_unattended_unknown.py`, `is_chat_message`, `settle_unattended_unknown`), is never
run again, and its chat gets `LOST_CHAT_TURN_NOTICE` once; the queue goes on. The pause notice in
`gateway/session_ingress.py` stays for desktop, terminal and API turns and other pauses.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-HLTN-1 | 2026-12-22 | The adapter's runtime code stays. The scenario, renamed `test_lost_turn_never_silences_the_thread`, tells the two behaviours apart by the notice's constant in the installed Hermes: with it, a message written while Hermes was down and every later one get their own answer, the notice is in the thread exactly once, nothing says paused, the lost turn's model request is not repeated, and a typed `/discard` gets Hermes' own reply; without it, the pause is tested as before. | Against `ff37ad399d` the notice reaches `send` with the thread and no run and is posted as a message without a run (17.9). The pause handling (D-FIX-HSC-1 to 3) stays necessary for `v1.0.7`, which installations run, and for Hermes' other pauses. |
| D-FIX-HLTN-2 | 2026-12-22 | Current state: replaced by D-HERMES-PIN-064c0c9df2d1-1 (2026-12-24). The stubs of `MessageEvent.__init__` (`_goal_round`, already in `v1.0.7`) and `save_config` (`edit_base`) stay until the pin moves. | Both parameters have defaults and the adapter passes neither. The stub test compares with the pin exactly, and a stub with `edit_base` makes `hermes-compat` report `v1.0.7` as broken (run on 2026-12-22), the release installations still run and may roll back to. |

Open minors, both traced in the code and not reproduced: while the adapter runs its own `/new`,
`/resume` or `/stop` in the thread, `send` drops every text, so a notice in that window is lost
(the Hermes transcript keeps it). And a notice that arrives while a run of the thread is already open is posted as a message
of that run instead of without a run. In three runs with a message waiting during the restart
Hermes sent the notice first; the test accepts both.
