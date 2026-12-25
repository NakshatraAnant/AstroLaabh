package com.astrolaabh.intelligence.core.data

import android.os.Build
import com.astrolaabh.intelligence.core.net.Api
import com.astrolaabh.intelligence.core.net.Failure
import com.astrolaabh.intelligence.core.net.Me
import com.astrolaabh.intelligence.core.net.UnknownCertificate
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

sealed interface SignIn {
    data object Starting : SignIn
    /** Signed in before, but the server cannot be reached right now. */
    data class Waiting(val problem: String) : SignIn
    data class Out(val message: String? = null) : SignIn
    data class In(val me: Me) : SignIn
}

/** The answer after entering a server address. */
sealed interface Reached {
    data object Yes : Reached
    data class NeedsTrust(val fingerprint: String, val changed: Boolean) : Reached
}

/** Who is signed in, and to which server. */
class Session(private val api: Api, private val store: Store, private val scope: CoroutineScope, private val clear: () -> Unit) {
    private val state = MutableStateFlow<SignIn>(SignIn.Starting)
    val value: StateFlow<SignIn> = state.asStateFlow()
    val me: Me? get() = (state.value as? SignIn.In)?.me

    init {
        api.http.onSignedOut = { state.value = SignIn.Out("Your session has ended. Please sign in again.") }
    }

    fun resume() {
        if (store.current.refresh == null) {
            state.value = SignIn.Out()
            return
        }
        scope.launch {
            var wait = 2_000L
            while (state.value !is SignIn.In && store.current.refresh != null) {
                try {
                    state.value = SignIn.In(api.me())
                } catch (e: Failure) {
                    if (!e.temporary) {
                        if (state.value !is SignIn.Out) state.value = SignIn.Out(e.message)
                        return@launch
                    }
                    state.value = SignIn.Waiting(e.message)
                    delay(wait)
                    wait = (wait * 2).coerceAtMost(30_000)
                }
            }
        }
    }

    /** [trusted] is the fingerprint the user compared with the one shown on the server computer. */
    suspend fun reach(typed: String, trusted: String? = null): Reached {
        val address = address(typed) ?: throw Failure("address", "Enter an address such as astro.example.com or 192.168.1.20:8443.")
        val before = store.current.fingerprint
        val same = address.host == store.current.server?.toHttpUrlOrNull()?.host
        store.change { it.copy(fingerprint = trusted ?: before.takeIf { same }) }
        return try {
            api.http.check(address)
            store.change { it.copy(server = address.toString()) }
            Reached.Yes
        } catch (e: Failure) {
            store.change { it.copy(fingerprint = before) }
            val shown = e.cause as? UnknownCertificate ?: throw e
            Reached.NeedsTrust(shown.fingerprint, shown.changed)
        }
    }

    suspend fun signIn(email: String, password: String) {
        val tokens = api.login(email.trim(), password, "${Build.MANUFACTURER} ${Build.MODEL}".trim().take(120))
        api.http.accept(tokens)
        state.value = SignIn.In(tokens.user)
    }

    suspend fun refreshMe() {
        state.value = SignIn.In(api.me())
    }

    /** Every other phone is signed out by the server. This one stays signed in. */
    suspend fun changePassword(current: String, new: String) {
        api.changePassword(current, new)
        refreshMe()
    }

    suspend fun signOut() {
        try {
            api.logout()
        } catch (_: Failure) {
            // Offline: the server ends the session when it expires.
        }
        api.http.forget()
        clear()
        state.value = SignIn.Out()
    }

    companion object {
        /** Accepts what people type: "astro.example.com", "192.168.1.20:8443" or a full address. Never plain HTTP. */
        fun address(typed: String): HttpUrl? {
            val text = typed.trim().trimEnd('/')
            if (text.isEmpty() || ' ' in text || text.startsWith("http://", ignoreCase = true)) return null
            return (if ("://" in text) text else "https://$text").toHttpUrlOrNull()?.takeIf { it.isHttps }?.newBuilder()?.encodedPath("/")?.query(null)?.fragment(null)?.build()
        }
    }
}
