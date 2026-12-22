### Fixed

- The runner reports cache writes with 1 hour in their own count (`tokens_cache_write_1h`). Before,
  they were in the 5-minute count, so the cost the server computes from its price table was too low.
