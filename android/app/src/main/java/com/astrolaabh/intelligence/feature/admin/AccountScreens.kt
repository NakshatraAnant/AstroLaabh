package com.astrolaabh.intelligence.feature.admin

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.items
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.net.Role
import com.astrolaabh.intelligence.core.net.StaffRow
import com.astrolaabh.intelligence.core.net.UserRow
import com.astrolaabh.intelligence.core.net.body
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.feature.report.copyText
import com.astrolaabh.intelligence.navigation.LocalNavigator
import java.security.SecureRandom

/** Easy to read aloud and to type: no letters or digits that look alike. */
fun temporaryPassword(random: SecureRandom = SecureRandom()): String {
    val letters = "abcdefghjkmnpqrstuvwxyz"
    val digits = "23456789"
    fun part(from: String, n: Int) = (1..n).map { from[random.nextInt(from.length)] }.joinToString("")
    return listOf(part(letters, 4), part(digits, 3), part(letters, 4), part(digits, 3)).joinToString("-")
}

@Composable
fun UsersScreen() {
    val nav = LocalNavigator.current
    var shown by remember { mutableStateOf<UserRow?>(null) }
    var adding by rememberSaveable { mutableStateOf(false) }
    var handover by remember { mutableStateOf<Pair<String, String>?>(null) }
    val model = one("users") { it.users() }
    val roles = model.value?.roles.orEmpty()
    Page("Accounts", nav.back, refreshing = model.busy && model.value != null, refresh = model::reload, bottom = { Primary("Add an account", icon = Icons.Plus) { adding = true } }) {
        loaded(model) { d ->
            items(d.items, key = { it.id }) { u ->
                Strip(spacing = 6.dp) {
                    Entry(u.name, detail = listed(u.email, roles.firstOrNull { it.id == u.role }?.name ?: u.role, u.staffName?.takeIf { it != u.name }), icon = Icons.Person) { shown = u }
                    if (!u.active || u.locked || u.mustChange) Tags {
                        if (!u.active) Tag("Cannot sign in", Tone.Bad)
                        if (u.locked) Tag("Locked after wrong passwords", Tone.Warn)
                        if (u.mustChange) Tag("Temporary password", Tone.Plain)
                    }
                }
            }
        }
    }
    if (adding) AccountSheet(null, roles, { adding = false }) { email, password -> adding = false; handover = email to password }
    shown?.let { u -> AccountSheet(u, roles, { shown = null }) { email, password -> shown = null; handover = email to password } }
    handover?.let { (email, password) -> HandoverSheet(email, password) { handover = null } }
}

/** The temporary password is shown once, so that it can be handed over. */
@Composable
private fun HandoverSheet(email: String, password: String, close: () -> Unit) {
    val context = androidx.compose.ui.platform.LocalContext.current
    val say = LocalMessages.current
    Sheet("Temporary password", close) {
        Column { Detail("Email", email); Detail("Password", password) }
        Notice("It is shown only now. Give it to the person yourself. They choose their own password when they first sign in.", Tone.Warn)
        Secondary("Copy", icon = Icons.Copy) { copyText(context, password, "Password"); say("Copied") }
        Primary("Done", onClick = close)
    }
}

@Composable
private fun AccountSheet(u: UserRow?, roles: List<Role>, close: () -> Unit, made: (String, String) -> Unit) {
    val api = LocalParts.current.api
    val me = LocalMe.current
    val act = doing()
    var name by rememberSaveable { mutableStateOf(u?.name.orEmpty()) }
    var email by rememberSaveable { mutableStateOf(u?.email.orEmpty()) }
    var role by rememberSaveable { mutableStateOf(u?.role ?: "employee") }
    var staffId by rememberSaveable { mutableStateOf(u?.staffId) }
    var staffName by rememberSaveable { mutableStateOf(u?.staffName) }
    var choosing by remember { mutableStateOf(false) }
    val people = one("staff-all") { it.staff(null, false) }
    val own = u?.id == me.id
    Sheet(u?.name ?: "Add an account", close) {
        Field("Name", name, { name = it.take(120) })
        if (u == null) Field("Email", email, { email = it.trim().take(200) }, keyboard = KeyboardType.Email) else Detail("Email", u.email)
        if (own) Note("You cannot change your own role.") else Choice(roles.map { it.id to it.name }, role, label = "Role", help = roles.firstOrNull { it.id == role }?.description) { role = it }
        Selector("Belongs to", staffName, placeholder = "No team member", help = "Employees and astrologers see the conversations of the person chosen here.") { choosing = true }
        if (u == null) Primary("Add", enabled = name.isNotBlank() && '@' in email, busy = act.busy) {
            val password = temporaryPassword()
            act.run("Account added") { api.addUser(body("email" to email, "name" to name.trim(), "role" to role, "password" to password, "staff_id" to staffId)); made(email, password) }
        } else {
            Primary("Save", enabled = name.isNotBlank(), busy = act.busy) {
                act.run("Saved") { api.changeUser(u.id, body("name" to name.trim(), "role" to role.takeIf { it != u.role }, "staff_id" to staffId.takeIf { it != u.staffId }, "clear_staff" to true.takeIf { staffId == null && u.staffId != null })); close() }
            }
            if (u.locked) Secondary("Unlock", enabled = !act.busy) { act.run("Unlocked") { api.changeUser(u.id, body("unlock" to true)); close() } }
            if (!own) {
                Secondary("Set a temporary password", enabled = !act.busy, icon = Icons.Lock) { val password = temporaryPassword(); act.run("Password set") { api.changeUser(u.id, body("new_password" to password)); made(u.email, password) } }
                Secondary(if (u.active) "Block sign-in" else "Allow sign-in", enabled = !act.busy, danger = u.active) { act.run(if (u.active) "Sign-in blocked" else "Sign-in allowed") { api.changeUser(u.id, body("is_active" to !u.active)); close() } }
            }
        }
    }
    if (choosing) PickSheet("Team member", people, people.value?.items.orEmpty().filter { it.active }, { it.name }, { choosing = false }, { listed(it.kind.capital(), it.team) }, none = "No team member") { p -> staffId = p?.id; staffName = p?.name; choosing = false }
}

