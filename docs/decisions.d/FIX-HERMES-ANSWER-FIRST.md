# FIX-HERMES-ANSWER-FIRST A person who writes during a Hermes turn gets an answer

Owner request of 2026-12-30: Hermes shall always answer when somebody writes to it. Seen in
operation (`busy_input_mode: steer`): a person asked a question while one foreground command waited
for a CI run. Hermes reads a steered text only between two tool calls, so it saw the question after
eight and a half minutes; the model then made its next tool call without a text, and a text would
have been progress in the live box only (D-ADAPTER-INTERIM-1). Normative text: 09 17.3 (row
`send`), 17.5, 17.12 point 5 and 17.14.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-HAF-1 | 2026-12-30 | The text of a person's follow-up goes to Hermes with one note of the adapter behind it (`defaults.FOLLOWUP_NOTE`), after an empty line and in square brackets: answer this message in one to three sentences before the next tool call, then go on unless it says otherwise. It is added where the text enters a turn: `_into_turn` (texts, files, the text in front of a refused prompt) and the follow-up's own turn while the run holds work (17.12 point 5). No note: the text that answers a clarify (it is the tool's result, not a steer) and a team member's request. | The person's words stay unchanged and in front. The note exists only in the text for Hermes: the server's message, and so every client, holds the person's text. Hermes keeps the note in its own session store, because it stores what the model read; no hook could add it for the model alone. A colleague agent's request that got an instant answer would start the acknowledgement loops FIX-TEAM-ACK-LOOP ended. |
| D-HAF-2 | 2026-12-30 | The signal that the model reads a follow-up is Hermes' plugin hook `on_steer_drained`, whose `text` is what Hermes just appended to the conversation as a user row, or `pre_llm_call`, whose `user_message` is the message of a new turn (a steer no tool batch took, or a follow-up's own turn). It counts when the text holds the note of D-HAF-1. The next `post_api_request` with a text then names the reply that answers: in front of a tool call its text is sent as a message of the run through `on_answer`, once; without a tool call it is the turn's answer as before. A reply without a text, or with the silent reply `NOTHING_TO_ADD`, leaves the marking. Later texts are progress again, and so are heartbeats and notices, which are no reply of the model. | The time of the steer is no signal: the reply being written at that moment does not know the question. Hermes reports a reply (`post_api_request`) before it runs its tools and drains the steer after them, in one thread, and the adapter takes both in that order, so the reply in progress is never marked. The message is made from Hermes' own send (draft, edit transport or commentary), not from the hook's text: Hermes removed reasoning blocks from the send. When the turn's final answer repeats the text, Hermes sends it again with streaming on (seen in the rig), so the adapter drops a final answer equal to an answer to a follow-up it posted in the same turn (`test_followup_answer.py`). |
| D-HAF-3 | 2026-12-30 | An answer to a follow-up mentions nobody: the `@` of every mention by the rule of 09 3.9.4 is removed, in every channel and inside code too. It is not the run's first answer for FIX-TEAM-HANDOFF-NOT-NOTHING, and it quotes no message. | The server hands every message of a member's run to the members it mentions (3.9.4), so an answer such as "@dev still works on it" would start a run. The adapter cannot tell a work thread from another thread in a run a person's message started there, so the rule holds everywhere; a wrong `@` in a code word of such a short answer is the smaller harm. The other members still see the answer as context (`team_context`), which starts nothing. A silent final answer to a request must still be replaced by the visible notice. Hermes would quote the message the run started with, not the question. |
| D-HAF-4 | 2026-12-30 | `install` writes `TERMINAL_MAX_FOREGROUND_TIMEOUT=120` into the profile's `.env` unless a value is there. | Hermes then starts a command that asks for more than 120 seconds as a tracked background process with a completion notice (`_plan_execution`, `_PROMOTED_NOTE` in `tools/terminal_tool.py`); the run holds it as background work and the notice is a turn of the run (17.12). Hermes reads the variable when the module is imported, from the environment its `.env` fills, so a restart is needed. |
| D-HAF-5 | 2026-12-30 | While a run holds background work and one of its turns works, also a turn Hermes started itself, `steer` passes a follow-up into that turn; it waits for a turn of its own only when no turn works, after the turn's answer, or behind an earlier follow-up. Replaces the waiting of D-FIX-HHB-4 for that case. | D-HAF-4 moves long commands to the background, so most of the work happens in turns that Hermes starts for finished commands. A question then waited for the end of such a turn, however long. It is `absorbed` as soon as a turn that has read it (the text of the hooks of D-HAF-2) ends well, so a later failure of the run does not ask it again; one whose turn failed stays `delivered` for the follow-on run (09 7), so nothing is lost. The run's first turn absorbs all it took when it ends well, as before. |
| D-HAF-6 | 2026-12-30 | A gate: while the model has read a person's follow-up (D-HAF-2) and no text of it has answered, `pre_tool_call` refuses the tool calls of the thread's own Hermes session, except `bothy_message`, with a message that says so. The model reply decides, not the call: `post_api_request` of a reply with tool calls and without a text (thinking in tags is no text) closes the gate, one with a text opens it for its own calls. After three refused replies for one follow-up the gate opens and a warning is logged; several calls of one reply count once. A reply `NOTHING_TO_ADD` is not refused and leaves the gate open for that follow-up. The state ends with the Hermes turn, however it ends. No gate without the note of D-HAF-1 (a member's request, the answer to a clarify), for a subagent, a cron job or another platform. | In operation the reply after a follow-up had an empty text twice: the answer stood in the model's thinking, which nobody gets. Hermes reports a reply before it runs its tools and takes a steer after them, so a follow-up that arrives while a reply is written never closes the gate for that reply. The state lives on the adapter's loop and the hook runs in Hermes' agent thread: the call asks the loop, which takes the question after every earlier hook. When the loop does not answer within five seconds the tool runs, because Hermes would refuse every call of a hook that hangs. A refused call runs nothing; Hermes gives the model the message as the tool's result. |
| D-HAF-7 | 2026-12-30 | A tool `bothy_message` (toolset of the same name, one parameter `text`) sends a finished answer at once as a message of the run, on the way of an answer to a follow-up: no mentions, no quote (D-HAF-3), the size rule of every answer. It answers a waiting follow-up. Every profile has it while the platform is connected; like the cloud tools it refuses a call from anything but the thread's own session. It is refused without an open run, for an empty or silent text, and in a run that a member's request started until a person has written into that run. The same text is sent once in a run, also when the reply says it as text too or the final answer repeats it. It raises no tool class. | Later texts of a turn are progress, and a run can wait for hours, so a summary the person was promised never came. A message during a run hands nothing on (09 3.9.4), so it is safe in a team channel; but for the same reason a member who asked would never get it, and its result belongs in the final reply. A person who writes into such a run does wait, and the refusal of D-HAF-6 names the tool. |
| D-HAF-8 | 2026-12-30 | The note of D-HAF-1 also says that thinking is not sent, that the answer is normal text, and that an answer that needs work is announced now and sent with `bothy_message` as soon as it is ready. The instructions for the cloud tools say to send what is ready before a wait. | The gate makes the model write something; only the text tells it what a person can see and when. |

## What stays unbounded

Read in the source of the pinned version and in the version in operation:

- A foreground command without a `timeout` runs up to `TERMINAL_TIMEOUT` (default 180 seconds), and
  so does one `process_manage` `wait`, which Hermes clamps to it: three minutes at most each.
- `execute_code` has its own limit (`code_execution.timeout`, default 300 seconds); other tools
  (MCP servers, browser, synchronous delegation) have theirs. `TERMINAL_MAX_FOREGROUND_TIMEOUT`
  bounds none of them.
- Hermes drains a steer after the whole tool batch of a reply, so several blocking calls in one
  reply add up.
- A model can ignore the refusals too. After three refused replies the tools run again, and its next
  text is the answer, whenever it comes (D-HAF-6). The gate asks for a text, not for a good one: a
  text that says nothing about the question opens it.
- A model can announce an answer and never send it. Nothing checks that `bothy_message` follows.

## Open minors

- A delegated subagent's command above 120 seconds goes to the background too, and Hermes kills a
  subagent's processes when the subagent ends (before: only above 600 seconds). Hermes tells the
  subagent not to start it again and how to wait for it, and names a process that was still running
  in the subagent's result. A subagent that ends without waiting loses the command. Seen in the rig
  (`test_open_approval_cards.py` asked for 150 seconds; it asks for 120 now). An operator who needs
  longer foreground commands there sets a higher value.
- Hermes can hand a running foreground command to the background the moment a person writes
  (`request_yield`), but only for `busy_input_mode: interrupt`, which the adapter refuses
  (17.5); with `steer` it waits. An upstream change that yields on a steer too would bring the
  wait down to seconds.
- With `display.interim_assistant_messages: false` and streaming off Hermes sends no text in front
  of a tool call at all, so there is no answer before the end of the turn, although the text opens
  the gate. A message sent with `bothy_message` arrives.
- `bothy_message` shows, and refuses, on the profile's other platforms, like the cloud tools.
- With Hermes' delegation, the gateway steers the text to active subagents as well; they read the
  note too, and their texts reach no person.
