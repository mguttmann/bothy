// SPDX-License-Identifier: Apache-2.0

package com.example.client.push

import android.util.Log
import java.io.IOException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLException

/**
 * The content-free diagnostic lines of the push service (docs/spec/15-client-architecture.md
 * 16.1; issue client-native-4): one fixed tag, and per placeholder the class of its reason, an
 * HTTP status or the step, never a token, an address, an ID or a text. They show in `logcat`
 * and in a bug report of the device.
 */
object PushDiagnostics {
    /** The `logcat` tag of every line. */
    const val TAG = "push"

    /** Writes [event] with [TAG]. */
    fun record(event: String) {
        Log.w(TAG, event)
    }

    /**
     * Why a push keeps its placeholder before any fetch, or null when the fetch may run.
     *
     * @param hasMessage whether the push names a message.
     * @param mode `notify.preview_mode`, null while not written.
     * @param timeoutMillis `client.push.fetch_timeout`, null while not written.
     * @param hasRegistration whether a registration of the instance is stored.
     */
    fun placeholderBeforeFetch(hasMessage: Boolean, mode: String?, timeoutMillis: Long?, hasRegistration: Boolean): String? =
        when {
            !hasMessage -> "placeholder: no message"
            mode == null || mode == "none" -> "placeholder: preview off"
            timeoutMillis == null -> "placeholder: no fetch timeout"
            !hasRegistration -> "placeholder: no credentials"
            else -> null
        }

    /** The class of a failed exchange without its message: the kind of network error or the type. */
    fun failureClass(error: Throwable): String =
        when (error) {
            is SocketTimeoutException -> "network timeout"
            is UnknownHostException -> "network unknown host"
            is SSLException -> "network tls"
            is IOException -> "network io"
            else -> error.javaClass.simpleName
        }
}
