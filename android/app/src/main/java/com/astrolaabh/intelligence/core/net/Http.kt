package com.astrolaabh.intelligence.core.net

import android.annotation.SuppressLint
import com.astrolaabh.intelligence.core.data.Store
import java.io.IOException
import java.net.ConnectException
import java.net.InetAddress
import java.net.NoRouteToHostException
import java.net.Socket
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.security.KeyStore
import java.security.MessageDigest
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import java.util.WeakHashMap
import java.util.concurrent.TimeUnit
import javax.net.SocketFactory
import javax.net.ssl.HostnameVerifier
import javax.net.ssl.SSLContext
import javax.net.ssl.SSLException
import javax.net.ssl.TrustManagerFactory
import javax.net.ssl.X509TrustManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerializationException
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import okhttp3.Authenticator
import okhttp3.Call
import okhttp3.Callback
import okhttp3.Dispatcher
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okhttp3.Route

/** What went wrong, in words a person can act on. */
class Failure(val code: String, override val message: String, val status: Int = 0, val details: JsonElement? = null, cause: Throwable? = null) : IOException(message, cause) {
    val signedOut get() = code == SIGNED_OUT
    val temporary get() = code == OFFLINE || code == "timeout" || status >= 500

    companion object {
        const val SIGNED_OUT = "signed_out"
        const val OFFLINE = "offline"
    }
}

val json = Json { ignoreUnknownKeys = true; explicitNulls = false; coerceInputValues = true }
val JSON_TYPE = "application/json".toMediaType()

@Serializable private data class ErrorBody(val error: ErrorInfo)
@Serializable private data class ErrorInfo(val code: String = "error", val message: String = "", val details: JsonElement? = null)

/** The server showed a certificate this phone does not know. Its fingerprint can be compared and accepted once. */
class UnknownCertificate(val fingerprint: String, val changed: Boolean) : CertificateException("unknown server certificate")

fun X509Certificate.fingerprint(): String = MessageDigest.getInstance("SHA-256").digest(encoded).joinToString(":") { "%02X".format(it) }

/** Accepts certificates the phone trusts and the one certificate the user confirmed for this server. Nothing else. */
@SuppressLint("CustomX509TrustManager") // Not weaker than the usual check: it adds one certificate that a person compared by hand
private class ServerTrust(private val accepted: () -> String?) : X509TrustManager {
    private val system = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm()).run {
        init(null as KeyStore?)
        trustManagers.filterIsInstance<X509TrustManager>().first()
    }

    override fun checkServerTrusted(chain: Array<X509Certificate>, authType: String) {
        val shown = chain[0].fingerprint()
        val known = accepted()
        if (known == shown) {
            chain[0].checkValidity()
            return
        }
        try {
            system.checkServerTrusted(chain, authType)
        } catch (e: CertificateException) {
            throw UnknownCertificate(shown, known != null)
        }
    }

    override fun checkClientTrusted(chain: Array<X509Certificate>, authType: String) = system.checkClientTrusted(chain, authType)
    override fun getAcceptedIssuers(): Array<X509Certificate> = system.acceptedIssuers
}

/** Remembers the open connections, so that they can be ended together. */
private class Connections : SocketFactory() {
    private val standard = getDefault()
    private val open = WeakHashMap<Socket, Unit>()

    private fun remember(socket: Socket) = socket.also { synchronized(open) { open[it] = Unit } }
    fun end() = synchronized(open) { open.keys.toList().also { open.clear() } }.forEach { runCatching { it.close() } }

    override fun createSocket(): Socket = remember(standard.createSocket())
    override fun createSocket(host: String?, port: Int): Socket = remember(standard.createSocket(host, port))
    override fun createSocket(host: String?, port: Int, localHost: InetAddress?, localPort: Int): Socket = remember(standard.createSocket(host, port, localHost, localPort))
    override fun createSocket(host: InetAddress?, port: Int): Socket = remember(standard.createSocket(host, port))
    override fun createSocket(address: InetAddress?, port: Int, localAddress: InetAddress?, localPort: Int): Socket = remember(standard.createSocket(address, port, localAddress, localPort))
}

