// SPDX-License-Identifier: Apache-2.0
/**
 * `FileStore`: the `Store` in `github_app.state_dir` (brief M2-49 Design note 8).
 *
 * `state.json` holds the state with its schema version ({@link STATE_VERSION}) and
 * `jobs/<seq>.json` one job each. Every write goes to a temporary file, is synced, renamed over the
 * target and followed by a sync of the directory; files have mode `0600`, directories `0700`. At
 * load the state must have a known version and the shape of the state (else
 * {@link StoreFormatError}), a job file that cannot be read as a job is renamed with the suffix
 * {@link FAULTY_SUFFIX} and logged instead of stopping the start, and temporary files of an
 * interrupted write are removed. The file `lock` keeps a second store away: it is
 * created atomically with the PID inside (a temporary file linked to the name, so it is never
 * seen empty), a second store of the same process is refused before any file is touched, and a
 * lock whose PID is not alive is taken over with a Warn line only under the takeover mutex
 * `lock.takeover`, so a live lock is never removed (docs/decisions.d/M2-49.md D-M2-49-7).
 *
 * @example
 * ```ts
 * const store = new FileStore({ dir, clock, windowMs, logger });
 * await store.open(); // StoreLockedError when another process runs on dir
 * ```
 *
 * @module
 */

import { randomUUID } from "node:crypto";
import {
  link,
  mkdir,
  open,
  readFile,
  readdir,
  rename,
  unlink,
} from "node:fs/promises";
import { join } from "node:path";

import type { Clock, Logger } from "bothy-sdk";

import {
  StoreBase,
  StoreLockedError,
  type JobRecord,
  type Loaded,
  type StateData,
} from "./store.js";

/** The schema version `state.json` is written with; a file without one is version 1. */
export const STATE_VERSION = 1;
/** The suffix a job file that cannot be read as a job is renamed with. */
export const FAULTY_SUFFIX = ".faulty";

const STATE_FILE = "state.json";
const JOBS_DIR = "jobs";
const LOCK_FILE = "lock";
const TEMP_MARK = ".tmp-";
// The lock files the stores of this process hold, so a lock with the own PID is told apart
// from one an earlier process with the same PID left behind.
const OWN_LOCKS = new Set<string>();
const TAKEOVER_SUFFIX = ".takeover";

/** `state.json` has an unknown schema version or not the shape of the state. */
export class StoreFormatError extends Error {
  /**
   * Creates the error.
   *
   * @param detail - What is wrong, naming members and versions, never values.
   */
  constructor(detail: string) {
    super(`state.json cannot be read: ${detail}`);
    this.name = "StoreFormatError";
  }
}

/** Options of {@link FileStore}. */
export interface FileStoreOptions {
  /** The state directory (created and checked by `prepareStateDir`). */
  readonly dir: string;
  /** Source of `now`. */
  readonly clock: Pick<Clock, "now">;
  /** `github_app.dedupe_window` in milliseconds. */
  readonly windowMs: number;
  /** Receives the Warn line of a lock take-over. */
  readonly logger: Logger;
}

/**
 * Reports whether a process with this PID runs (a signal 0 reaches it or is refused for lack of
 * rights).
 *
 * @param pid - The PID.
 * @returns `true` when the process is alive.
 */
export function processAlive(pid: number): boolean {
  if (!Number.isSafeInteger(pid) || pid <= 0) return false;
  try {
    process.kill(pid, 0);
    return true;
  } catch (err) {
    return (err as NodeJS.ErrnoException).code === "EPERM";
  }
}

function ignoreMissing(err: unknown): void {
  if ((err as NodeJS.ErrnoException).code !== "ENOENT") throw err;
}

/**
 * Reads the PID of a lock file.
 *
 * @param path - The file.
 * @returns The PID, `NaN` for unreadable content, `undefined` when the file is gone.
 */
async function readPid(path: string): Promise<number | undefined> {
  try {
    return Number((await readFile(path, "utf8")).trim());
  } catch (err) {
    ignoreMissing(err);
    return undefined;
  }
}

async function syncDir(dir: string): Promise<void> {
  const handle = await open(dir, "r");
  try {
    await handle.sync();
  } finally {
    await handle.close();
  }
}

/**
 * Writes `content` to `file` atomically: temporary file, sync, rename, sync of the directory.
 *
 * @param dir - The directory of the file.
 * @param file - The target path.
 * @param content - The new content.
 */
