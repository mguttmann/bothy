### Fixed

- The adapter reports cache writes with 1 hour in their own count (`tokens_cache_write_1h`), as
  Hermes' usage summary states them. Before, they were in the 5-minute count, so the cost the server
  computes was too low for a profile with `prompt_caching.cache_ttl: 1h`.
