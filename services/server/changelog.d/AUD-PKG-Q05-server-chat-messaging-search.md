### Added

- Configuration keys `channel.max_skills` (default 128) and `channel.skill_ref_max_bytes`
  (default 1024) bound the skill references of a channel.
- The search load test includes the search assistant's queries with up to
  `search.assist.max_terms` `or` terms.

### Changed

- The server refuses to start with a chat wiring that lacks one of its stores, instead of
  failing the first request.
- Runner heartbeats with unchanged project readiness no longer lock spaces, channels or bindings.
- Deletion info of large spaces counts threads and messages in the database, and the rights
  source reads space and channel details in one query each.
- A failing live statistics build logs one warning and a recovery line instead of a warning on
  every tick.

### Fixed

- A restore at the very end of the undo window can no longer answer 200 while the purge job
  empties the space, channel or chat.
- Moving a thread or changing a notification preference no longer risks a deadlock with an
  operator change in the same space.
- A thread created at the moment its channel is archived now sees the archive.
- Statistics over long ranges no longer fail with an internal error on instances with many
  threads.
