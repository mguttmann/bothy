// SPDX-License-Identifier: Apache-2.0
/**
 * Serialization of asynchronous work, the one helper behind every lock of the SDK (the
 * `asyncio.Lock` of the Python SDK). Browser-safe: no Node.js module.
 *
 * @internal
 * @module
 */

/**
 * Runs tasks one at a time in call order; a failed task does not hold back the next one.
 *
 * @internal
 */
export class Serial {
  private tail: Promise<unknown> = Promise.resolve();

  /**
   * Runs `task` after every task queued before it has settled.
   *
   * @param task - The work.
   * @returns The outcome of `task`.
   */
  run<T>(task: () => Promise<T>): Promise<T> {
    const result = this.tail.then(task, task);
    this.tail = result.catch(() => undefined);
    return result;
  }

  /**
   * Waits until every task queued so far has settled.
   *
   * @returns A promise that never rejects.
   */
  async idle(): Promise<void> {
    await this.tail.catch(() => undefined);
  }
}

/**
 * One {@link Serial} per key: tasks of one key run one at a time, different keys in parallel.
 * A key is forgotten once its last task has settled.
 *
 * @internal
 */
export class KeyedSerial<K> {
  private readonly tails = new Map<K, Promise<unknown>>();

  /**
   * Runs `task` after every task of `key` queued before it has settled.
   *
   * @param key - The key, for example a thread ID.
   * @param task - The work.
   * @returns The outcome of `task`.
   */
  run<T>(key: K, task: () => Promise<T>): Promise<T> {
    const previous = this.tails.get(key) ?? Promise.resolve();
    const result = previous.then(task, task);
    const settled = result.catch(() => undefined);
    this.tails.set(key, settled);
    void settled.then(() => {
      if (this.tails.get(key) === settled) this.tails.delete(key);
    });
    return result;
  }
}
