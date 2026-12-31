// SPDX-License-Identifier: Apache-2.0

package com.example.client

import android.database.Cursor
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.io.OutputStream
import java.lang.reflect.Proxy

/**
 * The document the save dialog returned (docs/decisions.d/FIX-PHONE-SAVE-AS.md FPSA/8): it is
 * deleted only when it is known to be empty, because it may be a file of the person.
 */
class FileDialogsTest {
    @get:Rule
    val folder = TemporaryFolder()

    private lateinit var file: File

    @Before
    fun createFile() {
        file = folder.newFile("photo.png").apply { writeBytes(byteArrayOf(1, 2, 3)) }
    }

    private class FakeDocument(
        private val sizeBefore: () -> Long?,
        private val stream: () -> OutputStream? = { ByteArrayOutputStream() },
    ) : ChosenDocument {
        var deleted = false
        var opened = false
            private set

        override fun size(): Long? {
            check(!opened) { "opening cuts the document, the size must be read before" }
            return sizeBefore()
        }

        override fun open(): OutputStream? {
            opened = true
            return stream()
        }

        override fun delete() {
            deleted = true
        }
    }

    private val brokenStream =
        object : OutputStream() {
            override fun write(b: Int) = throw IOException()
        }

    private fun failedWrite(document: FakeDocument): Boolean {
        val error = assertThrows(FlutterError::class.java) { document.write(file) }
        assertEquals("failed", error.code)
        return document.deleted
    }

    @Test
    fun aWrittenDocumentHoldsTheFileAndStays() {
        val sink = ByteArrayOutputStream()
        val document = FakeDocument({ 0 }, { sink })
        document.write(file)
        assertArrayEquals(file.readBytes(), sink.toByteArray())
        assertFalse(document.deleted)
    }

    @Test
    fun aNewDocumentGoesAfterAWriteError() {
        assertTrue(failedWrite(FakeDocument({ 0 }, { brokenStream })))
    }

    @Test
    fun anExistingDocumentStaysAfterAnError() {
        assertFalse(failedWrite(FakeDocument({ 7 }, { throw SecurityException() })))
        assertFalse(failedWrite(FakeDocument({ 7 }, { null })))
        assertFalse(failedWrite(FakeDocument({ 7 }, { brokenStream })))
    }

    @Test
    fun aMissingSourceLeavesTheDocumentUncut() {
        assertTrue(file.delete())
        val document = FakeDocument({ 7 })
        assertFalse(failedWrite(document))
        assertFalse(document.opened)
        assertTrue(failedWrite(FakeDocument({ 0 })))
    }

    @Test
    fun aDocumentOfUnknownSizeStaysAfterAnError() {
        assertFalse(failedWrite(FakeDocument({ null }, { brokenStream })))
        assertFalse(failedWrite(FakeDocument({ throw SecurityException() }, { brokenStream })))
    }

    @Test
    fun aResultWithoutAWaitingSaveRemovesOnlyAnEmptyDocument() {
        fun removed(size: () -> Long?): Boolean {
            val document = FakeDocument(size)
            deliver(document, null) { it.deleteIfEmpty() }
            return document.deleted
        }
        assertTrue(removed { 0 })
        assertFalse(removed { 7 })
        assertFalse(removed { null })
        assertFalse(removed { throw IllegalStateException() })
    }

    @OptIn(ExperimentalCoroutinesApi::class)
    @Test
    fun aWaitingSaveGetsTheResult() {
        val waiting = CompletableDeferred<String?>()
        deliver("document", waiting) { throw AssertionError() }
        assertEquals("document", waiting.getCompleted())

        val cancelled = CompletableDeferred<String?>()
        deliver(null, cancelled) { throw AssertionError() }
        assertNull(cancelled.getCompleted())
        deliver<String>(null, null) { throw AssertionError() }
    }

    @Test
    fun aSizeTheProviderDoesNotNameIsUnknown() {
        assertEquals(0L, sizeIn(cursor(rows = 1, size = 0)))
        assertEquals(7L, sizeIn(cursor(rows = 1, size = 7)))
        assertNull(sizeIn(cursor(rows = 1, size = null)))
        assertNull(sizeIn(cursor(rows = 0, size = null)))
    }

    /** As Android does, a null column reads as 0. */
    private fun cursor(rows: Int, size: Long?): Cursor =
        Proxy.newProxyInstance(javaClass.classLoader, arrayOf(Cursor::class.java)) { _, method, _ ->
            when (method.name) {
                "moveToFirst" -> rows > 0
                "isNull" -> size == null
                "getLong" -> size ?: 0L
                else -> throw UnsupportedOperationException(method.name)
            }
        } as Cursor
}
