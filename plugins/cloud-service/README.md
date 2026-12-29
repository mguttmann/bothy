# Cloud service

Status: built (CA-03, CA-04, CA-05), planned (CA-06). No program to start yet: this is the layer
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
| `store`, `transcript` | the transcript copy and what its entries say (7) |
| `conversation` | all of it for one session |
| `workrepo` | the work repository: launch folder, import of results, stop, clean-up (16) |
| `launchtree`, `_session_order` | the files a session starts from, and the tool that runs there (16.3, 16.4) |
| `handover` | which commit a session's own transcript names (16.5) |
| `resultcheck`, `treecount`, `secretscan`, `gitrun` | what a returned commit may hold, how many paths it has, known forms of secrets, and git without settings of the user (16.5) |

A conversation folder has one writer; the service that enforces this comes with CA-06.

## Cloud environment

The folder [environment](environment) holds the two blocks that the owner pastes once into a cloud
environment: `setup.sh` as its setup script and `variables.env` as its variables, with the token of
the work repository in place of `REPLACE_WITH_THE_TOKEN`. The token is entered there only, never in a
file of this host (28 section 16.2).

## Tests

`uv run --locked pytest` needs no network, no login and no Claude Code: a fake client stands in.
Its screens and transcripts are constructed, not recorded with a real client
([fixtures](tests/fixtures/README.md)); the live proof CA-07 replaces them. The work repository and
the cloud machines of the tests are local folders.