/** One HTTPS client for data, uploads, pictures and sound. Adds the sign-in and renews it when it has expired. [online] says whether the phone has a network at all. */
class Http(private val store: Store, private val online: () -> Boolean = { true }) {
    private val lock = Any()

    @Volatile private var access: String? = null

    /** Called when the server no longer accepts this sign-in. */
    var onSignedOut: () -> Unit = {}

    private val connections = Connections()

    /**
     * An open connection does not notice that its network is gone. A request would wait on it for a minute, and only then tell the person.
     * [online] is not asked: at this moment Android can still name the lost network as the active one. With a new network, the request goes out again by itself.
     */
    fun networkGone() = connections.end()

    private val standard = OkHttpClient().hostnameVerifier
    private val verifier = HostnameVerifier { host, session ->
        standard.verify(host, session) || (session.peerCertificates.firstOrNull() as? X509Certificate)?.fingerprint() == store.current.fingerprint
    }

    private val base: OkHttpClient = run {
        val trust = ServerTrust { store.current.fingerprint }
        val tls = SSLContext.getInstance("TLS").apply { init(null, arrayOf(trust), null) }
        OkHttpClient.Builder().socketFactory(connections).sslSocketFactory(tls.socketFactory, trust).hostnameVerifier(verifier).followRedirects(false)
            .dispatcher(Dispatcher().apply { maxRequestsPerHost = 16 }) // there is only one server, and a slow file must not hold up the pages
            .connectTimeout(12, TimeUnit.SECONDS).readTimeout(60, TimeUnit.SECONDS).writeTimeout(60, TimeUnit.SECONDS).build()
    }

    private val sign = Interceptor { chain ->
        val request = chain.request()
        val token = access ?: synchronized(lock) { access ?: renew() }
        chain.proceed(if (token == null) request else request.newBuilder().header("Authorization", "Bearer $token").build())
    }

    private val renewal = object : Authenticator {
        override fun authenticate(route: Route?, response: Response): Request? {
            if (response.priorResponse != null) return null
            val used = response.request.header("Authorization") ?: return null
            val fresh = synchronized(lock) {
                val now = access
                if (now != null && "Bearer $now" != used) now else renew()
            } ?: return null
            return response.request.newBuilder().header("Authorization", "Bearer $fresh").build()
        }
    }

    /** For signed-in requests, including the media player. */
    val client: OkHttpClient = base.newBuilder().addInterceptor(sign).authenticator(renewal).build()

    fun url(path: String, query: List<Pair<String, Any?>> = emptyList()): HttpUrl {
        val root = store.current.server?.toHttpUrlOrNull() ?: throw Failure("no_server", "Enter the address of your AstroLaabh server first.")
        return root.newBuilder().addPathSegments("api/v1").addPathSegments(path.trimStart('/')).apply { query.forEach { (k, v) -> if (v != null && v != "") addQueryParameter(k, v.toString()) } }.build()
    }

    fun accept(tokens: Tokens) = synchronized(lock) {
        access = tokens.accessToken
        store.saveRefreshToken(tokens.refreshToken)
    }

    fun forget() = synchronized(lock) {
        access = null
        store.saveRefreshToken(null)
    }

    /** Runs inside [lock], so that two requests never use the same refresh token. */
    private fun renew(): String? {
        val saved = store.refreshToken() ?: return null
        val body = json.encodeToString(RefreshBody(saved)).toRequestBody(JSON_TYPE)
        base.newCall(Request.Builder().url(url("auth/refresh")).post(body).build()).execute().use { answer ->
            if (answer.isSuccessful) {
                val tokens = json.decodeFromString<Tokens>(answer.body.string())
                access = tokens.accessToken
                store.saveRefreshToken(tokens.refreshToken)
                return tokens.accessToken
            }
            if (answer.code == 401 || answer.code == 403) {
                access = null
                store.saveRefreshToken(null)
                onSignedOut()
            }
            return null
        }
    }

