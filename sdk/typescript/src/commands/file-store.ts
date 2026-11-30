// SPDX-License-Identifier: Apache-2.0
/**
 * The durable command store: the agent's own commands of the last reconciliation in one private
 * JSON file, usually `<stateDir>/commands.json`. Node.js only.
 *
 * @module
 */

import { basename, dirname, resolve } from "node:path";

import {
  TMP_PREFIX,
  openPrivateDirectory,
  readPrivateFile,
  writePrivateFile,
} from "../internal/private-file.js";
import type { CommandStore } from "./registry.js";

/**
 * A {@link CommandStore} in one JSON file of mode `0600` in a directory of mode `0700`, written
 * crash-safe like the inbox and outbox stores. With it, a command the agent registered in a
 * channel it no longer serves is still removed by the next reconciliation after a restart.
 *
 * @example
 * ```ts
 * const store = new FileCommandStore(join(stateDir, "commands.json"));
 * await reconcileCommands(api, agentId, declared, { store });
 * ```
 */
export class FileCommandStore implements CommandStore {
  /** The store file. */
  readonly path: string;
  private readonly directory: string;
  private readonly name: string;

  /**
   * Creates the store; the file is read on first use.
   *
   * @param path - The store file.
   */
  constructor(path: string) {
    this.path = path;
    this.directory = dirname(resolve(path));
    this.name = basename(path);
  }

  /**
   * Returns the recorded commands.
   *
   * @returns Name to command ID; empty when the file does not exist yet.
   * @throws `Error` when the directory or the file is refused or the file is not such a record.
   */
  async load(): Promise<Readonly<Record<string, string>>> {
    await this.open();
    const text = await readPrivateFile(this.path);
    if (text === undefined) return {};
    const data = JSON.parse(text) as unknown;
    if (
      typeof data !== "object" ||
      data === null ||
      Array.isArray(data) ||
      Object.values(data).some((v) => typeof v !== "string")
    )
      throw new Error("command store has an unknown format");
    return data as Record<string, string>;
  }

  /**
   * Replaces the record durably.
   *
   * @param commands - Name to command ID of every own command now.
   * @returns A promise that resolves when written.
   * @throws `Error` when the write fails.
   */
  async save(commands: Readonly<Record<string, string>>): Promise<void> {
    await this.open();
    await writePrivateFile(
      this.directory,
      this.name,
      JSON.stringify({ ...commands }),
    );
  }

  private async open(): Promise<void> {
    await openPrivateDirectory(this.directory, (name) =>
      name.startsWith(`${TMP_PREFIX}${this.name}-`),
    );
  }
}
