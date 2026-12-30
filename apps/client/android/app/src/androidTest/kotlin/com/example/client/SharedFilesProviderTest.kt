// SPDX-License-Identifier: Apache-2.0

package com.example.client

import android.provider.OpenableColumns
import androidx.core.content.FileProvider
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.runner.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

/** The provider of the share sheet (docs/decisions.d/FIX-PHONE-SAVE-AS.md). */
// The deprecated runner as in PushManifestTest (V3-CI-MANIFESTS/6).
@Suppress("DEPRECATION")
@RunWith(AndroidJUnit4::class)
class SharedFilesProviderTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private val authority = "${context.packageName}.files"

    /** Only a grant of the app opens it to another app. */
    @Test
    fun isNotExported() {
        val provider = context.packageManager.resolveContentProvider(authority, 0)!!
        assertFalse(provider.exported)
        assertTrue(provider.grantUriPermissions)
    }

    /** A copy of the share sheet keeps its name and its bytes. */
    @Test
    fun servesTheCopiesOfTheShareSheet() {
        val folder = File(context.cacheDir, "phone-files/share/test").apply { mkdirs() }
        try {
            val file = File(folder, "report.pdf").apply { writeText("report") }
            val uri = FileProvider.getUriForFile(context, authority, file)
            val resolver = context.contentResolver
            assertEquals("application/pdf", resolver.getType(uri))
            assertEquals("report", resolver.openInputStream(uri)!!.use { it.reader().readText() })
            resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)!!.use {
                assertTrue(it.moveToFirst())
                assertEquals("report.pdf", it.getString(0))
            }
        } finally {
            folder.deleteRecursively()
        }
    }

    /** Nothing else of the app has a URI, not even a file that is being saved. */
    @Test
    fun servesNothingElse() {
        for (file in listOf(File(context.cacheDir, "phone-files/save/a"), File(context.filesDir, "a"))) {
            assertThrows(IllegalArgumentException::class.java) {
                FileProvider.getUriForFile(context, authority, file)
            }
        }
    }
}
