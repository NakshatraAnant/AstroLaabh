package com.astrolaabh.intelligence

import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.core.content.IntentCompat
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import com.astrolaabh.intelligence.core.data.SignIn
import com.astrolaabh.intelligence.navigation.AppRoot
import com.astrolaabh.intelligence.navigation.ConversationPlace
import com.astrolaabh.intelligence.navigation.NoticesPlace
import com.astrolaabh.intelligence.navigation.Place
import kotlinx.coroutines.flow.MutableStateFlow

/** Files another app shared, for example a chat exported from WhatsApp. */
data class Incoming(val files: List<Uri> = emptyList(), val text: String? = null)

class MainActivity : ComponentActivity() {
    private val opened = MutableStateFlow<Place?>(null)
    private val shared = MutableStateFlow<Incoming?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        val parts = (application as AstroApp).parts
        installSplashScreen().setKeepOnScreenCondition { parts.session.value.value == SignIn.Starting }
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false) // customer data stays out of the list of recent apps
        if (savedInstanceState == null) read(intent)
        setContent {
            val saved by parts.store.values.collectAsState()
            LaunchedEffect(saved.blockScreenshots) { if (saved.blockScreenshots) window.addFlags(WindowManager.LayoutParams.FLAG_SECURE) else window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE) }
            AppRoot(parts, saved, opened, shared)
        }
    }

    internal fun open(place: Place) { opened.value = place }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        read(intent)
    }

    private fun read(intent: Intent) {
        when (intent.action) {
            Intent.ACTION_SEND -> {
                val file = IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri::class.java)
                shared.value = Incoming(listOfNotNull(file), intent.getStringExtra(Intent.EXTRA_TEXT).takeIf { file == null })
            }
            Intent.ACTION_SEND_MULTIPLE -> shared.value = Incoming(IntentCompat.getParcelableArrayListExtra(intent, Intent.EXTRA_STREAM, Uri::class.java).orEmpty())
            else -> intent.getStringExtra(NOTICE)?.let { opened.value = if (it.isEmpty()) NoticesPlace else ConversationPlace(it) }
        }
    }

    companion object {
        const val NOTICE = "notice"
    }
}
