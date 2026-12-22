### Added

- The start prices hold the five token prices of Claude Opus 5.6 (`claude-opus-5-6`). They load
  only into an empty price table: on an instance that is already set up, the owner enters them
  with `createPrice`, until then an estimate computed from the price table stays unpriced for this
  model.
