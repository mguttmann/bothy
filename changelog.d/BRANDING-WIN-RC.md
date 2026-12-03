### Fixed

- The Windows app built with the branding of an instance carries that name in its version
  resource, so it finds its data in the folder of its own name; it named the neutral default
  before. A Windows release stops when the built app names another name than its branding.
