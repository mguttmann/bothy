### Fixed

- Background mode: the owner's word now also counts in a team run that another agent's reply
  started. Before, such a run had no owner check, so the session refused the owner's explicit
  yes and the owner had to write again after the turn. Now the follow-ups of the person the
  server names as the run's authority carry an owner code. The first message of such a run says
  that the other agent's text is not the owner's word and never an approval. Another agent's
  input, a follow-up of any other person and print mode get no code, as before. In such a run a
  bare yes answers only the member's own open question, also one of an earlier run of the
  conversation, and only when the owner's message mentions the member or was written in its work
  thread, because a team channel message that mentions nobody goes to every member.
