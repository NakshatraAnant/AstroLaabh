package com.astrolaabh.intelligence.navigation

import android.Manifest
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicText
import androidx.compose.foundation.text.TextAutoSize
import androidx.compose.material3.Icon
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.toRoute
import com.astrolaabh.intelligence.Incoming
import com.astrolaabh.intelligence.Parts
import com.astrolaabh.intelligence.core.data.Saved
import com.astrolaabh.intelligence.core.data.SignIn
import com.astrolaabh.intelligence.core.ui.Astro
import com.astrolaabh.intelligence.core.ui.AstroTheme
import com.astrolaabh.intelligence.core.ui.Icons
import com.astrolaabh.intelligence.core.ui.LocalMe
import com.astrolaabh.intelligence.core.ui.LocalMessages
import com.astrolaabh.intelligence.core.ui.LocalParts
import com.astrolaabh.intelligence.core.ui.Type
import com.astrolaabh.intelligence.core.work.NoticeWorker
import com.astrolaabh.intelligence.feature.actions.ActionsScreen
import com.astrolaabh.intelligence.feature.admin.AccountScreen
import com.astrolaabh.intelligence.feature.admin.AuditScreen
import com.astrolaabh.intelligence.feature.admin.JobsScreen
import com.astrolaabh.intelligence.feature.admin.MoreScreen
import com.astrolaabh.intelligence.feature.admin.NoticesScreen
import com.astrolaabh.intelligence.feature.admin.RubricEditScreen
import com.astrolaabh.intelligence.feature.admin.RubricScreen
import com.astrolaabh.intelligence.feature.admin.RubricsScreen
import com.astrolaabh.intelligence.feature.admin.SystemSettingsScreen
import com.astrolaabh.intelligence.feature.admin.SystemStateScreen
import com.astrolaabh.intelligence.feature.admin.TeamScreen
import com.astrolaabh.intelligence.feature.admin.UsersScreen
import com.astrolaabh.intelligence.feature.conversations.AnalysisScreen
import com.astrolaabh.intelligence.feature.conversations.ConversationScreen
import com.astrolaabh.intelligence.feature.conversations.ConversationsScreen
import com.astrolaabh.intelligence.feature.conversations.ParameterScreen
import com.astrolaabh.intelligence.feature.home.AnalyticsScreen
import com.astrolaabh.intelligence.feature.home.HomeScreen
import com.astrolaabh.intelligence.feature.knowledge.AddDocumentScreen
import com.astrolaabh.intelligence.feature.knowledge.DocumentScreen
import com.astrolaabh.intelligence.feature.knowledge.KnowledgeScreen
import com.astrolaabh.intelligence.feature.meet.MeetImportScreen
import com.astrolaabh.intelligence.feature.meet.MeetScreen
import com.astrolaabh.intelligence.feature.people.PeopleScreen
import com.astrolaabh.intelligence.feature.people.PersonScreen
import com.astrolaabh.intelligence.feature.quality.CorrectionsScreen
import com.astrolaabh.intelligence.feature.quality.QualityScreen
import com.astrolaabh.intelligence.feature.quality.RunScreen
import com.astrolaabh.intelligence.feature.report.ApprovalsScreen
import com.astrolaabh.intelligence.feature.report.InternalReportScreen
import com.astrolaabh.intelligence.feature.report.SummaryEditScreen
import com.astrolaabh.intelligence.feature.report.SummaryScreen
import com.astrolaabh.intelligence.feature.review.ReviewScreen
import com.astrolaabh.intelligence.feature.signin.FirstPasswordScreen
import com.astrolaabh.intelligence.feature.signin.Opening
import com.astrolaabh.intelligence.feature.signin.SignInScreen
import com.astrolaabh.intelligence.feature.upload.AddScreen
import com.astrolaabh.intelligence.feature.upload.SendingScreen
import com.astrolaabh.intelligence.feature.upload.UploadScreen
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch

