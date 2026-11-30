# SPDX-License-Identifier: Apache-2.0
# Stub of the pinned Hermes Agent version (tests/hermes_pin.toml): exactly the symbols the
# adapter uses; test_hermes_stubs_match_pinned_version holds the signatures equal and
# test_platform_waits_callbacks_state_and_internals the attribute.

from typing import Any

from gateway.run_inbound_transcription import GatewayInboundTranscriptionMixin

class GatewayRunner(GatewayInboundTranscriptionMixin):
    _startup_restore_in_progress: bool
    def _is_session_running(self, session_key: str) -> bool: ...
    def _session_key_for_source(self, source: Any) -> str: ...
