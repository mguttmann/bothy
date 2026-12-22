### Fixed

- "Retry" on a failed or cancelled run starts a new turn in Hermes and shows its answer. Hermes took
  the retried message for a redelivery, ran nothing, and the run wrongly said that the
  conversation is paused.
