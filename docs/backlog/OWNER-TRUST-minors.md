# OWNER-TRUST minors (2026-12-04)

Minors from the review and the red team of OWNER-TRUST (`runner.owner_trust`, SR13 for team runs of
the owner's own message). The next run in the runner prompt or in computer use takes them along.

- The prompt paragraph of `runner.owner_trust` says "when the owner asks" but the prompt does not
  mark whether the triggering person is an owner; below `host` non-owners can trigger runs.
- The paragraph says sudo "runs without a password"; that is a fact of the host, not checked by the
  runner (the host doctor reports passwordless sudo as HD3).
- The paragraph also stands in turns of the classes `chat` and `scoped`, where there is no shell.
- A run adopted by another runner keeps its stored prompt, so switching `runner.owner_trust` acts
  on new runs only; the README does not say so.
- A second owner who is not the team's sponsor: a member's reply as follow-up records the sponsor
  as authority, so open/attach of that run are refused mid-run (edge case).
- The spec names `team_inputs.source = 'owner'`; the code checks origin and author of the input,
  equivalent because only owner inputs have origin human.
- `docs/spec/27-computer-use.md:29` and `docs/spec/01-product.md:229` still say "started with an
  own message" (still true in substance, narrower than the rule).
- `docs/spec/09-agents.md` near 3978 still speaks of "fixed runner instructions".
- `tests/scenarios/test_bg_inbox_auth.py::test_a_print_turn_continues_that_session_too` failed once
  under load in a full run and passed alone.
