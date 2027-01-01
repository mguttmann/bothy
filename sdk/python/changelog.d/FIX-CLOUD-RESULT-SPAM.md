### Changed

- `bothy_sdk.cloud.CloudTools` takes `on_told` instead of `on_result`: it is called for every ended order
  that an answer of `list`, `status` or `result` shows. These answers name the time of the end, and
  `end_of` and `ends_told` read it.
- `bothy_sdk.cloud_desk.Desk` posts nothing any more. `Desk.owed` returns the ends that no run was told of,
  and `owed_note` makes the note about them for the next run.

### Removed

- `post_result`, `thread_message`, `RESULT_OF_RUN` and `Post` of `bothy_sdk.cloud_desk`.
