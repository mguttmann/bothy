# Cloud service

Status: built (CA-03, CA-04), planned (CA-05, CA-06). No program to start yet: this is the layer
the cloud service will stand on. Contract:
[28-cloud-agents.md](../../docs/spec/28-cloud-agents.md); reasons:
[ADR 0080](../../docs/adr/0080-cloud-sessions-through-a-local-cloud-service.md).

## What it does

It runs work of the owner in Claude Code cloud sessions instead of on the host, by driving the
installed Claude Code client. It holds no login: the client signs in and keeps its login in a
folder of its own, never in the everyday one.

| Module | Task |
|---|---|
| `settings` | client, folders and limits (28 section 12) |
| `clientenv` | the environment of the client, built from nothing (5.1) |
| `process`, `_bounded_exec` | start and end of a client, never an endless wait (5.2) |
| `launch` | creates a session in a pseudo terminal (5.3) |
| `sender`, `reader` | one message, one free read (5.4, 5.5) |
| `marker`, `outbox` | the marker and the messages on disk (6) |
| `store`, `transcript`, `rows` | the transcript copy and what its entries say (7) |
| `background` | which background work is still open (7.3) |
| `platform_tools` | whether the session has the tools of the platform (7.4) |
| `conversation` | all of it for one session |

A conversation folder has one writer; the service that enforces this comes with CA-06.

## Tests

`uv run --locked pytest` needs no network, no login and no Claude Code: a fake client stands in.
Part of its screens and transcripts are recorded with a real client, the others are constructed
([fixtures](tests/fixtures/README.md)).
