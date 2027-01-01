### Fixed

- Changes of a run that could not be sent go out again in front of the newer ones. After an outage the
  server refused a whole patch that changed a step before it added it, so the state of an answered
  follow-up was lost and it was answered again.
- An outage over the end of a run no longer loses the `absorbed` of an answered follow-up, which was then
  answered again: the patch goes out before the end, and the end waits until the server answered it.
