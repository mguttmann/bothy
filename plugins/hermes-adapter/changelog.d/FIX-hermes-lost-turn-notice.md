### Changed

- With Hermes `v1.0.8` and newer a turn lost in a crash no longer pauses the thread: Hermes posts
  one notice that the request was stopped and not run again, and the next message runs normally.
  The adapter needs no change for it; its tests now hold both this and the pause of an older
  Hermes.
