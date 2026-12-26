package com.astrolaabh.intelligence

import android.app.Application
import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import com.astrolaabh.intelligence.core.data.Session
import com.astrolaabh.intelligence.core.data.Store
import com.astrolaabh.intelligence.core.net.Api
import com.astrolaabh.intelligence.core.net.Http
import com.astrolaabh.intelligence.core.work.NoticeWorker
import com.astrolaabh.intelligence.core.work.Sender
import com.astrolaabh.intelligence.core.work.Uploads
import java.io.File
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow

/** The long-lived objects of the app, created once and passed to the screens. */
class Parts(context: Context, val scope: CoroutineScope, val store: Store, val uploads: Uploads = Uploads(context)) {
    private val networks = context.getSystemService(ConnectivityManager::class.java)
    private val http = Http(store) { runCatching { networks.activeNetwork != null }.getOrDefault(true) } // some phones refuse to tell
    val api = Api(http)
    val sender = Sender(api, uploads)

    /** The days that the management pages look back, or null for everything. */
    val period = MutableStateFlow<Int?>(30)

    /** Files opened or shared from the app. Emptied at every start and on sign-out. */
    val shared = File(context.cacheDir, "shared")
    val session = Session(api, store, scope) {
        uploads.removeAll()
        shared.deleteRecursively()
        NoticeWorker.stop(context)
    }

    init {
        shared.deleteRecursively()
        runCatching { networks.registerDefaultNetworkCallback(object : ConnectivityManager.NetworkCallback() { override fun onLost(network: Network) = http.networkGone() }) } // the same phones refuse this as well
    }
}

open class AstroApp : Application() {
    lateinit var parts: Parts
        private set

    override fun onCreate() {
        super.onCreate()
        parts = create(CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate))
        parts.session.resume()
        parts.uploads.resume()
    }

    protected open fun create(scope: CoroutineScope) = Parts(this, scope, Store(this, scope))
}
