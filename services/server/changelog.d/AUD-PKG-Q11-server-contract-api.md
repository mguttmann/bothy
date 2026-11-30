### Changed

- The action catalogue generator takes the actions an event type or a WebSocket op mentions, on
  which the app subscription check relies, only from the machine fields `receive_action`,
  `action` and `also_actions` of `docs/spec/actions.yaml` (`also_actions` is new for events),
  no longer from the text of chapter 05, and refuses a text that names an action those fields
  lack.