export async function writeAtomic(
  dir: string,
  file: string,
  content: string,
): Promise<void> {
  const temp = `${file}${TEMP_MARK}${randomUUID()}`;
  const handle = await open(temp, "wx", 0o600);
  try {
    await handle.writeFile(content, "utf8");
    await handle.sync();
  } finally {
    await handle.close();
  }
  await rename(temp, file);
  await syncDir(dir);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isString(value: unknown): value is string {
  return typeof value === "string";
}

function isTime(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function recordOf(
  value: unknown,
  check: (member: unknown) => boolean,
): boolean {
  return isRecord(value) && Object.values(value).every(check);
}

function isThread(value: unknown): boolean {
  return (
    isRecord(value) && isString(value.thread_id) && isString(value.channel_id)
  );
}

function isDraft(value: unknown): boolean {
  return (
    isThread(value) &&
    isRecord(value) &&
    isString(value.id) &&
    isString(value.card_message_id) &&
    isString(value.title) &&
    Array.isArray(value.repositories) &&
    value.repositories.every(isString) &&
    isTime(value.created_at)
  );
}

function isSeen(value: unknown): boolean {
  return isRecord(value) && isTime(value.at) && Number.isInteger(value.status);
}

/**
 * Checks the content of `state.json`: a known schema version and the shape of the state.
 *
 * @param raw - The parsed file.
 * @returns The state without the version member.
 * @throws {@link StoreFormatError} for an unknown version or another shape.
 */
export function parseState(raw: unknown): StateData {
  if (!isRecord(raw)) throw new StoreFormatError("it is not a JSON object");
  const { version = STATE_VERSION, ...state } = raw;
  if (version !== STATE_VERSION)
    throw new StoreFormatError(
      `schema version ${typeof version === "number" ? String(version) : "of another type"} is unknown; this app reads version ${String(STATE_VERSION)}`,
    );
  const checks: [string, boolean][] = [
    ["threads", recordOf(state.threads, isThread)],
    ["thread_keys", recordOf(state.thread_keys, isString)],
    ["drafts", recordOf(state.drafts, isDraft)],
    ["created", recordOf(state.created, isTime)],
    ["seen", recordOf(state.seen, isSeen)],
    [
      "next_seq",
      Number.isSafeInteger(state.next_seq) && (state.next_seq as number) >= 1,
    ],
  ];
  const bad = checks.find(([, ok]) => !ok);
  if (bad !== undefined)
    throw new StoreFormatError(
      `the member ${bad[0]} does not have the shape of schema version ${String(STATE_VERSION)}`,
    );
  return state as unknown as StateData;
}

/**
 * Checks the content of a job file.
 *
 * @param raw - The parsed file.
 * @returns The job, `undefined` when it does not have the shape of a job.
 */
export function parseJob(raw: unknown): JobRecord | undefined {
  if (!isRecord(raw)) return undefined;
  const ok =
    isString(raw.id) &&
    Number.isSafeInteger(raw.seq) &&
    (raw.seq as number) >= 1 &&
    isString(raw.kind) &&
    isTime(raw.created_at) &&
    (raw.seen_key === undefined || isString(raw.seen_key)) &&
    raw.data !== undefined &&
    isRecord(raw.progress);
  return ok ? (raw as unknown as JobRecord) : undefined;
}

function jobFile(seq: number): string {
  return `${String(seq).padStart(12, "0")}.json`;
}

/** A `Store` in the state directory. */
export class FileStore extends StoreBase {
  readonly #dir: string;
  readonly #jobs: string;
  readonly #logger: Logger;
  #locked = false;

  /**
   * Creates the store; nothing is read or locked before {@link FileStore.open}.
   *
   * @param options - Directory, clock, window and logger.
   */
  constructor(options: FileStoreOptions) {
    super(options.clock, options.windowMs);
    this.#dir = options.dir;
    this.#jobs = join(options.dir, JOBS_DIR);
    this.#logger = options.logger;
  }

  /**
   * Takes the lock, then loads the state and the queue.
   *
   * @throws `StoreLockedError` when a live process holds the lock.
   */
  override async open(): Promise<void> {
    await this.#lock();
    try {
      await mkdir(this.#jobs, { mode: 0o700, recursive: true });
      await super.open();
    } catch (err) {
      await this.close();
      throw err;
    }
  }

  /** Releases the lock. */
  override async close(): Promise<void> {
    await super.close();
    if (!this.#locked) return;
    this.#locked = false;
    const path = join(this.#dir, LOCK_FILE);
    OWN_LOCKS.delete(path);
    await unlink(path).catch(() => undefined);
  }

  async #lock(): Promise<void> {
    const path = join(this.#dir, LOCK_FILE);
    // A second store of this process: refused at once, before any file is touched, so two
    // starts in one process never race on the files. The entry stays while the lock is held.
    if (OWN_LOCKS.has(path)) throw new StoreLockedError();
    OWN_LOCKS.add(path);
    try {
      if (await this.#create(path)) {
        this.#locked = true;
        return;
      }
      if (this.#live(await readPid(path))) throw new StoreLockedError();
      await this.#takeOver(path);
      this.#locked = true;
    } catch (err) {
      OWN_LOCKS.delete(path);
      throw err;
    }
  }

  /**
   * Replaces a stale lock under the takeover mutex. Only a holder of the mutex removes a lock,
   * and only after it read the lock again: while the lock exists nobody else can create one,
   * so the lock it removes is the stale one it read.
   */
  async #takeOver(path: string): Promise<void> {
    const mutex = `${path}${TAKEOVER_SUFFIX}`;
    if (!(await this.#create(mutex))) {
      // A mutex left by a start that died during a takeover is removed once; a live one wins.
      if (this.#live(await readPid(mutex))) throw new StoreLockedError();
      await unlink(mutex).catch(ignoreMissing);
      if (!(await this.#create(mutex))) throw new StoreLockedError();
    }
    try {
      if (this.#live(await readPid(path))) throw new StoreLockedError();
      this.#logger.warn("store.lock.taken_over", { reason: "stale_lock" });
      await unlink(path).catch(ignoreMissing);
      if (!(await this.#create(path))) throw new StoreLockedError();
    } finally {
      await unlink(mutex).catch(ignoreMissing);
    }
  }

  /**
   * Creates `path` with the own PID atomically: the PID goes into a temporary file that is
   * linked to `path`, so the file is never seen empty.
   *
   * @returns `false` when `path` exists.
   */
  async #create(path: string): Promise<boolean> {
    const temp = `${path}${TEMP_MARK}${randomUUID()}`;
    const handle = await open(temp, "wx", 0o600);
    try {
      await handle.writeFile(String(process.pid), "utf8");
      await handle.sync();
    } finally {
      await handle.close();
    }
    try {
      await link(temp, path);
      await syncDir(this.#dir);
      return true;
    } catch (err) {
      if ((err as NodeJS.ErrnoException).code === "EEXIST") return false;
      throw err;
    } finally {
      await unlink(temp).catch(ignoreMissing);
    }
  }

  /**
   * Reports whether a lock or mutex with PID `holder` belongs to a running store. A file with
   * the own PID cannot belong to a store of this process (those are refused before any file is
   * touched), so it was left by an earlier process with the same PID, for example a container
   * restarted after a kill.
   */
  #live(holder: number | undefined): boolean {
    if (holder === undefined || holder === process.pid) return false;
    return processAlive(holder);
  }

  /** Loads what was persisted (see `StoreBase.load`). */
  protected async load(): Promise<Loaded> {
    // Temporary files of an interrupted state write were never renamed: drop them.
    for (const name of await readdir(this.#dir))
      if (name.startsWith(`${STATE_FILE}${TEMP_MARK}`))
        await unlink(join(this.#dir, name)).catch(ignoreMissing);
    let state: StateData | undefined;
    let text: string | undefined;
    try {
      text = await readFile(join(this.#dir, STATE_FILE), "utf8");
    } catch (err) {
      ignoreMissing(err);
    }
    if (text !== undefined) {
      let raw: unknown;
      try {
        raw = JSON.parse(text);
      } catch {
        throw new StoreFormatError("it is no valid JSON");
      }
      state = parseState(raw);
    }
    const jobs: JobRecord[] = [];
    for (const name of await readdir(this.#jobs)) {
      const path = join(this.#jobs, name);
      // A temporary file of an interrupted write was never renamed: drop it.
      if (name.includes(TEMP_MARK)) {
        await unlink(path).catch(() => undefined);
        continue;
      }
      if (!name.endsWith(".json")) continue;
      const job = await this.#readJob(path);
      if (job !== undefined) jobs.push(job);
    }
    return { state, jobs };
  }

  /**
   * Reads one job file. A file that is no job is renamed with {@link FAULTY_SUFFIX} (kept for
   * the operator, never loaded again) and logged, so one broken file does not stop the start.
   *
   * @returns The job, `undefined` for a file set aside.
   */
  async #readJob(path: string): Promise<JobRecord | undefined> {
    let job: JobRecord | undefined;
    let reason = "invalid_shape";
    try {
      job = parseJob(JSON.parse(await readFile(path, "utf8")));
    } catch (err) {
      if (!(err instanceof SyntaxError)) throw err;
      reason = "invalid_json";
    }
    if (job !== undefined) return job;
    await rename(path, `${path}${FAULTY_SUFFIX}`);
    await syncDir(this.#jobs);
    this.#logger.warn("store.job.set_aside", { reason });
    return undefined;
  }

  /** Writes the state (see `StoreBase.writeState`). */
  protected writeState(state: StateData): Promise<void> {
    return writeAtomic(
      this.#dir,
      join(this.#dir, STATE_FILE),
      JSON.stringify({ version: STATE_VERSION, ...state }),
    );
  }

  /** Writes one job (see `StoreBase.writeJob`). */
  protected writeJob(job: JobRecord): Promise<void> {
    return writeAtomic(
      this.#jobs,
      join(this.#jobs, jobFile(job.seq)),
      JSON.stringify(job),
    );
  }

  /** Deletes one job (see `StoreBase.deleteJob`). */
  protected async deleteJob(job: JobRecord): Promise<void> {
    await unlink(join(this.#jobs, jobFile(job.seq)));
    await syncDir(this.#jobs);
  }
}
