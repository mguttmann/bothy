### Fixed

- A console request that was still under way when a step-up renewed the console cookie no longer
  removes the new cookie from the browser: an unknown cookie value gets `401 unauthenticated`
  without the clearing cookie.
