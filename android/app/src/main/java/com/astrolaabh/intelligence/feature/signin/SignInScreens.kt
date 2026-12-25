package com.astrolaabh.intelligence.feature.signin

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.colorResource
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.BuildConfig
import com.astrolaabh.intelligence.R
import com.astrolaabh.intelligence.core.data.Reached
import com.astrolaabh.intelligence.core.net.Failure
import com.astrolaabh.intelligence.core.ui.Astro
import com.astrolaabh.intelligence.core.ui.Body
import com.astrolaabh.intelligence.core.ui.Field
import com.astrolaabh.intelligence.core.ui.IconAction
import com.astrolaabh.intelligence.core.ui.Icons
import com.astrolaabh.intelligence.core.ui.LocalParts
import com.astrolaabh.intelligence.core.ui.Note
import com.astrolaabh.intelligence.core.ui.Notice
import com.astrolaabh.intelligence.core.ui.Primary
import com.astrolaabh.intelligence.core.ui.Quiet
import com.astrolaabh.intelligence.core.ui.Secondary
import com.astrolaabh.intelligence.core.ui.Tone
import com.astrolaabh.intelligence.core.ui.Type
import com.astrolaabh.intelligence.core.ui.Waiting
import kotlinx.coroutines.launch

@Composable
private fun Entrance(title: String, content: @Composable () -> Unit) = Column(Modifier.fillMaxSize().background(Astro.colors.surface).safeDrawingPadding().imePadding().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp, vertical = 36.dp), horizontalAlignment = Alignment.CenterHorizontally) {
    Column(Modifier.widthIn(max = 460.dp).fillMaxWidth(), Arrangement.spacedBy(18.dp)) {
        Text(title, Modifier.semantics { heading() }, Astro.colors.ink, style = Type.display)
        content()
    }
}

@Composable
fun Opening(problem: String?, signOut: () -> Unit) = Entrance("AstroLaabh Intelligence") {
    if (problem == null) Waiting("Opening") else {
        Notice(problem, Tone.Warn, title = "Trying to reach the server")
        Note("The app connects by itself as soon as the server answers.")
        Quiet("Sign out", onClick = signOut)
    }
}

/** Server first, then the account. The server address stays on the phone. */
@Composable
fun SignInScreen(message: String?) {
    val parts = LocalParts.current
    val saved by parts.store.values.collectAsState()
    var changing by rememberSaveable { mutableStateOf(false) }
    val server = saved.server
    if (server == null || changing) ServerStep(server ?: BuildConfig.DEFAULT_SERVER, if (server == null) null else ({ changing = false })) { changing = false } else AccountStep(server, message) { changing = true }
}

@Composable
private fun ServerStep(suggested: String, cancel: (() -> Unit)?, done: () -> Unit) {
    val session = LocalParts.current.session
    val scope = rememberCoroutineScope()
    var address by rememberSaveable { mutableStateOf(suggested) }
    var problem by remember { mutableStateOf<String?>(null) }
    var trust by remember { mutableStateOf<Reached.NeedsTrust?>(null) }
    var busy by remember { mutableStateOf(false) }
    fun connect(accepted: String?) {
        busy = true
        problem = null
        scope.launch {
            try {
                when (val answer = session.reach(address, accepted)) {
                    Reached.Yes -> done()
                    is Reached.NeedsTrust -> trust = answer
                }
            } catch (e: Failure) {
                problem = e.message
                trust = null
            } finally {
                busy = false
            }
        }
    }
    val asked = trust
    if (asked != null) Entrance("Is this your server?") {
        Body(if (asked.changed) "The certificate of this server has changed since you last connected. Go on only if your administrator says it was replaced." else "This server has its own certificate, so your phone cannot check it. Compare the code below with the one shown on the server computer.")
        SelectionContainer { Text(asked.fingerprint.split(":").chunked(4).chunked(2).joinToString("\n") { row -> row.joinToString("   ") { it.joinToString(" ") } }, Modifier.semantics { }, Astro.colors.ink, style = Type.body.copy(fontFamily = FontFamily.Monospace)) }
        Note("Administrators see it by running “python -m app.localenv certificate” on the server.")
        Primary("The codes match", busy = busy) { connect(asked.fingerprint) }
        Secondary("They are different") { trust = null }
    } else Entrance("AstroLaabh Intelligence") {
        Image(painterResource(R.drawable.ic_mark), null, Modifier.size(84.dp).clip(RoundedCornerShape(20.dp)).background(colorResource(R.color.brand)))
        Body("Enter the address of your AstroLaabh server. Your administrator can give it to you.")
        Field("Server address", address, { address = it; problem = null }, problem = problem, placeholder = "astro.example.com", options = KeyboardOptions(keyboardType = KeyboardType.Uri, autoCorrectEnabled = false, imeAction = ImeAction.Done))
        Primary("Connect", enabled = address.isNotBlank(), busy = busy) { connect(null) }
        if (cancel != null) Quiet("Cancel", onClick = cancel)
    }
}

