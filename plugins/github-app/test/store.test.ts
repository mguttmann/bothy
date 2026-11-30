// SPDX-License-Identifier: Apache-2.0
// Contract of the Store port for FileStore and MemoryStore (brief M2-49 Design note 8).

import { spawn } from "node:child_process";
import {
  mkdtemp,
  readFile,
  readdir,
  rm,
  stat,
  writeFile,
} from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { FakeClock } from "bothy-sdk/testing";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { createLogger } from "../src/log.js";
import {
  FileStore,
  StoreFormatError,
  processAlive,
  writeAtomic,
} from "../src/store/file-store.js";
import { Worker } from "../src/worker/worker.js";
import { MemoryBacking, MemoryStore } from "../src/store/memory-store.js";
import { FlakyStore } from "./helpers/flaky-store.js";
import {
  StoreLockedError,
  type NewJob,
  type Store,
} from "../src/store/store.js";

const WINDOW = 60_000;

let dir = "";
let lines: string[] = [];
const logger = createLogger({ write: (l) => lines.push(l) });

beforeEach(async () => {
  dir = await mkdtemp(join(tmpdir(), "github-app-store-"));
  lines = [];
});

afterEach(async () => {
  await rm(dir, { recursive: true, force: true });
});

function job(id: string, created = 0): NewJob {
  return {
    id,
    kind: "github_event",
    created_at: created,
    data: { n: id },
    progress: {},
  };
}

type Factory = (clock: FakeClock) => { open: () => Store };

const factories: [string, Factory][] = [
  [
    "FileStore",
    (clock) => ({
      open: () => new FileStore({ dir, clock, windowMs: WINDOW, logger }),
    }),
  ],
  [
    "MemoryStore",
    (clock) => {
      const backing = new MemoryBacking();
      return { open: () => new MemoryStore(backing, clock, WINDOW) };
    },
  ],
];

