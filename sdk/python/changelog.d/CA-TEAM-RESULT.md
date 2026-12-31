### Added

- `Outbox.send_message` takes `result_of_run_id`: the message goes out with the token of that ended
  run, and once more as a message of no run when the token is missing or the server refuses it.