/** Employees and astrologers whose conversations are analysed. They do not need an account. */
@Composable
fun TeamScreen() {
    val nav = LocalNavigator.current
    var kind by rememberSaveable { mutableStateOf("employee") }
    var shown by remember { mutableStateOf<StaffRow?>(null) }
    var adding by rememberSaveable { mutableStateOf(false) }
    val model = one("team") { it.staff(null, false) }
    Page("Team members", nav.back, refreshing = model.busy && model.value != null, refresh = model::reload, bottom = { Primary(if (kind == "employee") "Add an employee" else "Add an astrologer", icon = Icons.Plus) { adding = true } }) {
        item(key = "views") { Views(listOf("employee" to "Employees", "astrologer" to "Astrologers"), kind) { kind = it } }
        loaded(model) { d ->
            val rows = d.items.filter { it.kind == kind }
            if (rows.isEmpty()) item { Empty("Nobody here yet", "Add the people whose conversations are analysed.", Icons.People) }
            items(rows, key = { it.id }) { p ->
                Strip(spacing = 4.dp) {
                    Entry(p.name, detail = listed(p.team, p.aliases?.takeIf { it.isNotEmpty() }?.joinToString(", ", "also known as ")), icon = Icons.Person) { shown = p }
                    if (!p.active) Tags { Tag("No longer active") }
                }
            }
        }
    }
    if (adding) MemberSheet(null, kind) { adding = false }
    shown?.let { p -> MemberSheet(p, p.kind) { shown = null } }
}

@Composable
private fun MemberSheet(p: StaffRow?, kind: String, close: () -> Unit) {
    val api = LocalParts.current.api
    val act = doing()
    var name by rememberSaveable { mutableStateOf(p?.name.orEmpty()) }
    var team by rememberSaveable { mutableStateOf(p?.team.orEmpty()) }
    var aliases by rememberSaveable { mutableStateOf(p?.aliases.orEmpty().joinToString(", ")) }
    val names = aliases.split(',', '\n').map { it.trim() }.filter { it.isNotEmpty() }.distinct().take(20)
    Sheet(p?.name ?: if (kind == "employee") "Add an employee" else "Add an astrologer", close) {
        Field("Name", name, { name = it.take(120) })
        Field("Team (optional)", team, { team = it.take(80) })
        Field("Names in WhatsApp or Google Meet (optional)", aliases, { aliases = it.take(600) }, help = "Separate them with commas. They help to recognise who is speaking.")
        Row(Modifier.fillMaxWidth().padding(top = 4.dp), Arrangement.spacedBy(10.dp)) {
            if (p != null) Secondary(if (p.active) "No longer active" else "Active again", Modifier.weight(1f), enabled = !act.busy, danger = p.active) { act.run("Saved") { api.changeStaff(p.id, body("is_active" to !p.active)); close() } }
            Primary("Save", Modifier.weight(1f), enabled = name.isNotBlank(), busy = act.busy) {
                act.run("Saved") {
                    if (p == null) api.addStaff(body("kind" to kind, "name" to name.trim(), "team" to team.trim().ifEmpty { null }, "aliases" to names)) else api.changeStaff(p.id, body("name" to name.trim(), "team" to team.trim(), "aliases" to names))
                    close()
                }
            }
        }
    }
}
