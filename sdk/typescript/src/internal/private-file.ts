// SPDX-License-Identifier: Apache-2.0
/**
 * Private, crash-safe files: the one write path of the durable stores (the inbox store of
 * `invocation/file-store.ts`, the outbox store of `outbox/store.ts` and the command store of
 * `commands/file-store.ts`). Node.js only.
 *
 * A directory is created with mode `0700` and refused when it is a symbolic link, not a
 * directory, or open to group or others. A file is written to a temporary file of mode `0600`
 * opened with `O_CREAT | O_EXCL | O_NOFOLLOW`, flushed to disk, renamed over the target and the
 * directory flushed, so a crash leaves the old or the new content and never half of one. A
 * temporary file a crash left before its rename is deleted when the directory is opened. A file
 * is read through `O_NOFOLLOW` and refused when it is not a regular file or open to group or
 * others.
 *
 * @internal
 * @module
 */

import { randomUUID } from "node:crypto";
import { constants } from "node:fs";
import { lstat, mkdir, open, readdir, rename, unlink } from "node:fs/promises";
import { join } from "node:path";

/**
 * The name prefix of every temporary file of {@link writePrivateFile}.
 *
 * @internal
 */
export const TMP_PREFIX = ".tmp-";

const DIRECTORY_MODE = 0o700;
const FILE_MODE = 0o600;
// Group and other bits: a private file or directory is readable by its owner only.
const OPEN_TO_OTHERS = 0o077;
// The directory fsync is a durability step where the platform offers it; Windows does not.
const NO_DIRECTORY_SYNC = new Set(["EISDIR", "EPERM", "EINVAL", "EACCES"]);
const NO_FOLLOW = constants.O_NOFOLLOW ?? 0;

function openToOthers(mode: number): boolean {
  return process.platform !== "win32" && (mode & OPEN_TO_OTHERS) !== 0;
}

/**
 * Opens a private directory: creates it with mode `0700` when missing, refuses a symbolic link,
 * a non-directory or a directory open to group or others, and deletes the temporary files of
 * {@link writePrivateFile} that `isLeftover` names.
 *
 * @param directory - The directory.
 * @param isLeftover - Whether a name is a temporary file of this store that a crash left.
 * @returns The names in the directory after the cleanup.
 * @throws `Error` when the directory is refused or cannot be read.
 * @internal
 */
export async function openPrivateDirectory(
  directory: string,
  isLeftover: (name: string) => boolean,
): Promise<string[]> {
  await mkdir(directory, { recursive: true, mode: DIRECTORY_MODE });
  const info = await lstat(directory);
  if (!info.isDirectory()) throw new Error(`${directory} is not a directory`);
  if (openToOthers(info.mode))
    throw new Error(
      `${directory} must not be accessible by group or others (mode 0700)`,
    );
  const names: string[] = [];
  for (const name of await readdir(directory)) {
    // Left by a write that never reached its rename; the old file is still in place.
    if (isLeftover(name)) await unlink(join(directory, name));
    else names.push(name);
  }
  return names;
}

/**
 * Reads a private file through `O_NOFOLLOW`.
 *
 * @param path - The file.
 * @returns Its UTF-8 content, or `undefined` when it does not exist.
 * @throws `Error` when it is a symbolic link, not a regular file or open to group or others.
 * @internal
 */
export async function readPrivateFile(
  path: string,
): Promise<string | undefined> {
  let handle;
  try {
    handle = await open(path, constants.O_RDONLY | NO_FOLLOW);
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return undefined;
    throw error;
  }
  try {
    const info = await handle.stat();
    if (!info.isFile()) throw new Error(`${path} is not a regular file`);
    if (openToOthers(info.mode))
      throw new Error(
        `${path} must not be accessible by group or others (mode 0600)`,
      );
    return await handle.readFile("utf8");
  } finally {
    await handle.close();
  }
}

/**
 * Writes `text` to `directory/name` crash-safe with mode `0600`; durable when this resolves.
 *
 * The temporary file is `.tmp-<name>-<uuid>` in the same directory; a failed write deletes it.
 *
 * @param directory - A directory opened with {@link openPrivateDirectory}.
 * @param name - The file name.
 * @param text - The content.
 * @returns A promise that resolves when the file and the directory are on disk.
 * @throws `Error` when a step of the write fails.
 * @internal
 */
export async function writePrivateFile(
  directory: string,
  name: string,
  text: string,
): Promise<void> {
  const temporary = join(directory, `${TMP_PREFIX}${name}-${randomUUID()}`);
  const handle = await open(
    temporary,
    constants.O_WRONLY | constants.O_CREAT | constants.O_EXCL | NO_FOLLOW,
    FILE_MODE,
  );
  try {
    try {
      await handle.writeFile(text, "utf8");
      await handle.sync();
    } finally {
      await handle.close();
    }
    await rename(temporary, join(directory, name));
  } catch (error) {
    await unlink(temporary).catch(() => undefined);
    throw error;
  }
  await syncDirectory(directory);
}

/**
 * Flushes a directory entry to disk where the platform allows it.
 *
 * @param directory - The directory.
 * @returns A promise that resolves when flushed or when the platform cannot flush it.
 * @throws `Error` for any other failure.
 * @internal
 */
export async function syncDirectory(directory: string): Promise<void> {
  let handle;
  try {
    handle = await open(directory, constants.O_RDONLY);
    await handle.sync();
  } catch (error) {
    const code = (error as NodeJS.ErrnoException).code ?? "";
    if (!NO_DIRECTORY_SYNC.has(code)) throw error;
  } finally {
    await handle?.close();
  }
}
