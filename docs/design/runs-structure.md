# Structure of the runs module

Status: design of 2026-12-01 for the plan rows V3-72, V3-73 and V3-75, built by the ticket
V3-RUNS-STRUCTURE. This note fixes the order of the cuts and the rules each cut keeps; the
module README ([internal/runs/README.md](../../services/server/internal/runs/README.md)) describes
the result. Rulings: [decisions.d/V3-RUNS-STRUCTURE.md](../decisions.d/V3-RUNS-STRUCTURE.md).

## 1. Goal

`internal/runs` had one use case type for every operation (`app.Service`, one `Deps` with mostly
optional fields), one PostgreSQL type for every store port and one flat domain package. A reader
had to hold the whole module in mind, and a missing collaborator showed only at runtime. The cuts
below keep every behaviour; the unit and integration suites of runs pass without a change of a
test case.

## 2. Order of the cuts

Each cut is one commit, and the suites pass after each.

1. **Domain.** `domain` becomes sub-packages, from the bottom up: `field` (field errors and their
   codes, the JSON and payload helpers), `trigger` (the trigger decision, the trigger kinds,
   reasons and trigger states), `lifecycle` (state machine, reason table, finish, cancel, hold,
   stall, waits, follow-up states, session mode, run context plan), `wake` (wake-ups, autonomy,
   team channels), `token` (claims, token checks, acting-for, delivery matrix and invocation
   payloads), `components` (cards, values, interactions, commands, autocompletion, app owners)
   and `patch` (the live-box patch, the steps summary, the cut functions). A package imports only
   packages listed before it (Go refuses a cycle). Names that would stutter after the cut lose
   the prefix (`trigger.Kind`, `wake.Request`, `token.Verdict`). The shared fixture
   `domain/testdata/wake_notes.json` stays where the client test reads it.
2. **Repository and port.** `adapters/postgres.Repository` becomes one type per store port of
   `app` (`Runs`, `Followups`, `Components`, `Contexts`, `Stats`, `Bindings`, `Wakes`, `Teams`),
   each over one shared `store` that owns the pool and the read and write helpers; no query
   changes. The incoming port `runs.Runs` becomes the union of `Reads` (the reads), `Lifecycle`
   (the operations of the run's own agent) and `PersonActions` (cancel and retry); a consumer
   takes the narrowest of them.
3. **Use cases.** `app.Service` becomes a composition of sub-services along the existing themes:
   `acceptance` (trigger, acceptance, hold, retrigger and retry), `lifecycle` (open, transitions,
   start, finish, cancel, stall check, patch), `delivery` (delivery check and tokens),
   `Followups`, `wakeOps`, `teamOps`, `cards` (components, interactions, commands,
   autocompletion, app dispatch) and `reads` (the reads, history, live box, run context). Each
   sub-service holds the collaborators it uses in its own dependency struct, which embeds the
   shared ones (`coreDeps`), and names the sub-services it calls as fields, so its reach is
   visible in its type. `app.New` keeps its signature and refuses a nil collaborator by the
   name of its `Deps` field; the nil special paths are gone, and the test worlds pass fakes
   (`adapters/runstest` holds the shared ones). The collaborators that exist only later in the
   start (tokens, commands, autocompletion, app dispatcher, publisher, wake-ups, team channels,
   computer sessions) keep their `Bind` calls, and `Service.Unbound` names the missing ones;
   `internal/wire` refuses to finish the start while one is missing, and a start test of the
   real wiring holds every field.
4. **Comments and README.** The comments state the rule instead of pointing to a design note or a
   ruling number (ids stay in parentheses as a source); the README has one concept text per area
   (states, locks, error consequences) instead of one section per ticket.

## 3. What stays

- The SQL, the generated code, the events, the audit entries, the metrics and the contract.
- The exported entry points other modules use: `app.New`, `app.Deps`, the methods of
  `app.Service` and the ports of the root package.
- The order of locks of a unit of work (run row, then the rows that hang on it).
