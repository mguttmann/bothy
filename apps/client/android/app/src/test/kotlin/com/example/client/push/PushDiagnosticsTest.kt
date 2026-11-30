// SPDX-License-Identifier: Apache-2.0

package com.example.client.push

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.io.IOException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLHandshakeException

/** The content-free placeholder reasons and failure classes of the push service (15 16.1, client-native-4). */
class PushDiagnosticsTest {
    @Test
    fun placeholderReasonsNameTheClassOnly() {
        assertEquals("placeholder: no message", PushDiagnostics.placeholderBeforeFetch(false, "full", 20_000, true))
        assertEquals("placeholder: preview off", PushDiagnostics.placeholderBeforeFetch(true, "none", 20_000, true))
        assertEquals("placeholder: preview off", PushDiagnostics.placeholderBeforeFetch(true, null, 20_000, true))
        assertEquals("placeholder: no fetch timeout", PushDiagnostics.placeholderBeforeFetch(true, "full", null, true))
        assertEquals("placeholder: no credentials", PushDiagnostics.placeholderBeforeFetch(true, "names", 20_000, false))
        assertNull(PushDiagnostics.placeholderBeforeFetch(true, "full", 20_000, true))
    }

    @Test
    fun failureClassesCarryNoMessage() {
        val secret = "https://chat.example.com/api/v1/push/preview?nid=x"
        assertEquals("network timeout", PushDiagnostics.failureClass(SocketTimeoutException(secret)))
        assertEquals("network unknown host", PushDiagnostics.failureClass(UnknownHostException(secret)))
        assertEquals("network tls", PushDiagnostics.failureClass(SSLHandshakeException(secret)))
        assertEquals("network io", PushDiagnostics.failureClass(IOException(secret)))
        assertEquals("IllegalStateException", PushDiagnostics.failureClass(IllegalStateException(secret)))
    }
}