describe.each(factories)("%s", (_name, factory) => {
  it("keeps jobs in creation order and survives a reopen", async () => {
    const clock = new FakeClock();
    const f = factory(clock);
    const store = f.open();
    await store.open();
    for (const id of ["c", "a", "b"])
      expect(
        await store.admit({
          seenKey: `k-${id}`,
          status: 202,
          job: job(id),
          maxJobs: 10,
        }),
      ).toEqual({ kind: "accepted" });
    expect(store.jobs().map((j) => j.id)).toEqual(["c", "a", "b"]);
    const first = store.jobs()[0];
    if (first === undefined) throw new Error("no job");
    first.progress.step = "done";
    await store.saveJob(first);
    await store.removeJob("a");
    await store.update((s) => {
      s.threads["k#1"] = { thread_id: "t", channel_id: "c" };
    });
    await store.close();
    const again = f.open();
    await again.open();
    expect(again.jobs().map((j) => [j.id, j.progress])).toEqual([
      ["c", { step: "done" }],
      ["b", {}],
    ]);
    expect(again.state().threads["k#1"]).toEqual({
      thread_id: "t",
      channel_id: "c",
    });
    expect(
      await again.admit({
        seenKey: "k-c",
        status: 202,
        job: job("d"),
        maxJobs: 10,
      }),
    ).toEqual({
      kind: "duplicate",
      status: 202,
    });
    expect(
      (
        await again.admit({
          seenKey: "k-new",
          status: 202,
          job: job("e"),
          maxJobs: 10,
        })
      ).kind,
    ).toBe("accepted");
    expect(again.jobs().map((j) => j.id)).toEqual(["c", "b", "e"]);
    await again.close();
  });

  it("returns the next job in creation order with nextJob, also after a reopen", async () => {
    const clock = new FakeClock();
    const f = factory(clock);
    const store = f.open();
    await store.open();
    expect(store.nextJob()).toBeUndefined();
    for (const id of ["c", "a", "b"])
      await store.admit({
        seenKey: id,
        status: 202,
        job: job(id, 7),
        maxJobs: 10,
      });
    const next = store.nextJob();
    expect(next?.id).toBe("c");
    expect(store.queueStats()).toEqual({ jobs: 3, oldestCreatedAt: 7 });
    // A copy: changing it does not change the queue.
    if (next === undefined) throw new Error("no job");
    next.progress.x = 1;
    expect(store.nextJob()?.progress).toEqual({});
    await store.saveJob({ ...next, progress: { y: 2 } });
    expect(store.nextJob()?.id).toBe("c");
    await store.removeJob("c");
    expect(store.nextJob()?.id).toBe("a");
    await store.close();
    expect(store.isOpen()).toBe(false);
    const again = f.open();
    await again.open();
    expect(again.isOpen()).toBe(true);
    expect(again.nextJob()?.id).toBe("a");
    await again.close();
  });

  it("refuses a job above max_jobs", async () => {
    const store = factory(new FakeClock()).open();
    await store.open();
    await store.admit({ seenKey: "1", status: 202, job: job("1"), maxJobs: 1 });
    expect(
      await store.admit({
        seenKey: "2",
        status: 202,
        job: job("2"),
        maxJobs: 1,
      }),
    ).toEqual({ kind: "full" });
    expect(
      await store.admit({ seenKey: "3", status: 204, maxJobs: 1 }),
    ).toEqual({ kind: "accepted" });
    await store.close();
  });

  it("prunes seen identifiers, created objects and drafts after the window, never the thread map", async () => {
    const clock = new FakeClock();
    const store = factory(clock).open();
    await store.open();
    await store.admit({ seenKey: "old", status: 204, maxJobs: 10 });
    await store.update((s) => {
      s.created["issue:x:1"] = clock.now();
      s.drafts.d = {
        id: "d",
        thread_id: "t",
        channel_id: "c",
        card_message_id: "m",
        title: "x",
        repositories: ["x"],
        created_at: clock.now(),
      };
      s.threads["x#1"] = { thread_id: "t", channel_id: "c" };
      s.thread_keys.t = "x#1";
    });
    await clock.advance(WINDOW + 1);
    // A known identifier past the window is no duplicate any more.
    expect(
      (await store.admit({ seenKey: "old", status: 204, maxJobs: 10 })).kind,
    ).toBe("accepted");
    await store.update(() => undefined);
    const state = store.state();
    expect(state.created).toEqual({});
    expect(state.drafts).toEqual({});
    expect(state.threads).toEqual({
      "x#1": { thread_id: "t", channel_id: "c" },
    });
    expect(state.thread_keys).toEqual({ t: "x#1" });
    await store.close();
  });

  it("restores the seen key of a job whose state write was lost", async () => {
    const clock = new FakeClock();
    const f = factory(clock);
    const store = f.open();
    await store.open();
    await store.admit({
      seenKey: "first",
      status: 202,
      job: job("1"),
      maxJobs: 10,
    });
    await store.update((s) => {
      delete s.seen.first;
    });
    await store.close();
    const again = f.open();
    await again.open();
    expect(again.state().seen.first).toEqual({ at: 0, status: 202 });
    await again.close();
  });
});

describe("the worker", () => {
  it("takes the next job with nextJob, never with a sorted copy of the whole queue", async () => {
    class NoListStore extends MemoryStore {
      override jobs(): never {
        throw new Error("the worker must not list the queue");
      }
    }
    const store = new NoListStore(new MemoryBacking(), new FakeClock(), WINDOW);
    await store.open();
    await store.admit({
      seenKey: "1",
      status: 202,
      job: job("1"),
      maxJobs: 10,
    });
    await store.admit({
      seenKey: "2",
      status: 202,
      job: job("2"),
      maxJobs: 10,
    });
    const ran: string[] = [];
    const worker = new Worker({
      store,
      run: (j) => {
        ran.push(j.id);
        return Promise.resolve("done");
      },
      clock: new FakeClock(),
      pauseMs: 10,
      logger,
    });
    worker.start();
    await worker.idle();
    await worker.stop();
    expect(ran).toEqual(["1", "2"]);
    expect(lines.filter((l) => l.includes("worker.failed"))).toEqual([]);
    await store.close();
  });
});

