### Changed

- The adapter tells the model when to use its tool `bothy_message`: a finished result is sent at once
  while the run goes on, progress is not, and the closing answer does not repeat it. Hermes may list
  the tool by its name only, so a model did not know. A profile that switched the tool off does not
  get the rule; one that has such a rule in its `SOUL.md` may keep it or remove it (D-HERMES-V1-11).
