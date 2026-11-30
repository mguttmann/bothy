# FIX-cron-reports-collect Cron deliveries of a Hermes agent go to one collect channel

Owner report of 2026-11-30: the reports of Hermes cron jobs fill the forums people work in, one new
post per run of every job; the owner does not read them and wants them gathered in one place that
nobody has to look at. Cause: Hermes delivers a job to the platform's home channel or to the
job's origin, both a forum people use, and the adapter opened a new post per report there (09
17.9). Rule: 09 17.9, addendum of 2026-11-30.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FCRC-1 | 2026-11-30 | A report is a cron job's delivery when the send's metadata carries Hermes' `job_id` or the text starts with Hermes' wrapper header (`Cronjob Response: <name>` and `(job_id: ...)`). Anything else stays a report to its target. | The live lane of Hermes' scheduler sets `job_id`; the standalone sender gets no metadata, only the text, and Hermes wraps a job's output by default. Hermes stays unchanged. |
| D-FCRC-2 | 2026-11-30 | A cron delivery goes to the collect channel, never to the channel or thread Hermes names, and never becomes a turn's answer: `hermes_adapter.cron_channel` (a channel ID), else the live channel named `Cronjobs` on which the agent has `write` in the space of Hermes' target. In a forum one post per job, titled with the job's name, each run a new message; a text channel takes the runs in its main thread. | One place for all jobs, one row per job instead of one per run; the name lookup needs no configuration. This includes a job that names a fixed thread, for example a reminder created in a conversation (Hermes' `deliver=origin`): the owner asked for every cron delivery in the collect place, and such jobs also posted into conversations every few minutes. |
| D-FCRC-3 | 2026-11-30 | Without a collect channel all cron runs share one post titled `Cronjobs` in the target forum; `hermes_adapter.cron_channel: off` keeps the earlier post per run (also the YAML 1.1 boolean `false` Hermes' reader makes of an unquoted `off`; an empty value counts as unset). | The new behavior holds without configuration, also before anyone created the collect channel. |
| D-FCRC-4 | 2026-11-30 | The adapter does not create the collect channel. | An agent holds at most `write` (07 2.9) and `channel.create` needs `manage`; letting an agent create a channel and become its operator is a rights change for the owner to decide, outside this fix. |
| D-FCRC-5 | 2026-11-30 | A job's post is found again by its title (spaces folded) in the channel's thread list, not by a stored map. | The gateway and the standalone process share no state for reports; a renamed or deleted post simply gets a new one. |
