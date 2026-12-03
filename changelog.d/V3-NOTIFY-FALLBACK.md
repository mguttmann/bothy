### Added

- The app (client) acknowledges a gateway hint that the server would otherwise send as a push again
  (`notification.ack`, 13 4.7): the desktop always, a phone only while it is in front, so a hint
  that reaches a phone in the background arrives as a push. A push of a hint the app already
  showed itself is not shown a second time while the app runs.
