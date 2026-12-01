// SPDX-License-Identifier: Apache-2.0

package com.example.client.push

import org.junit.After
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The `nid`s of the hints the app showed (13 4.7): kept, bounded, oldest first out. */
class ShownHintsTest {
    @After
    fun reset() = ShownHints.clear()

    @Test
    fun aRecordedNidIsKnown() {
        ShownHints.record("n-1")
        assertTrue(ShownHints.contains("n-1"))
        assertFalse(ShownHints.contains("n-2"))
    }

    @Test
    fun theOldestGoesFirst() {
        for (i in 0..ShownHints.LIMIT) ShownHints.record("n-$i")
        assertFalse(ShownHints.contains("n-0"))
        assertTrue(ShownHints.contains("n-1"))
        assertTrue(ShownHints.contains("n-${ShownHints.LIMIT}"))
    }

    @Test
    fun anEmptyNidIsNotRecorded() {
        ShownHints.record("")
        assertFalse(ShownHints.contains(""))
    }
}
