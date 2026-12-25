package com.astrolaabh.intelligence.core.data

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking

/** Encrypts what must not be readable on the phone's storage. */
interface Secrets {
    fun seal(text: String): String
    fun open(sealed: String): String?
}

/** The key is made in the phone's secure hardware and cannot be copied from it. */
class KeystoreSecrets : Secrets {
    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(NAME, null) as? SecretKey)?.let { return it }
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").run {
            init(KeyGenParameterSpec.Builder(NAME, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build())
            generateKey()
        }
    }

    override fun seal(text: String): String = Cipher.getInstance(MODE).run {
        init(Cipher.ENCRYPT_MODE, key())
        Base64.encodeToString(iv + doFinal(text.toByteArray()), Base64.NO_WRAP)
    }

    override fun open(sealed: String): String? = runCatching {
        val raw = Base64.decode(sealed, Base64.NO_WRAP)
        Cipher.getInstance(MODE).run {
            init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, raw, 0, 12))
            String(doFinal(raw, 12, raw.size - 12))
        }
    }.getOrNull()

    private companion object {
        const val NAME = "astro-session"
        const val MODE = "AES/GCM/NoPadding"
    }
}

data class Saved(val server: String? = null, val fingerprint: String? = null, val refresh: String? = null, val theme: String = "system", val blockScreenshots: Boolean = false, val notify: Boolean = true, val demo: Boolean = false)

private val Context.dataStore: DataStore<Preferences> by preferencesDataStore("astro")

/** Small settings of this phone. Conversations and reports are never stored here. */
class Store(private val files: DataStore<Preferences>, private val secrets: Secrets, private val scope: CoroutineScope) {
    constructor(context: Context, scope: CoroutineScope) : this(context.dataStore, KeystoreSecrets(), scope)

    private val state = MutableStateFlow(runBlocking { files.data.first() }.let {
        Saved(it[SERVER], it[PIN], it[REFRESH], it[THEME] ?: "system", it[SHOTS] ?: false, it[NOTIFY] ?: true, it[DEMO] ?: false)
    })
    val values: StateFlow<Saved> = state.asStateFlow()
    val current: Saved get() = state.value

    fun change(change: (Saved) -> Saved) {
        state.update(change)
        scope.launch {
            files.edit { p ->
                val now = state.value
                fun put(key: Preferences.Key<String>, value: String?) { if (value == null) p.remove(key) else p[key] = value }
                put(SERVER, now.server); put(PIN, now.fingerprint); put(REFRESH, now.refresh); put(THEME, now.theme)
                p[SHOTS] = now.blockScreenshots; p[NOTIFY] = now.notify; p[DEMO] = now.demo
            }
        }
    }

    fun refreshToken(): String? = current.refresh?.let(secrets::open)
    fun saveRefreshToken(token: String?) = change { it.copy(refresh = token?.let(secrets::seal)) }

    private companion object {
        val SERVER = stringPreferencesKey("server")
        val PIN = stringPreferencesKey("fingerprint")
        val REFRESH = stringPreferencesKey("refresh")
        val THEME = stringPreferencesKey("theme")
        val SHOTS = booleanPreferencesKey("block_screenshots")
        val NOTIFY = booleanPreferencesKey("notify")
        val DEMO = booleanPreferencesKey("demo")
    }
}
