// SPDX-License-Identifier: Apache-2.0

package com.example.client

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.Intent
import android.net.Uri
import android.provider.DocumentsContract
import android.webkit.MimeTypeMap
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.FileProvider
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileNotFoundException

/**
 * Serves the copies of the share sheet (`res/xml/shared_files.xml`) to the app the person chose;
 * a class of its own, because a manifest holds each provider class once.
 */
class SharedFilesProvider : FileProvider()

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
            chosen?.complete(result.data?.data?.takeIf { result.resultCode == Activity.RESULT_OK })
            chosen = null
        }

    /**
     * Stores the file at [path] under its name where the person chooses. A second call while the
     * dialog is open ends with `cancelled`; a document that could not be written is deleted.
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
        withContext(Dispatchers.IO) { write(file, target) }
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

    private fun write(file: File, target: Uri) {
        val resolver = activity.contentResolver
        try {
            // "wt" also cuts a longer document the person chose to replace.
            val out = resolver.openOutputStream(target, "wt") ?: throw FileNotFoundException()
            out.use { sink -> file.inputStream().use { it.copyTo(sink) } }
        } catch (_: Exception) {
            // Whatever the provider throws; its text may name the document.
            runCatching { DocumentsContract.deleteDocument(resolver, target) }
            throw FlutterError("failed")
        }
    }

    /** The type of the extension, so the system adds no second one to the name. */
    private fun typeOf(file: File): String =
        MimeTypeMap.getSingleton().getMimeTypeFromExtension(file.extension.lowercase())
            ?: "application/octet-stream"
}
