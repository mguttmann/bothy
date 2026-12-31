// SPDX-License-Identifier: Apache-2.0

package com.example.client

import android.os.Build
import android.os.SystemClock

/**
 * The host side of the Pigeon channel [AndroidPlatformApi] (pigeons/android_platform_api.dart):
 * the Custom Tabs login, the Credential Manager passkeys, the notification channels, the
 * device name, the time since boot of the app lock, and for the terminal (brief M5-12) the
 * secure window and the hardware keyboard, and the save dialog and the share sheet for files.
 */
class AndroidPlatform(
    private val login: CustomTabsLogin,
    private val passkeys: CredentialManagerPasskeys,
    private val channels: NotificationChannelRegistrar,
    private val secureWindow: (Boolean) -> Unit = {},
    private val keyboard: () -> Boolean = { false },
    private val files: FileDialogs,
) : AndroidPlatformApi {
    override suspend fun authenticate(url: String, callbackScheme: String): String =
        login.authenticate(url, callbackScheme)

    override fun passkeysSupported(): Boolean = passkeys.supported()

    override suspend fun passkeyAssertion(requestOptionsJson: String): String =
        passkeys.assertion(requestOptionsJson)

    override suspend fun passkeyRegistration(creationOptionsJson: String): String =
        passkeys.registration(creationOptionsJson)

    override fun registerNotificationChannels(channels: List<AndroidNotificationChannel>) =
        this.channels.register(channels)

    /** "Manufacturer Model", or the model alone when it already starts with the manufacturer. */
    override fun deviceName(): String {
        val model = Build.MODEL.orEmpty()
        val maker = Build.MANUFACTURER.orEmpty().replaceFirstChar { it.uppercase() }
        return when {
            maker.isEmpty() -> model
            model.startsWith(maker, ignoreCase = true) -> model
            else -> "$maker $model"
        }.ifEmpty { "Android" }
    }

    /**
     * Milliseconds since boot including deep sleep (`CLOCK_BOOTTIME`), which the person cannot
     * set: the app lock counts the time a sleeping device spends with it (D-M5-08-8).
     */
    override fun sinceBootMillis(): Long = SystemClock.elapsedRealtime()

    override fun setSecureWindow(secure: Boolean) = secureWindow(secure)

    override fun hardwareKeyboardConnected(): Boolean = keyboard()

    override suspend fun saveFile(path: String) = files.save(path)

    override fun shareFile(path: String) = files.share(path)
}
