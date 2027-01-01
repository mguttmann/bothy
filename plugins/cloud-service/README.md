# Cloud service

Status: built (CA-03 to CA-06, CA-08, CA-11) and tried in three live proofs with client
2.1.358 (CA-07; what they did not show stands in 28 section 14). It refuses every order until
`run_check` is configured. Contract:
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
| `workrepo` | the work repository: launch folder, further repositories, import of results, stop, clean-up (18) |
| `inputfiles` | the files and folders of an order: what goes along and what never does (20.3) |
| `launchtree`, `_session_order` | the files a session starts from, and the tool that runs there (18.3, 18.4) |
| `handover` | which commit a session's own transcript names (18.5) |
| `resultcheck`, `treecount`, `secretscan`, `gitrun` | what a returned commit may hold, how many paths it has, known forms of secrets, and git without settings of the user (18.5) |
| `config`, `service`, `__main__` | the configuration file, start, lock and end of the program (20.7) |
| `repositories` | the repositories an order can name, and the search for a new one (20.3) |
| `server`, `desk` | the Unix socket and what is accepted (20.2, 20.3) |
| `orders`, `engine` | the orders on disk and the loop that carries them through (20.1, 20.4) |
| `clientslots` | how many clients run at the same time (20.4) |
| `account`, `usage` | the provider for one account and the reading of its usage (20.5) |
| `ports` | the interfaces: check of a run, accounts, work repository |
| `runcheck` | the check of a run at the Bothy server (17.6, 20.3) |
| `serverlink` | one request to the Bothy server, for the check and the report |
| `report`, `wishes` | the report to the Bothy server and the owner's wishes from its answer (20.8) |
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
server_url = "https://chat.example.com"  # check of a run, report, wishes of the owner
server_token_file = "/path/to/token-file"  # mode 0600, an app with the scope cloud:report
work_host_url = "git@code.example.com:alex/example-work.git"
work_session_url = "https://code.example.com/alex/example-work.git"
work_rules_file = "/path/to/working-rules.md"
work_ssh_key = "/path/to/key-of-the-host"

[repositories]
example = "/path/to/example-repository"
```

`uv run --locked bothy-cloud-service check-config --config <file>` checks the file,
`... run --config <file>` starts the service. The state folder needs a short path: a Unix socket
allows about 100 characters. The host must have accepted the key of the code host before, since
nobody can answer a question of ssh. The token of the sessions is never in this file (see
[Cloud environment](#cloud-environment)). The template for launchd is
[launchd/com.example.bothy-cloud-service.plist](launchd/com.example.bothy-cloud-service.plist).

## Repositories

An order can name the repositories of the table `[repositories]`. With `repository_command` in `[cloud]`,
the absolute path of a program of the operator, it can name every other one on the host too, by the name
of its project folder, of its GitHub repository or the absolute path of the clone. The service runs
`<repository_command> <asked>` once for a new one, a path with its links resolved, and keeps the answer in `repositories.json` in the state
folder; nobody changes the configuration or restarts anything. When the clone is gone or another one
stands in its place, it is searched again. Another path to a clone than its own, such as that of a
worktree, is asked each time. The program finds the clone, searches its
whole history for credentials and says:

| Exit code | Standard output | Meaning |
|---|---|---|
| 0 | `{"name": "example", "path": "/path/to/example-repository"}` | taken; the name is unique, short and in lower case |
| 3 | `{"refused": "one sentence for the agent"}` | refused, for example not found or a possible credential |
| other | | the program failed; the next order tries again |

It gets no input and only `PATH`, `HOME`, `USER`, `LOGNAME` and `LANG`, and is ended after 15 minutes. An
order waits 10 seconds for it, then it is refused with `repository_checking` and can be repeated. To have
one searched again, stop the service and remove it from `repositories.json`. Without the key only the
table counts, also for what was taken before. Rules: 28 section 20.3.

## Going back to an older version

An older version does not know `repository_command`: remove the key, and add a taken repository that open
orders still need to `[repositories]`.


The service reads only order files whose fields it knows, so an older version may not start with the
files of a newer one. Before you start it, stop the service, keep a copy of its state folder and
remove from each `order.json` the fields that the older version lacks. Compare the classes `Order`
and `FollowUp` in `src/bothy_cloud_service/orders.py` of both versions. The last such field is `run`
in the entries of `messages` (CA-TEAM-RESULT); no runtime needs it for the hand-over of a result. Without
`others` an order loses its further repositories.

## Cloud environment

The folder [environment](environment) holds the two blocks that the owner pastes once into a cloud
environment: `setup.sh` as its setup script and `variables.env` as its variables, with the token of
the work repository in place of `REPLACE_WITH_THE_TOKEN`. The token is entered there only, never in a
file of this host (28 section 18.2).

## Tests

`uv run --locked pytest` needs no network, no login and no Claude Code: a fake client stands in.
Part of its screens and transcripts are recorded with a real client, the others are constructed
([fixtures](tests/fixtures/README.md)).
The work repository and the cloud machines of the tests are local folders.
