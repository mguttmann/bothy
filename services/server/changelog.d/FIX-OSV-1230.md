### Security

- The OpenTelemetry modules move to 1.48.0 (`otlplog` exporters 0.24.0), which fixes
  GHSA-49pp-h3pg-v763 (one request with a malformed header could drop the spans of other requests
  from an export), GHSA-fjhj-hvgg-j937 (an answer of the collector could stop an export for good)
  and GHSA-g3pw-h497-xqr9 (malformed exporter headers in the log). With an `https://` endpoint the
  exporters now use TLS also when `OTEL_EXPORTER_OTLP_INSECURE=true` is set; the endpoint of the
  shipped Compose files is `http://` and does not change.
