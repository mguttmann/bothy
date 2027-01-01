### Fixed

- Changes of a run that could not be sent go out again in front of the newer ones. After an outage the
  server refused a whole patch that changed a step before it added it, so the state of an answered
  follow-up was lost and it was answered again.
