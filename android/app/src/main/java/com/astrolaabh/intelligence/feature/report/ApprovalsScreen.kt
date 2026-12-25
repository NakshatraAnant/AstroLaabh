package com.astrolaabh.intelligence.feature.report

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import com.astrolaabh.intelligence.core.ui.*
import com.astrolaabh.intelligence.navigation.*

/** All customer summaries, those waiting for approval first. */
@Composable
fun ApprovalsScreen() {
    val nav = LocalNavigator.current
    val saved by LocalParts.current.store.values.collectAsState()
    var status by rememberSaveable { mutableStateOf("in_review") }
    val list = rememberLazyListState()
    val model = many("customer-reports-$status-${saved.demo}", { it.id }) { api, offset -> api.customerReports(status, saved.demo, offset) }
    LoadMore(list, model)
    Page("Reports and approvals", nav.back, list, model.busy && model.value != null, model::reload) {
        item(key = "views") { Views(listOf("in_review" to "To approve", "draft" to "Drafts", "rejected" to "Sent back", "approved" to "Approved", "all" to "All"), status) { status = it } }
        loaded(model) { rows ->
            if (rows.isEmpty()) item { Empty(if (status == "in_review") "Nothing to approve" else "No summaries here", "Customer summaries are written from an analysed consultation. Each one needs a person's approval.", Icons.Done) }
            items(rows, key = { it.id }) { r ->
                Column(Modifier.fillMaxWidth().background(Astro.colors.surface).clickable(role = Role.Button) { nav.open(SummaryPlace(r.conversationId)) }.padding(horizontal = 20.dp, vertical = 14.dp), Arrangement.spacedBy(6.dp)) {
                    Text(r.title, color = Astro.colors.ink, style = Type.strong)
                    Note(listed(r.customer, r.staff, day(r.updatedAt)))
                    Tags {
                        REPORT_STATUS[r.status]?.let { (text, tone) -> Tag(text, tone) }
                        if (r.openChecks > 0 && r.status != "approved") Tag(count(r.openChecks, "point") + " to confirm", Tone.Warn)
                        if (r.revision > 1) Tag("Version ${r.revision}")
                    }
                }
            }
        }
    }
}