@Composable
fun AppRoot(parts: Parts, saved: Saved, opened: MutableStateFlow<Place?>, shared: MutableStateFlow<Incoming?>) = AstroTheme(saved.theme) {
    val scope = rememberCoroutineScope()
    val snackbar = remember { SnackbarHostState() }
    val say: (String) -> Unit = remember { { text -> scope.launch { snackbar.currentSnackbarData?.dismiss(); snackbar.showSnackbar(text) } } }
    val state by parts.session.value.collectAsState()
    val signOut: () -> Unit = { parts.scope.launch { parts.session.signOut() } }
    CompositionLocalProvider(LocalParts provides parts, LocalMessages provides say) {
        Box(Modifier.fillMaxSize().background(Astro.colors.ground)) {
            when (val now = state) {
                SignIn.Starting -> Opening(null, signOut)
                is SignIn.Waiting -> Opening(now.problem, signOut)
                is SignIn.Out -> SignInScreen(now.message)
                is SignIn.In -> if (now.me.mustChangePassword) FirstPasswordScreen(signOut) else CompositionLocalProvider(LocalMe provides now.me) { SignedIn(saved, opened, shared) }
            }
            SnackbarHost(snackbar, Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(bottom = 76.dp))
        }
    }
}

private data class Tab(val place: Place, val name: String, val icon: ImageVector)

private val TABS = listOf(Tab(HomePlace, "Home", Icons.Home), Tab(ConversationsPlace(), "Conversations", Icons.Chats), Tab(AddPlace, "Add", Icons.Plus), Tab(ActionsPlace(), "Actions", Icons.Flag), Tab(MorePlace, "More", Icons.Menu))

@Composable
private fun SignedIn(saved: Saved, opened: MutableStateFlow<Place?>, shared: MutableStateFlow<Incoming?>) {
    val nav = rememberNavController()
    val context = LocalContext.current
    val me = LocalMe.current
    val navigator = remember(nav) { Navigator({ nav.navigate(it) }, { if (nav.previousBackStackEntry != null) nav.popBackStack() }, { nav.navigate(it) { nav.currentDestination?.id?.let { id -> popUpTo(id) { inclusive = true } } } }) }
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { }
    LaunchedEffect(me.id) {
        NoticeWorker.start(context)
        if (saved.notify && Build.VERSION.SDK_INT >= 33 && !NoticeWorker.allowed(context)) ask.launch(Manifest.permission.POST_NOTIFICATIONS)
    }
    val target by opened.collectAsState()
    LaunchedEffect(target) { target?.let { navigator.open(it); opened.value = null } }
    val incoming by shared.collectAsState()
    LaunchedEffect(incoming) { if (incoming != null) navigator.open(UploadPlace("shared")) }

    CompositionLocalProvider(LocalNavigator provides navigator) {
        Column(Modifier.fillMaxSize()) {
            val here by nav.currentBackStackEntryAsState()
            val current = TABS.indexOfFirst { t -> here?.destination?.hasRoute(t.place::class) == true }
            val tabs = here == null || current >= 0 // detail pages use the full height
            if (saved.demo) SampleBanner()
            Box(Modifier.weight(1f).then(if (saved.demo) Modifier.consumeWindowInsets(WindowInsets.statusBars) else Modifier).then(if (tabs) Modifier.consumeWindowInsets(WindowInsets.navigationBars) else Modifier)) { Places(nav, shared) }
            if (tabs) Tabs(nav, current)
        }
    }
}

/** Always visible while the made-up data is shown, so that it is never taken for real results. */
@Composable
private fun SampleBanner() {
    val store = LocalParts.current.store
    Row(Modifier.fillMaxWidth().background(Astro.colors.brassWash).statusBarsPadding().clickable(role = Role.Button) { store.change { it.copy(demo = false) } }.padding(horizontal = 20.dp, vertical = 9.dp), Arrangement.spacedBy(10.dp), Alignment.CenterVertically) {
        Icon(Icons.Flask, null, Modifier.size(18.dp), Astro.colors.brass)
        Text("Sample data, not real customers", Modifier.weight(1f), Astro.colors.ink, style = Type.smallStrong)
        Text("Show real data", color = Astro.colors.brass, style = Type.smallStrong)
    }
}

