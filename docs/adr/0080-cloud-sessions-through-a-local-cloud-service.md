---
status: accepted
date: 2026-12-29
decision-makers: Owner, planning lead
consulted: Reviewer of the design
informed: all teams
---

# Cloud sessions through a local cloud service

Normative: [28-cloud-agents.md](../spec/28-cloud-agents.md). Rulings of the tickets:
[decisions.d/CA-02.md](../decisions.d/CA-02.md), [CA-03](../decisions.d/CA-03.md),
[CA-04](../decisions.d/CA-04.md), [CA-17](../decisions.d/CA-17.md) and
[CA-18](../decisions.d/CA-18.md).

## Context and Problem Statement

The owner ruled on 2026-12-29 that agent work shall run in the cloud and no longer on the host
that also runs the server. Only the place changes; the way agents work stays. Claude Code can run
a session on a machine of the provider, but the client is built for a person at a terminal: it
starts a session only in a terminal, offers no command to end one, and its transcript read is an
internal request. How does Bothy use such sessions without sending a message twice or losing one,
without touching a login, and where does that code live?

## Decision Drivers

- A message must arrive exactly once, also after a crash.
- Cloud sessions must survive a restart of the runner.
- The product neither collects nor brokers Claude logins (10 section 2).
- Reading must cost nothing, since it happens often.
- One mechanism for the runner and for other agents of the owner.

## Considered Options

1. A cloud service of its own beside the server, in `plugins/cloud-service`, that drives the
   installed client.
2. A mode inside the Claude Code runner.
3. A module of the server.
4. The provider's interface without the client.

## Decision Outcome

Chosen: option 1. A small Python program on the host owns orders, sessions, messages and transcript
copies. It starts the client in an environment built from nothing and with a limit on every wait,
launches in a pseudo terminal, sends each message with its own marker, reads the transcript with a
control request that starts no model turn, and decides from its copy of the transcript whether a
message arrived and a turn is over.

It lies in `plugins/` because everything there runs outside the server and uses only public
interfaces, and because every Python project there is formatted, linted, typed, tested and scanned
by the existing gates without a new list. `services/` holds the Go programs of the server and of
the hosts; `sdk/` is for code that agents of others import. The package has no dependency outside
the standard library.

Two rules of other chapters get an exception. A stopped run ends `cancelled` although its session
may still work, because nothing on the host can end it. And the owner may see label, used percent,
reset and login expiry of an account, nothing else of it.

### Consequences

- Good, because the runner, and later other agents, give orders without knowing the client.
- Good, because a message is repeated only on proof: a turn that ended after the hand-over and a
  transcript without the message. Without that proof the service waits, then the owner decides.
- Bad, because a message that was lost on the way to an idle session needs the owner: nothing in
  its transcript tells "lost" from "not started yet".
- Bad, because screens and the transcript request are internal to the client and may change with
  any version. The version is pinned and an unknown form ends the step.
- Bad, because a session can work on after a stop.
- Bad, because the first message is visible in the host's process list.
- Neutral, because three live proofs (CA-07) showed the rules with client 2.1.358; what they did not
  show, such as an account at its limit, rests on constructed fixtures (28 section 14).

### Confirmation

Tests CA-T01 to CA-T18, CA-T91 and CA-T92 of 28 section 13, a test that every state of 28 section 10 has an actor and
a sentence, a test that the defaults of the code are those of 28 section 12, and the live
proofs CA-07.

## Pros and Cons of the Options

### A cloud service of its own

- Good, because it outlives the runner and serves several callers.
- Bad, because it is one more program to run and update.

### A mode inside the runner

- Good, because nothing new has to be installed.
- Bad, because an orderly stop of the runner ends its turns (09 18.6), and other agents would need
  the runner.

### A module of the server

- Good, because the state would lie in the database.
- Bad, because the server would run a client with a personal login, against I5 and 10 section 2.

### The provider's interface without the client

- Good, because there would be no screens to read.
- Bad, because it would need the login itself, which the terms and 10 section 2 forbid.
