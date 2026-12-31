# SPDX-License-Identifier: Apache-2.0
"""Session fixture of the Fake-Hermes tests: the pinned Hermes with the adapter (Design note 20)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator

import pytest
from fake_hermes_kit import HermesRig, HermesWorld, hermes_rig, provision_world
from followup_kit import QUESTION, followup_profile


@pytest.fixture(scope="session")
def world(request: pytest.FixtureRequest) -> Iterator[HermesWorld]:
    """Provision the pinned version once and add the adapter (fails without network)."""
    yield from provision_world(request)


@pytest.fixture(scope="module")
async def rig(
    world: HermesWorld, request: pytest.FixtureRequest, anyio_backend: str
) -> AsyncIterator[HermesRig]:
    """One gateway for all cases of a file with the same delivery mode (`HermesRig.play`)."""
    profile = followup_profile(request.param)
    async with hermes_rig(world, [], profile=profile, texts=[QUESTION], tool_class="host") as rig:
        yield rig
