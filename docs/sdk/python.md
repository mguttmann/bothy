# Python SDK

Reference of the Python SDK `bothy_sdk` (docs/spec/11-extensions.md section 11, ADR 0026).
`make docs` renders it from the google docstrings of the source with mkdocstrings. Status,
examples and how to run the tests of the SDK are in
[sdk/python/README.md](../../sdk/python/README.md).
References in the docstrings such as `09 4.8` or `M2-34` follow the
[reference notation](../../CONTRIBUTING.md#reference-notation-in-comments-and-texts).

## Two layers

The SDK has two layers. The generated core `bothy_sdk.generated` holds the models and functions
of every REST operation and the gateway frames; openapi-python-client writes it from
[openapi.yaml](../api/openapi.yaml), and it is never edited by hand. The hand layer on top of it
calls REST only through the core and adds what every agent adapter needs: credentials and DPoP,
retries, the gateway connection, the check of the invocation token, the inbox, the acceptance
and run loop, the run context and the test support.

The generated core has no section on this page: [openapi.yaml](../api/openapi.yaml) is its
documentation, and the docs site renders it as the pages "REST reference", "Schemas" and
"Gateway reference" under API ([api/README.md](../api/README.md)). Its generated docstrings
would only repeat that.

## Modules of the hand layer

| Module | Content |
|---|---|
| `settings` | Named values the hand layer works with, as defaults; the server is the authority. |
| `clock` | Time source, replaceable in tests. |
| `ids` | UUIDv7 for the identifiers the adapter chooses. |
| `auth` | Credentials: the API token, optional DPoP proofs and the nonce handling. |
| `errors` | Typed errors after the problem format of RFC 9457. |
| `retry` | Retry policy of the REST client and the automatic `Idempotency-Key`. |
| `client` | Asynchronous REST client on top of the generated core. |
| `sync` | Synchronous hull of the REST client for scripts. |
| `gateway` | Gateway connection: `hello`, `identify`, `resume`, heartbeat, reconnect and close codes. |
| `sources` | Event sources of an adapter: the gateway or REST polling. |
| `invocation` | Check of the invocation token, with the JWKS cache and the `jti` store. |
| `inbox` | Accepted events, their newest tokens and the `jti` store. |
| `adapter` | The acceptance and run loop of an agent adapter. |
| `runs` | The live-box patcher and the handle of a running run; an end the server did not store is sent again. |
| `context` | The run context with trust marks for the agent runtime. |
| `components` | Message components of `component.v1`. |
| `commands` | Slash commands: a declared list, reconciliation and autocomplete. |
| `agent_interview` | The builder agent's side of the agent interview: the request, the reply and the guard until `expires_at` (A1-07). |
| `outbox` | Writes that must never go out twice or get lost. |
| `long_answers` | A long answer stays one message: the head as its text, the rest above `message_max_content_bytes` as one attachment `answer.txt` (M4-47). |
| `heartbeat` | The heartbeat building block for `agent_heartbeat.v1`. |
| `uploads` | One part of an upload in mode `direct`, with its `Content-Digest`. |
| `search_assist` | The agent's side of a search assist request. |
| `computer` | The agent runtime's side of the request folder of computer use (27 10.2), shared by the runner and the Hermes adapter. |
| `message_format` | The format rules for replies an adapter hands to its runtime. |
| `tolerance` | Tolerance of the generated core for what a newer server may send (gate G5). |
| `webhooks` | Standard Webhooks verification for apps: `verify_webhook` and the key cache (M2-50). |
| `testing` | Test support (extra `testing`): FakeServer, faults, scenario functions, doubles, the Fake-Agent of the agent conformance suite (M2-31) and the signing of test webhook deliveries (M2-50). |

## Replies through the outbox

`Outbox.send_message` (and `RunHandle.send` on top of it) stores the reply with its
`client_msg_id` before the first send and returns the entry in one of three states; once the
entry is stored it raises no error:

| State | Meaning | What the caller does |
|---|---|---|
| `sent` | The server stored the message; `created` holds it. | Nothing more. |
| `failed` | The server refused it (`problem_code`, `problem`), or it stayed pending longer than `AdapterConfig.outbox_max_age` (`outbox_expired`, default 24 h); `on_failed` was called. | Decide on a fallback; the entry is never sent again. |
| `pending` | Stored, but the server did not take it yet (an outage outlasted the client's retries, or `401`/`403`). | Nothing is lost: the outbox sends it again with the same `client_msg_id`. |

A pending entry goes out again at the adapter's start, after every gateway `ready`, with the next
send in its thread and from the outbox's own deliverer, which needs no `ready` (so a polling
adapter does not wait for a restart): it flushes `DELIVER_RETRY_FIRST` (5 s) after a delivery
left an entry pending, doubles the wait up to `DELIVER_RETRY_CAP` (300 s) while nothing goes out,
and starts over once an entry was sent. A reply of a run should go out before the run ends, since
the server refuses a message of an ended run (`run_inactive`); the guide's example keeps its run
open while the answer is pending. `Outbox.discard` removes an entry in any state on purpose.

## Private CA and proxy

The SDK has no connection setting of its own for TLS or a proxy yet; today the environment of
the process decides, and REST and the gateway differ:

| | REST (`Client`, httpx) | Gateway (`Gateway`, websockets) |
|---|---|---|
| Trusted CAs | `SSL_CERT_FILE` (or `SSL_CERT_DIR`) when set, else the certifi bundle | The system TLS defaults of Python's `ssl`, which also read `SSL_CERT_FILE` and `SSL_CERT_DIR` |
| Proxy | None: `HTTP_PROXY` and `HTTPS_PROXY` are ignored | From the environment (`WSS_PROXY`, `HTTPS_PROXY`, honouring `NO_PROXY`) or the system settings |

For a server whose certificate comes from a private CA, set `SSL_CERT_FILE` to a PEM bundle with
that CA (plus the public roots the process also needs) in the service definition of the adapter;
both paths then trust it. Behind a proxy the REST client needs a direct route to the server; to
keep the gateway on that route as well, name the server's host in `NO_PROXY`.

## Reference

::: bothy_sdk.settings

::: bothy_sdk.clock

::: bothy_sdk.ids

::: bothy_sdk.auth

::: bothy_sdk.errors

::: bothy_sdk.retry

::: bothy_sdk.client

::: bothy_sdk.sync

::: bothy_sdk.gateway

::: bothy_sdk.sources

::: bothy_sdk.invocation

::: bothy_sdk.inbox

::: bothy_sdk.adapter

::: bothy_sdk.runs

::: bothy_sdk.context

::: bothy_sdk.message_format

::: bothy_sdk.components

::: bothy_sdk.commands

::: bothy_sdk.search_assist

::: bothy_sdk.computer

::: bothy_sdk.cloud

::: bothy_sdk.cloud_desk

::: bothy_sdk.agent_interview

::: bothy_sdk.outbox

::: bothy_sdk.uploads

::: bothy_sdk.long_answers

::: bothy_sdk.heartbeat

::: bothy_sdk.tolerance

::: bothy_sdk.webhooks

::: bothy_sdk.testing
    options:
      # The names it exports are documented in the submodules below.
      members: false

::: bothy_sdk.testing.doubles

::: bothy_sdk.testing.fakeserver

::: bothy_sdk.testing.faults

::: bothy_sdk.testing.scenarios

::: bothy_sdk.testing.sdkserver

::: bothy_sdk.testing.fake_agent

::: bothy_sdk.testing.demo_agent

::: bothy_sdk.testing.control

::: bothy_sdk.testing.fake_cloud

::: bothy_sdk.testing.token_faults

::: bothy_sdk.testing.webhooks
