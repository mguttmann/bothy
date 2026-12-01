// SPDX-License-Identifier: Apache-2.0

package com.example.client.push

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** The content rules of the NSE (D-M5-04-4) on Android. */
class PreviewRendererTest {
    private val texts =
        PushTexts(
            title = "New notification",
            bodies = mapOf("message" to "New message", "mention" to "You were mentioned"),
            notAvailable = "Message not available",
            titleFormat = "%1\$s · %2\$s",
            textFormat = "%1\$s: %2\$s",
        )

    private fun preview(channel: String? = null, thread: String? = null, sender: String? = null, excerpt: String? = null) =
        PushPreview("mention", 1, channel, thread, sender, excerpt)

    @Test
    fun fullShowsChannelThreadSenderAndExcerpt() {
        assertEquals(
            "tickets · Invoice export fails" to "Alex: Sam can you check 100%s?",
            PreviewRenderer.render(preview("tickets", "Invoice export fails", "Alex", "Sam can you check 100%s?"), "mention", texts),
        )
    }

    @Test
    fun namesShowsThePlaceholderBodyAfterTheSender() {
        assertEquals("tickets" to "Alex: You were mentioned", PreviewRenderer.render(preview("tickets", null, "Alex"), "mention", texts))
    }

    @Test
    fun noneKeepsThePlaceholder() {
        assertEquals("New notification" to "New message", PreviewRenderer.render(preview(), "later_kind", texts))
    }

    @Test
    fun aBrokenFormatStillShowsBothParts() {
        assertEquals("a b", PreviewRenderer.format("%1\$s only", "a", "b"))
    }

    @Test
    fun rulesMatchTheSharedVector() {
        // The vector of the Swift and the Dart tests (finding client-native-7).
        val text = File("../../ios/ClientKit/Tests/ClientKitTests/Fixtures/preview_vector.json").readText()
        val top = members(text.substringBefore("\"cases\""))
        val vectorTexts = texts.copy(title = top.getValue("placeholder_title")!!, bodies = mapOf("message" to top.getValue("placeholder_body")!!))
        val cases = Regex("\\{\"name\"[^}]*\\}").findAll(text.substringAfter("\"cases\"")).map { members(it.value) }.toList()
        assertTrue(cases.isNotEmpty())
        for (case in cases) {
            val preview = PushPreview("message", 1, case["channel"], case["thread"], case["sender"], case["excerpt"])
            assertEquals(case["name"], case["title"] to case["body"], PreviewRenderer.render(preview, "message", vectorTexts))
        }
    }

    private companion object {
        // The string and null members of one JSON object; the vector holds no escapes.
        fun members(json: String): Map<String, String?> =
            Regex("\"([a-z_]+)\":\\s*(null|\"([^\"]*)\")").findAll(json).associate {
                it.groupValues[1] to (if (it.groupValues[2] == "null") null else it.groupValues[3])
            }
    }
}
