# CA-TEAM-HERMES Cloud agents: team runs of the Hermes adapter

Rulings of the tools `bothy_cloud_*` in runs of a team channel
([28-cloud-agents.md](../spec/28-cloud-agents.md) section 19.6). They replace, for team runs, the part
"with a message of their own" of D-CA-21-5 ([CA-21.md](CA-21.md)); the rest stays. The reasons of
[CA-TEAM-RUNNER.md](CA-TEAM-RUNNER.md) hold here too.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-CA-TH-1 | 2026-12-30 | A team run in billing mode `personal` may use the tools, also when a member's input started it. No further check. | The server checked the authority of the input as the person who triggers, so it is the holder. The service asks the server again for each order. |
| D-CA-TH-2 | 2026-12-30 | The section on cloud agents speaks of the team channel in every run, not only in team runs. | A run that the owner starts in a work thread posts in the team channel too, and the adapter gets no team facts for it. |
| D-CA-TH-3 | 2026-12-30 | It tells the model to wait for the orders it needs before its final reply. | An open order does not hold a Hermes run (D-CA-21-6), and a result posted later reaches no member. |
| D-CA-TH-4 | 2026-12-30 | The text for a silent first answer says that work runs in the cloud only when the service names such an order at that moment. | The adapter has no list of its own of open orders. With a silent service a request is rather asked again than lost. |
| D-CA-TH-5 | 2026-12-30 | `bothy_sdk` is unchanged (until CA-TEAM-RESULT). | The posted result already names no run and holds foreign text in code only. |

## Open

- A model that ends its turn with an order open leaves the result in the work thread; nobody in the
  team channel hears of it.