    suspend fun <T> call(method: String, path: String, query: List<Pair<String, Any?>> = emptyList(), body: RequestBody? = null, signedIn: Boolean = true, read: (Response) -> T): T = withContext(Dispatchers.IO) {
        val request = Request.Builder().url(url(path, query)).method(method, body ?: if (method in setOf("POST", "PUT", "PATCH")) ByteArray(0).toRequestBody(null) else null).build()
        try {
            (if (signedIn) client else base).newCall(request).result { answer ->
                if (!answer.isSuccessful) throw problem(answer, signedIn)
                read(answer)
            }
        } catch (e: Failure) {
            throw e
        } catch (e: IOException) {
            throw explain(e, online())
        } catch (e: SerializationException) {
            throw Failure("unexpected_answer", "The server's answer could not be read. The app and the server may have different versions.", cause = e)
        }
    }

    /** Stops at once when the screen that asked is left. Otherwise a request that hangs, for example after a change of network, would hold up the next one for a minute. */
    private suspend fun <T> Call.result(read: (Response) -> T): T = suspendCancellableCoroutine { waiting ->
        waiting.invokeOnCancellation { cancel() }
        enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) = waiting.resumeWith(Result.failure(e))
            override fun onResponse(call: Call, response: Response) = waiting.resumeWith(runCatching { response.use(read) })
        })
    }

    private fun problem(answer: Response, signedIn: Boolean): Failure {
        val info = runCatching { json.decodeFromString<ErrorBody>(answer.peekBody(200_000).string()).error }.getOrNull()
        if (answer.code == 401 && signedIn) return Failure(Failure.SIGNED_OUT, info?.message ?: "Please sign in again.", 401)
        return Failure(info?.code ?: "http_${answer.code}", info?.message ?: "The server answered with an error (${answer.code}).", answer.code, info?.details)
    }

    /** Asks a server whether it is an AstroLaabh server, before anything private is sent to it. */
    suspend fun check(address: HttpUrl): Unit = withContext(Dispatchers.IO) {
        try {
            base.newCall(Request.Builder().url(address.newBuilder().addPathSegments("health").build()).build()).result { answer ->
                val seen = runCatching { json.decodeFromString<Health>(answer.peekBody(10_000).string()) }.getOrNull()
                if (!answer.isSuccessful || seen?.service != "astrolaabh-intelligence") throw Failure("not_our_server", "There is no AstroLaabh server at this address.")
            }
        } catch (e: Failure) {
            throw e
        } catch (e: IOException) {
            throw explain(e, online())
        }
    }

    companion object {
        /** No connection was made. When this takes too long, only the words tell it apart from a slow answer: "failed to connect to … after 12000ms". */
        private fun IOException.neverConnected() = this is UnknownHostException || this is ConnectException || this is NoRouteToHostException ||
            this is SocketTimeoutException && message.orEmpty().contains("connect", ignoreCase = true)

        /** The problem, what caused it, and what happened at the server's other addresses: a name can stand for several, and the first may not answer. */
        private fun everything(e: Throwable): Sequence<Throwable> = generateSequence(e) { it.cause }.take(20).flatMap { sequenceOf(it) + it.suppressed.asSequence().flatMap(::everything) }

        fun explain(e: IOException, online: Boolean = true): Failure {
            everything(e).filterIsInstance<UnknownCertificate>().firstOrNull()?.let {
                return Failure("unknown_certificate", if (it.changed) "The server now shows a different certificate. Do not continue unless your administrator changed it." else "This server uses its own certificate. Confirm it once.", cause = it)
            }
            return when {
                e is Failure -> e
                // When the network disappears, a request can end in many ways. The person needs to know only one reason.
                !online || e.neverConnected() -> Failure(Failure.OFFLINE, "The server cannot be reached. Check your internet connection and try again.", cause = e)
                e is SocketTimeoutException -> Failure("timeout", "The server took too long to answer. Try again.", cause = e)
                e is SSLException -> Failure("insecure", "A secure connection to the server could not be made.", cause = e)
                else -> Failure(Failure.OFFLINE, "The connection was interrupted. Try again.", cause = e)
            }
        }
    }
}
