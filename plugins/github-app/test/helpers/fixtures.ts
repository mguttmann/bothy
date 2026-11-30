// SPDX-License-Identifier: Apache-2.0
/**
 * Webhook payloads for the tests (brief M2-49 Design note 17): minimal files under
 * `test/fixtures/github/` with the members the app reads and the values of the examples of the
 * GitHub webhook documentation (see `test/fixtures/README.md`), one per event and action, changed
 * by a test only in repository name, numbers and IDs.
 *
 * @module
 */

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";

/** The repository every fixture is moved to. */
export const REPOSITORY = "example-org/widgets";

type Json = Record<string, unknown>;

/**
 * One of the minimal files of `test/fixtures/github/`.
 *
 * @param name - The file name without `.json`.
 * @returns The payload.
 */
export function localExample(name: string): Json {
  const dir = join(dirname(import.meta.dirname), "fixtures", "github");
  return JSON.parse(readFileSync(join(dir, `${name}.json`), "utf8")) as Json;
}

function member(value: Json, key: string): Json {
  const inner = value[key];
  if (typeof inner !== "object" || inner === null)
    throw new Error(`fixture without ${key}`);
  return inner as Json;
}

/** The changes a test may make to an example: repository, numbers and IDs. */
export interface Retarget {
  /** `<owner>/<name>`; default {@link REPOSITORY}. */
  readonly repository?: string | undefined;
  /** The issue or pull request number. */
  readonly number?: number | undefined;
  /** The comment ID of `issue_comment`. */
  readonly commentId?: number | undefined;
}

/**
 * Moves an example to another repository, number and comment ID; `html_url` values follow.
 *
 * @param payload - A copy of an example.
 * @param target - The new repository, number and comment ID.
 * @returns The same object, changed.
 */
export function retarget(payload: Json, target: Retarget = {}): Json {
  const repository = target.repository ?? REPOSITORY;
  const [owner = "", name = ""] = repository.split("/");
  const repo = member(payload, "repository");
  const oldName = String(repo.full_name);
  repo.full_name = repository;
  repo.name = name;
  if (typeof repo.owner === "object" && repo.owner !== null)
    (repo.owner as Json).login = owner;
  const item =
    (payload.issue as Json | undefined) ??
    (payload.pull_request as Json | undefined);
  if (item !== undefined) {
    const oldNumber = Number(item.number);
    const number = target.number ?? oldNumber;
    item.number = number;
    if (typeof payload.number === "number") payload.number = number;
    if (payload.pull_request !== undefined && payload.issue === undefined)
      (payload.pull_request as Json).number = number;
    const move = (url: unknown): unknown =>
      typeof url === "string"
        ? url
            .replace(oldName, repository)
            .replace(
              new RegExp(`/(issues|pull)/${String(oldNumber)}(?=$|#|/)`),
              `/$1/${String(number)}`,
            )
        : url;
    item.html_url = move(item.html_url);
    for (const key of ["comment", "review"]) {
      const inner = payload[key] as Json | undefined;
      if (inner !== undefined) inner.html_url = move(inner.html_url);
    }
  }
  const comment = payload.comment as Json | undefined;
  if (comment !== undefined && target.commentId !== undefined) {
    comment.id = target.commentId;
    comment.html_url = String(comment.html_url).replace(
      /#issuecomment-\d+$/,
      `#issuecomment-${String(target.commentId)}`,
    );
  }
  return payload;
}

/**
 * A payload of `event` and `action` moved to the target: the file `<event>.<action>.json` of
 * `test/fixtures/github/` (`ping.json` for `ping`).
 *
 * @param event - The `X-GitHub-Event`.
 * @param action - The `action` (`closed.merged` and `created.pull_request` name the variants);
 *   ignored for `ping`.
 * @param target - Repository, number and comment ID.
 * @returns The payload.
 * @throws `Error` when no file holds that event and action.
 */
export function fixture(
  event: string,
  action: string,
  target: Retarget = {},
): Json {
  return retarget(
    localExample(event === "ping" ? "ping" : `${event}.${action}`),
    target,
  );
}
