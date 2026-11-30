// SPDX-License-Identifier: Apache-2.0
/**
 * Small value helpers shared by the REST tolerance layer, the gateway, the webhook verifier and
 * the key caches. Browser-safe: no Node.js module.
 *
 * @internal
 * @module
 */

/**
 * A UUID in its text form, either case (docs/spec/06-api.md 2).
 *
 * @internal
 */
export const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/**
 * Returns whether a value is a non-null object that is not an array.
 *
 * @param value - The value.
 * @returns Whether it is a record.
 * @internal
 */
export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/**
 * `JSON.parse` reviver of the tolerance rule "no null" (docs/spec/06-api.md 2, 04 15.1): a
 * member whose value is `null` is dropped (returning `undefined` deletes it); `null` items of an
 * array stay, because only members can be absent.
 *
 * @param this - The object or array that holds the value.
 * @param _key - The member name or array index.
 * @param value - The parsed value.
 * @returns The value, or `undefined` for a `null` member.
 * @internal
 */
export function withoutNullMembers(
  this: unknown,
  _key: string,
  value: unknown,
): unknown {
  return value === null && !Array.isArray(this) ? undefined : value;
}

/**
 * Returns the `max-age` of a `Cache-Control` header in milliseconds.
 *
 * The rule of RFC 9111 5.2.2.1: `max-age` takes delta-seconds, a non-negative integer, also in
 * the quoted form a recipient accepts (RFC 9111 5.2). A missing directive, a missing value or
 * any other form (a fraction, a sign) gives `undefined`, so the caller keeps its own default
 * (`agent.jwks_max_age`, docs/spec/09-agents.md 4.5).
 *
 * @param cacheControl - The header value, or `null` when absent.
 * @returns The age in milliseconds, or `undefined`.
 * @internal
 */
export function maxAgeMs(cacheControl: string | null): number | undefined {
  for (const directive of (cacheControl ?? "").split(",")) {
    const trimmed = directive.trim();
    const at = trimmed.indexOf("=");
    const name = at < 0 ? trimmed : trimmed.slice(0, at);
    if (name.trim().toLowerCase() !== "max-age") continue;
    if (at < 0) return undefined;
    const value = trimmed.slice(at + 1).trim();
    const seconds = /^"(.*)"$/.exec(value)?.[1] ?? value;
    return /^\d+$/.test(seconds) ? Number(seconds) * 1000 : undefined;
  }
  return undefined;
}
