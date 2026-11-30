// SPDX-License-Identifier: Apache-2.0
/**
 * The random source of the backoff jitter of the client, the gateway and the polling source.
 * Node.js only.
 *
 * @internal
 * @module
 */

import { randomInt } from "node:crypto";

// `randomInt` takes at most 2^48 - 1 as its exclusive bound.
const RANDOM_RANGE = 2 ** 48 - 1;

/**
 * Returns a uniformly distributed number in `[0, 1)` from the operating system's CSPRNG.
 *
 * @returns The number.
 * @internal
 */
export function cryptoRandom(): number {
  return randomInt(RANDOM_RANGE) / RANDOM_RANGE;
}
