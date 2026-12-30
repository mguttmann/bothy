// SPDX-License-Identifier: Apache-2.0

package com.example.client

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.Intent
import android.database.Cursor
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.OpenableColumns
import android.webkit.MimeTypeMap
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.FileProvider
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileNotFoundException
import java.io.OutputStream

/**
 * Serves the copies of the share sheet (`res/xml/shared_files.xml`) to the app the person chose;
 * a class of its own, because a manifest holds each provider class once.
 */
class SharedFilesProvider : FileProvider()

/** A document the save dialog returned: a new one, or one of the person they chose to replace. */
internal interface ChosenDocument {
    /** Its size in bytes, or null when the provider does not name it. */
    fun size(): Long?

    fun open(): OutputStream?

    fun delete()
}

/**
 * Whether the document is known to be empty, the only case in which it may be deleted: a new one
 * is, and an empty old one loses nothing. Any failure to read the size counts as unknown.
 */
private fun ChosenDocument.isKnownEmpty(): Boolean = runCatching { size() }.getOrNull() == 0L

/** Copies [file] into the document; after an error it goes when it was empty before. */
internal fun ChosenDocument.write(file: File) {
    // Read first: opening already cuts the document.
    val wasEmpty = isKnownEmpty()
    try {
        // The source first: when it is gone, the document keeps its content.
        file.inputStream().use { source ->
            val out = open() ?: throw FileNotFoundException()
            out.use { source.copyTo(it) }
        }
    } catch (_: Exception) {
        // Whatever the provider throws; its text may name the document.
        if (wasEmpty) runCatching { delete() }
        throw FlutterError("failed")
    }
}

/**
 * Hands the [answer] of the dialog to the save that waits for it. Without one the app was
 * restarted behind the dialog and [unclaimed] gets the document nobody will write.
 */
internal fun <T : Any> deliver(
    answer: T?,
    waiting: CompletableDeferred<T?>?,
    unclaimed: (T) -> Unit,
) {
    if (waiting != null) waiting.complete(answer) else answer?.let(unclaimed)
}

/** Deletes the document when it is known to be empty. */
internal fun ChosenDocument.deleteIfEmpty() {
    if (isKnownEmpty()) runCatching { delete() }
}

/** The size in the first row of [cursor], or null when there is none. */
internal fun sizeIn(cursor: Cursor): Long? {
    // A null column would read as 0.
    if (!cursor.moveToFirst() || cursor.isNull(0)) return null
    return cursor.getLong(0)
}

/**
 * The save dialog and the share sheet of the system for a file of the app
 * (docs/decisions.d/FIX-PHONE-SAVE-AS.md).
 *
 * Every error is a [FlutterError] with the code `cancelled`, `unavailable` or `failed`.
 *
 * @param activity shows the dialogs; create this object before the activity starts, as the
 *   Activity Result API requires.
 */
class FileDialogs(private val activity: ComponentActivity) {
    private var chosen: CompletableDeferred<Uri?>? = null

    private val createDocument =
        activity.registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            val answer = result.data?.data?.takeIf { result.resultCode == Activity.RESULT_OK }
            deliver(answer, chosen) { target ->
                CoroutineScope(Dispatchers.IO).launch { document(target).deleteIfEmpty() }
            }
            chosen = null
        }

    /**
     * Stores the file at [path] under its name where the person chooses. A second call while the
     * dialog is open ends with `cancelled`.
     */
    suspend fun save(path: String) {
        if (chosen != null) throw FlutterError("cancelled")
        val file = File(path)
        val answer = CompletableDeferred<Uri?>()
        chosen = answer
        try {
            createDocument.launch(
                Intent(Intent.ACTION_CREATE_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE)
                    .setType(typeOf(file))
                    .putExtra(Intent.EXTRA_TITLE, file.name),
            )
        } catch (_: ActivityNotFoundException) {
            chosen = null
            throw FlutterError("unavailable")
        }
        val target = answer.await() ?: throw FlutterError("cancelled")
        withContext(Dispatchers.IO) { document(target).write(file) }
    }

    /** Shows the share sheet for the file at [path], which must lie in the shared folder. */
    fun share(path: String) {
        try {
            val file = File(path)
            val uri = FileProvider.getUriForFile(activity, "${activity.packageName}.files", file)
            val send =
                Intent(Intent.ACTION_SEND)
                    .setType(typeOf(file))
                    .putExtra(Intent.EXTRA_STREAM, uri)
                    .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            send.clipData = ClipData.newRawUri(null, uri)
            activity.startActivity(Intent.createChooser(send, null))
        } catch (_: ActivityNotFoundException) {
            throw FlutterError("unavailable")
        } catch (_: IllegalArgumentException) {
            throw FlutterError("failed")
        }
    }

    private fun document(uri: Uri) =
        object : ChosenDocument {
            private val resolver = activity.contentResolver

            override fun size(): Long? =
                resolver
                    .query(uri, arrayOf(OpenableColumns.SIZE), null, null, null)
                    ?.use(::sizeIn)

            // "wt" also cuts a longer document the person chose to replace.
            override fun open(): OutputStream? = resolver.openOutputStream(uri, "wt")

            override fun delete() {
                DocumentsContract.deleteDocument(resolver, uri)
            }
        }

    /** The type of the extension, so the system adds no second one to the name. */
    private fun typeOf(file: File): String =
        MimeTypeMap.getSingleton().getMimeTypeFromExtension(file.extension.lowercase())
            ?: "application/octet-stream"
}