@Composable
private fun AccountStep(server: String, message: String?, changeServer: () -> Unit) {
    val session = LocalParts.current.session
    val scope = rememberCoroutineScope()
    var email by rememberSaveable { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var problem by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }
    Entrance("Sign in") {
        if (message != null && problem == null) Notice(message, Tone.Plain)
        Field("Email", email, { email = it; problem = null }, options = KeyboardOptions(keyboardType = KeyboardType.Email, autoCorrectEnabled = false, imeAction = ImeAction.Next))
        PasswordField("Password", password, { password = it; problem = null }, problem = problem)
        Primary("Sign in", enabled = email.isNotBlank() && password.isNotEmpty(), busy = busy) {
            busy = true
            scope.launch {
                try {
                    session.signIn(email, password)
                } catch (e: Failure) {
                    problem = e.message
                } finally {
                    busy = false
                }
            }
        }
        Note("Forgot your password? Ask your administrator to set a new one.")
        Column {
            Note("Server: ${server.removePrefix("https://").trimEnd('/')}")
            Quiet("Use another server", onClick = changeServer)
        }
    }
}

@Composable
fun PasswordField(label: String, value: String, change: (String) -> Unit, help: String? = null, problem: String? = null) {
    var shown by remember { mutableStateOf(false) }
    Field(label, value, change, help = help, problem = problem, options = KeyboardOptions(keyboardType = KeyboardType.Password, autoCorrectEnabled = false, imeAction = ImeAction.Done), hidden = if (shown) VisualTransformation.None else PasswordVisualTransformation(), end = { IconAction(if (shown) Icons.Lock else Icons.Eye, if (shown) "Hide password" else "Show password") { shown = !shown } })
}

/** Shown after the first sign-in with a password somebody else set, and from the account page. */
@Composable
fun NewPasswordForm(first: Boolean, done: () -> Unit) {
    val session = LocalParts.current.session
    val scope = rememberCoroutineScope()
    var current by remember { mutableStateOf("") }
    var new by remember { mutableStateOf("") }
    var again by remember { mutableStateOf("") }
    var problem by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }
    PasswordField(if (first) "Password you just used" else "Current password", current, { current = it; problem = null })
    PasswordField("New password", new, { new = it; problem = null }, help = "At least 10 characters, with letters and numbers or symbols.")
    PasswordField("New password again", again, { again = it; problem = null }, problem = problem ?: if (again.isNotEmpty() && !new.startsWith(again) && again != new) "The two entries are different." else null)
    Primary("Save password", enabled = current.isNotEmpty() && new.length >= 10 && new == again, busy = busy) {
        busy = true
        scope.launch {
            try {
                session.changePassword(current, new)
                done()
            } catch (e: Failure) {
                problem = e.message
            } finally {
                busy = false
            }
        }
    }
}

@Composable
fun FirstPasswordScreen(signOut: () -> Unit) = Entrance("Choose your own password") {
    Body("Your account was created with a temporary password. Choose one that only you know.")
    NewPasswordForm(first = true) { }
    Quiet("Sign out", onClick = signOut)
}
