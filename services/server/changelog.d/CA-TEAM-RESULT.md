### Added

- `createMessage` takes `result_of_run_id`: an agent posts the result of its ended run with the
  invocation token of exactly that run, at most 9 days after the end and not for a run that was
  stopped. The message carries the record of who fed that run, so the owner's next run in a team
  channel that reads it can hand work on. It is no reply and starts nothing.
- `features` of the discovery lists `message.result_of_run`.

### Changed

- A retiring signing key of the purpose `invocation` stays published for 9 days after the end of the
  last run that may present a token of it.
