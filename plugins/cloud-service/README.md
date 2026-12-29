# Cloud service

Status: built (CA-03, CA-04, CA-06, CA-08), planned (CA-05, CA-07). The program starts,
but it refuses every order until `run_check` is configured, and it can prepare no order without the
work repository (CA-05). Contract:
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
| `conversation` | all of it for one session |
| `config`, `service`, `__main__` | the configuration file, start, lock and end of the program (20.7) |
| `server`, `desk` | the Unix socket and what is accepted (20.2, 20.3) |
| `orders`, `engine` | the orders on disk and the loop that carries them through (20.1, 20.4) |
| `account`, `usage` | the provider for one account and the reading of its usage (20.5) |
| `ports` | the interfaces: check of a run, accounts, work repository |
| `runcheck` | the check of a run at the Bothy server (17.6, 20.3) |
| `states`, `hostclock`, `journal` | sentences for the owner, trust in the clock, the log |

## Start

```toml
# ~/.config/bothy-cloud-service/config.toml, mode 0600
[cloud]
client = "/path/to/claude"
state_dir = "/path/to/state"
model = "model-name"
account_label = "main"
account_login = "/path/to/login-folder"
environment = "environment-id"
run_check = "bothy_cloud_service.runcheck:server_run_check"
server_url = "https://chat.example.com"
server_token_file = "/path/to/token-file"  # mode 0600, an app with the scope cloud:report

[repositories]
example = "/path/to/example-repository"
```

`uv run --locked bothy-cloud-service check-config --config <file>` checks the file,
`... run --config <file>` starts the service. The state folder needs a short path: a Unix socket
allows about 100 characters. The template for launchd is
[launchd/com.example.bothy-cloud-service.plist](launchd/com.example.bothy-cloud-service.plist).

## Tests

`uv run --locked pytest` needs no network, no login and no Claude Code: a fake client stands in.
Its screens and transcripts are constructed, not recorded with a real client
([fixtures](tests/fixtures/README.md)); the live proof CA-07 replaces them.
