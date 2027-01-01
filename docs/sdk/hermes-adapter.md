# Hermes adapter

Reference of the Hermes adapter `bothy_hermes_adapter` (docs/spec/09-agents.md section 17).
`make docs` renders it from the google docstrings of the source with mkdocstrings. Installation,
configuration, the billing-mode switch and how to run the tests are in
[plugins/hermes-adapter/README.md](../../plugins/hermes-adapter/README.md); the rulings are
`D-M2-33-*`, `D-HERMES-COMPAT-*`, `D-HERMES-MEDIA-*`, `D-HERMES-INSTALL-DURABLE-*` and
`D-FIX-HIMG-*` in the decision log.

## Layers

Only `platform` (the Hermes platform plugin) and `hermes_config` (Hermes' own configuration
reader and writer, the credential resolution and the enabled toolsets) use Hermes, and they take
every Hermes symbol from the declared table of `hermes_internals`. Every
other module depends on the protocols of `runtime` and runs without Hermes; the unit tests fake
the runtime, and the Fake-Hermes tests run the pinned Hermes in a subprocess.

| Module | Content |
|---|---|
| `runtime` | The seam between the logic and Hermes: the protocol `Runtime` and its types. |
| `config` | The configuration from `PlatformConfig.extra` and the token file. |
| `actual_mode` | The actual billing mode from the kind of credential Hermes resolves. |
| `tool_class` | The actual tool class from the enabled toolsets. |
| `context_format` | Format rules, the rule for `bothy_message`, channel instructions and the run context with data blocks for the user side of a turn. |
| `media` | Files of the answer, the audio attachments to transcribe and the other attachments passed to Hermes. |
| `live_box` | Steps, status line and draft of a running turn. |
| `cards` | Cards for clarify, approval and slash confirmations. |
| `store` | Resolved callbacks, thread sessions and answer digests. |
| `heartbeat` | The heartbeat with the Hermes report. |
| `handler` | The runtime side of the SDK loop. |
| `installer` | Install into a profile as a self-contained plugin directory, check that the gateway can load it, switch the billing mode. |
| `entry` | The plugin's `register(ctx)`; imports neither Hermes nor the SDK when Hermes loads it. |
| `defaults` | Defaults of the configuration keys. |
| `hermes_internals` | Every Hermes symbol the adapter uses, with older names as fallbacks, the missing ones, the public plugin API flag and the tested Hermes releases. |

::: bothy_hermes_adapter.runtime

::: bothy_hermes_adapter.config

::: bothy_hermes_adapter.actual_mode

::: bothy_hermes_adapter.tool_class

::: bothy_hermes_adapter.context_format

::: bothy_hermes_adapter.media

::: bothy_hermes_adapter.live_box

::: bothy_hermes_adapter.cards

::: bothy_hermes_adapter.store

::: bothy_hermes_adapter.heartbeat

::: bothy_hermes_adapter.handler

::: bothy_hermes_adapter.installer

::: bothy_hermes_adapter.entry

::: bothy_hermes_adapter.defaults

::: bothy_hermes_adapter.hermes_internals
