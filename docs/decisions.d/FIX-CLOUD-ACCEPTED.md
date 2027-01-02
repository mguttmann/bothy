# FIX-CLOUD-ACCEPTED Cloud agents: a new order is accepted, not waiting

Owner report (2027-01-01): an agent said that an order waits for a free place, with most places free. The
service answers before its engine looks for a place, and the answer carried the sentence of `waiting_place`.

Ruling on [28-cloud-agents.md](../spec/28-cloud-agents.md) section 20.2.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-CLOUD-ACCEPTED-1 | 2027-01-02 | Only the `sentence` in the answer of `start_agent` and of a `send` that wakes an ended order changes. The state stays `waiting_place`, and an order that the engine could not place keeps the sentence of section 10. | The state names are part of the API of the server and the apps. The answer promises no start, and while starts are paused the one of `start_agent` says that instead. The call does not wait for the engine, which may need as long as `cloud.usage_timeout` to ask for the usage of the accounts. |