describe("admit after a failed state write", () => {
  it("takes the job back, so the queue, the sequence and a redelivery stay consistent", async () => {
    const store = new FlakyStore(new FakeClock(), WINDOW);
    await store.open();
    store.failStateWrites.add(1);
    await expect(
      store.admit({ seenKey: "a", status: 202, job: job("1"), maxJobs: 10 }),
    ).rejects.toMatchObject({ name: "StoreError", code: "ENOSPC" });
    expect(store.jobs()).toEqual([]);
    expect(store.backing.jobs.size).toBe(0);
    expect(store.state().seen.a).toBeUndefined();
    // The sender's redelivery is admitted once, with the first free sequence number.
    expect(
      (
        await store.admit({
          seenKey: "a",
          status: 202,
          job: job("2"),
          maxJobs: 10,
        })
      ).kind,
    ).toBe("accepted");
    expect(store.jobs().map((j) => [j.id, j.seq])).toEqual([["2", 1]]);
    await store.close();
  });
});

describe("FileStore", () => {
  it("writes files with mode 0600 in directories with mode 0700", async () => {
    const store = new FileStore({
      dir,
      clock: new FakeClock(),
      windowMs: WINDOW,
      logger,
    });
    await store.open();
    await store.admit({
      seenKey: "1",
      status: 202,
      job: job("1"),
      maxJobs: 10,
    });
    expect((await stat(join(dir, "state.json"))).mode & 0o777).toBe(0o600);
    expect((await stat(join(dir, "lock"))).mode & 0o777).toBe(0o600);
    expect((await stat(join(dir, "jobs"))).mode & 0o777).toBe(0o700);
    for (const name of await readdir(join(dir, "jobs")))
      expect((await stat(join(dir, "jobs", name))).mode & 0o777).toBe(0o600);
    await store.close();
  });

  it("writes atomically: no temporary file stays, an interrupted one is dropped at open", async () => {
    await writeAtomic(dir, join(dir, "x.json"), "{}");
    expect(await readdir(dir)).toEqual(["x.json"]);
    const store = new FileStore({
      dir,
      clock: new FakeClock(),
      windowMs: WINDOW,
      logger,
    });
    await store.open();
    await writeFile(join(dir, "jobs", "000000000001.json.tmp-x"), "{", {
      mode: 0o600,
    });
    await store.close();
    await store.open();
    expect(await readdir(join(dir, "jobs"))).toEqual([]);
    await store.close();
  });

  const fileStore = (): FileStore =>
    new FileStore({ dir, clock: new FakeClock(), windowMs: WINDOW, logger });

  it("writes the schema version into state.json and reads a state without one", async () => {
    const store = fileStore();
    await store.open();
    await store.update((s) => {
      s.threads["x#1"] = { thread_id: "t", channel_id: "c" };
    });
    await store.close();
    const written = JSON.parse(
      await readFile(join(dir, "state.json"), "utf8"),
    ) as Record<string, unknown>;
    expect(written.version).toBe(1);
    // A state written before the version field existed is version 1.
    delete written.version;
    await writeFile(join(dir, "state.json"), JSON.stringify(written), {
      mode: 0o600,
    });
    const again = fileStore();
    await again.open();
    expect(again.state().threads["x#1"]).toEqual({
      thread_id: "t",
      channel_id: "c",
    });
    expect("version" in again.state()).toBe(false);
    await again.close();
  });

  it.each([
    [
      "an unknown version",
      { version: 2 },
      "state.json cannot be read: schema version 2 is unknown; this app reads version 1",
    ],
    [
      "a member of another shape",
      { seen: { k: { at: "yesterday", status: 202 } } },
      "state.json cannot be read: the member seen does not have the shape of schema version 1",
    ],
    [
      "a missing member",
      { next_seq: undefined },
      "state.json cannot be read: the member next_seq does not have the shape of schema version 1",
    ],
  ])(
    "refuses a state with %s and releases the lock",
    async (_name, change, message) => {
      const valid = {
        version: 1,
        threads: {},
        thread_keys: {},
        drafts: {},
        created: {},
        seen: {},
        next_seq: 1,
      };
      await writeFile(
        join(dir, "state.json"),
        JSON.stringify({ ...valid, ...change }),
        { mode: 0o600 },
      );
      const store = fileStore();
      const failure = store.open();
      await expect(failure).rejects.toBeInstanceOf(StoreFormatError);
      await expect(failure).rejects.toThrow(message);
      expect(await readdir(dir)).not.toContain("lock");
    },
  );

  it("refuses a state.json that is no JSON", async () => {
    await writeFile(join(dir, "state.json"), "{", { mode: 0o600 });
    await expect(fileStore().open()).rejects.toThrow(
      "state.json cannot be read: it is no valid JSON",
    );
  });

  it("sets a faulty job file aside with a Warn line and starts with the other jobs", async () => {
    const store = fileStore();
    await store.open();
    await store.admit({
      seenKey: "1",
      status: 202,
      job: job("1"),
      maxJobs: 10,
    });
    await store.admit({
      seenKey: "2",
      status: 202,
      job: job("2"),
      maxJobs: 10,
    });
    await store.close();
    await writeFile(join(dir, "jobs", "000000000001.json"), "{", {
      mode: 0o600,
    });
    await writeFile(
      join(dir, "jobs", "000000000009.json"),
      JSON.stringify({ id: "9", seq: "nine" }),
      { mode: 0o600 },
    );
    const again = fileStore();
    await again.open();
    expect(again.jobs().map((j) => j.id)).toEqual(["2"]);
    expect((await readdir(join(dir, "jobs"))).sort()).toEqual([
      "000000000001.json.faulty",
      "000000000002.json",
      "000000000009.json.faulty",
    ]);
    const warnings = lines
      .map((l) => JSON.parse(l) as Record<string, unknown>)
      .filter((l) => l.msg === "store.job.set_aside");
    expect(warnings.map((w) => [w.level, w.reason]).sort()).toEqual([
      ["warn", "invalid_json"],
      ["warn", "invalid_shape"],
    ]);
    await again.close();
    // The file set aside is not read again.
    lines = [];
    const third = fileStore();
    await third.open();
    expect(third.jobs().map((j) => j.id)).toEqual(["2"]);
    expect(lines.filter((l) => l.includes("store.job.set_aside"))).toEqual([]);
    await third.close();
  });

  it("removes temporary files of a failed state write at open", async () => {
    await writeFile(join(dir, "state.json.tmp-0198a4f2"), "{", { mode: 0o600 });
    await writeFile(join(dir, "other.tmp-keep"), "x", { mode: 0o600 });
    const store = fileStore();
    await store.open();
    expect((await readdir(dir)).sort()).toEqual([
      "jobs",
      "lock",
      "other.tmp-keep",
    ]);
    await store.close();
  });

  it("refuses a second store on a directory locked by a live process", async () => {
    const first = new FileStore({
      dir,
      clock: new FakeClock(),
      windowMs: WINDOW,
      logger,
    });
    await first.open();
    const second = new FileStore({
      dir,
      clock: new FakeClock(),
      windowMs: WINDOW,
      logger,
    });
    await expect(second.open()).rejects.toBeInstanceOf(StoreLockedError);
    // The live lock stays where it was, and no claimed copy is left behind.
    expect(await readFile(join(dir, "lock"), "utf8")).toBe(String(process.pid));
    expect((await readdir(dir)).filter((n) => n.includes(".claim-"))).toEqual(
      [],
    );
    await first.close();
    await second.open();
    await second.close();
  });

  it("never moves a live lock aside, also with concurrent starts", async () => {
    const holder = new FileStore({
      dir,
      clock: new FakeClock(),
      windowMs: WINDOW,
      logger,
    });
    await holder.open();
    for (let round = 0; round < 20; round++) {
      const starts = [1, 2, 3].map(() =>
        new FileStore({
          dir,
          clock: new FakeClock(),
          windowMs: WINDOW,
          logger,
        }).open(),
      );
      const outcomes = await Promise.allSettled(starts);
      expect(outcomes.every((o) => o.status === "rejected")).toBe(true);
      expect(await readFile(join(dir, "lock"), "utf8")).toBe(
        String(process.pid),
      );
    }
    expect((await readdir(dir)).filter((n) => n.includes(".claim-"))).toEqual(
      [],
    );
    await holder.close();
  });

  it("opens exactly one of several concurrent starts on a fresh directory", async () => {
    for (let round = 0; round < 20; round++) {
      const fresh = await mkdtemp(join(tmpdir(), "github-app-race-"));
      try {
        const stores = [1, 2, 3].map(
          () =>
            new FileStore({
              dir: fresh,
              clock: new FakeClock(),
              windowMs: WINDOW,
              logger,
            }),
        );
        const outcomes = await Promise.allSettled(stores.map((s) => s.open()));
        expect(outcomes.filter((o) => o.status === "fulfilled")).toHaveLength(
          1,
        );
        await Promise.all(stores.map((s) => s.close()));
      } finally {
        await rm(fresh, { recursive: true, force: true });
      }
    }
  });

  it("takes over a stale lock only under the takeover mutex", async () => {
    const child = spawn(process.execPath, ["-e", ""], { stdio: "ignore" });
    const dead = child.pid ?? 0;
    await new Promise((resolve) => child.once("exit", resolve));
    // A live mutex (the parent of this process holds it): no takeover, the lock stays.
    await writeFile(join(dir, "lock"), String(dead), { mode: 0o600 });
    await writeFile(join(dir, "lock.takeover"), String(process.ppid), {
      mode: 0o600,
    });
    const first = new FileStore({
      dir,
      clock: new FakeClock(),
      windowMs: WINDOW,
      logger,
    });
    await expect(first.open()).rejects.toBeInstanceOf(StoreLockedError);
    expect(await readFile(join(dir, "lock"), "utf8")).toBe(String(dead));
    // A mutex left by a start that died during a takeover is removed and the lock taken over.
    await writeFile(join(dir, "lock.takeover"), String(dead), { mode: 0o600 });
    const second = new FileStore({
      dir,
      clock: new FakeClock(),
      windowMs: WINDOW,
      logger,
    });
    await second.open();
    expect(await readFile(join(dir, "lock"), "utf8")).toBe(String(process.pid));
    expect((await readdir(dir)).filter((n) => n.startsWith("lock"))).toEqual([
      "lock",
    ]);
    await second.close();
  });

  it("takes over a lock with the own PID that no store of this process holds", async () => {
    // A container restarted after a kill may get the PID of the process that left the lock.
    await writeFile(join(dir, "lock"), String(process.pid), { mode: 0o600 });
    const store = new FileStore({
      dir,
      clock: new FakeClock(),
      windowMs: WINDOW,
      logger,
    });
    await store.open();
    expect(lines.filter((l) => l.includes("stale_lock"))).toHaveLength(1);
    await store.close();
  });

  it("takes over a lock whose process is gone with a Warn line", async () => {
    // The PID of a process that ran and ended: no longer alive.
    const child = spawn(process.execPath, ["-e", ""], { stdio: "ignore" });
    const pid = child.pid ?? 0;
    await new Promise((resolve) => child.once("exit", resolve));
    expect(processAlive(pid)).toBe(false);
    expect(processAlive(process.pid)).toBe(true);
    expect(processAlive(-1)).toBe(false);
    await writeFile(join(dir, "lock"), String(pid), { mode: 0o600 });
    const store = new FileStore({
      dir,
      clock: new FakeClock(),
      windowMs: WINDOW,
      logger,
    });
    await store.open();
    expect(lines.filter((l) => l.includes("stale_lock"))).toHaveLength(1);
    await store.close();
  });
});
