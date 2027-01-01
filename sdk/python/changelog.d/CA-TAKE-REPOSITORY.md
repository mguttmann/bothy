### Changed

- `bothy_sdk.cloud`: a cloud order names a repository by its project folder, its GitHub repository or the path
  of its clone. When the service is still taking a new one, the agent makes the same call again; when an
  order is refused for its repository, the agent mends the call or tells the person, and is no longer told
  to do the work on the host.
