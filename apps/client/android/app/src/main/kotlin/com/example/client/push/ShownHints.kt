// SPDX-License-Identifier: Apache-2.0

package com.example.client.push

/**
 * The `nid`s of the gateway hints the app showed while its process ran (an in-app banner),
 * newest last, at most [LIMIT] (docs/spec/13-push-notifications.md 4.7). A hint of an urgent kind
 * that no client acknowledged in time comes again as a push with the same `nid`; when the app had
 * shown it (the acknowledgement was lost), [PushReceiver] posts no second notification for it.
 * Memory only: a new process has shown nothing.
 */
object ShownHints {
    /** The number of `nid`s kept; the oldest goes first. */
    const val LIMIT = 64

    private val nids = ArrayDeque<String>()

    /** Records that the app showed the hint [nid]. */
    @Synchronized
    fun record(nid: String) {
        if (nid.isEmpty() || nids.contains(nid)) return
        if (nids.size == LIMIT) nids.removeFirst()
        nids.addLast(nid)
    }

    /** Whether the app showed the hint [nid]. */
    @Synchronized
    fun contains(nid: String): Boolean = nids.contains(nid)

    /** Forgets every `nid`, for the tests. */
    @Synchronized
    fun clear() = nids.clear()
}