@Composable
private fun Tabs(nav: NavHostController, current: Int) {
    val c = Astro.colors
    Row(Modifier.fillMaxWidth().background(c.surface).navigationBarsPadding().selectableGroup().padding(horizontal = 4.dp)) {
        TABS.forEachIndexed { n, tab ->
            val on = n == current
            Column(
                Modifier.weight(if (tab.name.length > 10) 1.5f else 1f).clip(RoundedCornerShape(10.dp)).selectable(on, role = Role.Tab) {
                    nav.navigate(tab.place) {
                        popUpTo(nav.graph.findStartDestination().id) { saveState = !on }
                        launchSingleTop = true
                        restoreState = !on && tab.place != HomePlace // lists opened from the overview lie on top of it, and restoring would bring them back
                    }
                }.heightIn(min = 60.dp).padding(vertical = 8.dp),
                Arrangement.spacedBy(3.dp, Alignment.CenterVertically), Alignment.CenterHorizontally,
            ) {
                Icon(tab.icon, null, Modifier.size(24.dp), if (on) c.teal else c.muted)
                // people who choose large letters still get the whole word: it becomes only as small as it has to
                BasicText(tab.name, style = Type.tiny, color = { if (on) c.teal else c.muted }, maxLines = 1, softWrap = false, autoSize = TextAutoSize.StepBased(6.sp, Type.tiny.fontSize, .25.sp))
            }
        }
    }
}

@Composable
private fun Places(nav: NavHostController, shared: MutableStateFlow<Incoming?>) = NavHost(nav, HomePlace, Modifier.fillMaxSize(), enterTransition = { fadeIn(tween(160)) }, exitTransition = { fadeOut(tween(120)) }) {
    composable<HomePlace> { HomeScreen() }
    composable<ConversationsPlace> { ConversationsScreen(it.toRoute()) }
    composable<AddPlace> { AddScreen() }
    composable<ActionsPlace> { ActionsScreen(it.toRoute()) }
    composable<MorePlace> { MoreScreen() }

    composable<UploadPlace> { UploadScreen(it.toRoute<UploadPlace>().kind, shared) }
    composable<SendingPlace> { SendingScreen(it.toRoute<SendingPlace>().id) }
    composable<ConversationPlace> { ConversationScreen(it.toRoute<ConversationPlace>().id) }
    composable<ReviewPlace> { entry -> entry.toRoute<ReviewPlace>().let { ReviewScreen(it.id, it.ref) } }
    composable<AnalysisPlace> { entry -> entry.toRoute<AnalysisPlace>().let { AnalysisScreen(it.id, it.revision) } }
    composable<ParameterPlace> { entry -> entry.toRoute<ParameterPlace>().let { ParameterScreen(it.id, it.key, it.revision) } }
    composable<InternalReportPlace> { InternalReportScreen(it.toRoute<InternalReportPlace>().id) }
    composable<SummaryPlace> { SummaryScreen(it.toRoute<SummaryPlace>().id) }
    composable<SummaryEditPlace> { SummaryEditScreen(it.toRoute<SummaryEditPlace>().id) }

    composable<NoticesPlace> { NoticesScreen() }
    composable<AnalyticsPlace> { AnalyticsScreen(it.toRoute<AnalyticsPlace>().view) }
    composable<PeoplePlace> { PeopleScreen(it.toRoute<PeoplePlace>().kind) }
    composable<PersonPlace> { entry -> entry.toRoute<PersonPlace>().let { PersonScreen(it.id, it.name) } }
    composable<ApprovalsPlace> { ApprovalsScreen() }
    composable<MeetPlace> { MeetScreen() }
    composable<MeetImportPlace> { MeetImportScreen(it.toRoute()) }
    composable<KnowledgePlace> { KnowledgeScreen() }
    composable<DocumentPlace> { DocumentScreen(it.toRoute<DocumentPlace>().versionId) }
    composable<AddDocumentPlace> { AddDocumentScreen(it.toRoute()) }
    composable<QualityPlace> { QualityScreen() }
    composable<RunPlace> { RunScreen(it.toRoute<RunPlace>().id) }
    composable<CorrectionsPlace> { CorrectionsScreen() }
    composable<RubricsPlace> { RubricsScreen() }
    composable<RubricPlace> { RubricScreen(it.toRoute<RubricPlace>().id) }
    composable<RubricEditPlace> { RubricEditScreen(it.toRoute<RubricEditPlace>().id) }
    composable<UsersPlace> { UsersScreen() }
    composable<TeamPlace> { TeamScreen() }
    composable<SystemSettingsPlace> { SystemSettingsScreen() }
    composable<SystemStatePlace> { SystemStateScreen() }
    composable<JobsPlace> { JobsScreen() }
    composable<AuditPlace> { AuditScreen() }
    composable<AccountPlace> { AccountScreen() }
}
