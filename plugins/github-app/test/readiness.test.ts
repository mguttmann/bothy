// SPDX-License-Identifier: Apache-2.0
// The readiness probe `GET /ready` (finding integration-apps-11): signed in at the server, store
// open, queue depth and the age of the oldest job; `200` when ready, `503` otherwise.

import { FakeClock } from "bothy-sdk/testing";
import { afterEach, describe, expect, it } from "vitest";

import { readiness, ROUTES } from "../src/app.js";
import { MemoryBacking, MemoryStore } from "../src/store/memory-store.js";
import { FakeChat } from "./fakes/chat.js";
import { fixture } from "./helpers/fixtures.js";
import { eventually } from "./helpers/patience.js";
import { guardedFetch } from "./setup/no-network.js";
import { startWorld, type World } from "./helpers/world.js";

let world: World | undefined;

afterEach(async () => {
  await world?.close();
  world = undefined;
});

async function probe(
  w: World,
  method = "GET",
): Promise<{ status: number; body: unknown; allow: string | null }> {
  const response = await guardedFetch(`${w.app.url}${ROUTES.ready}`, {
    method,
  });
  const text = await response.text();
  return {
    status: response.status,
    body: text === "" ? undefined : (JSON.parse(text) as unknown),
    allow: response.headers.get("allow"),
  };
}

describe("GET /ready", () => {
  it("answers 200 with the conditions and an empty queue", async () => {
    world = await startWorld();
    expect(await probe(world)).toEqual({
      status: 200,
      allow: null,
      body: {
        ready: true,
        authenticated: true,
        accepting: true,
        store_open: true,
        queued_jobs: 0,
        max_queued_jobs: world.config.maxQueuedJobs,
        oldest_job_age_seconds: null,
      },
    });
  });

  it("reports the queue depth and the age of the oldest job", async () => {
    world = await startWorld();
    const held = FakeChat.hold();
    world.chat.fail("createForumThread", held.fault);
    expect(
      await world.deliver("issues", fixture("issues", "opened", { number: 1 })),
    ).toBe(202);
    await held.entered;
    const { status, body } = await probe(world);
    expect(status).toBe(200);
    expect(body).toMatchObject({ ready: true, queued_jobs: 1 });
    expect(
      (body as { oldest_job_age_seconds: number }).oldest_job_age_seconds,
    ).toBeGreaterThanOrEqual(0);
    held.release();
    await world.app.idle();
    expect((await probe(world)).body).toMatchObject({
      queued_jobs: 0,
      oldest_job_age_seconds: null,
    });
  });

  it("answers 503 while the app is not signed in at the server", async () => {
    world = await startWorld();
    const held = FakeChat.hold();
    world.chat.fail("me", held.fault);
    world.chat.fail(
      "createForumThread",
      FakeChat.problem(401, "unauthenticated"),
    );
    await world.deliver("issues", fixture("issues", "opened", { number: 1 }));
    await held.entered;
    const answer = await probe(world);
    expect(answer.status).toBe(503);
    expect(answer.body).toMatchObject({ ready: false, authenticated: false });
    held.release();
    const w = world;
    await eventually(
      () => w.logs.some((l) => l.msg === "app.authenticated"),
      "getMe succeeds again",
    );
    expect((await probe(world)).status).toBe(200);
  });

  it("answers HEAD without a body and refuses other methods with 405", async () => {
    world = await startWorld();
    expect(await probe(world, "HEAD")).toMatchObject({
      status: 200,
      body: undefined,
    });
    expect(await probe(world, "POST")).toEqual({
      status: 405,
      body: undefined,
      allow: "GET, HEAD",
    });
  });
});

describe("readiness", () => {
  it("is not ready with a closed store or a full queue", async () => {
    const clock = new FakeClock();
    const store = new MemoryStore(new MemoryBacking(), clock, 60_000);
    const closed = readiness({
      authenticated: true,
      stopping: false,
      store,
      maxJobs: 1,
      now: clock.now(),
    });
    expect(closed.status).toBe(503);
    expect(closed.json).toMatchObject({ ready: false, store_open: false });
    await store.open();
    await store.admit({
      seenKey: "a",
      status: 202,
      job: {
        id: "1",
        kind: "github_event",
        created_at: clock.now(),
        data: {},
        progress: {},
      },
      maxJobs: 1,
    });
    await clock.advance(90_500);
    const full = readiness({
      authenticated: true,
      stopping: false,
      store,
      maxJobs: 1,
      now: clock.now(),
    });
    expect(full).toEqual({
      status: 503,
      json: {
        ready: false,
        authenticated: true,
        accepting: true,
        store_open: true,
        queued_jobs: 1,
        max_queued_jobs: 1,
        oldest_job_age_seconds: 90,
      },
    });
    const stopping = readiness({
      authenticated: true,
      stopping: true,
      store,
      maxJobs: 2,
      now: clock.now(),
    });
    expect(stopping.json).toMatchObject({ ready: false, accepting: false });
    await store.close();
  });
});
