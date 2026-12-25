package com.astrolaabh.intelligence

import com.astrolaabh.intelligence.core.data.Session
import com.astrolaabh.intelligence.core.net.Criterion
import com.astrolaabh.intelligence.core.net.RubricDefinition
import com.astrolaabh.intelligence.core.net.RubricParameter
import com.astrolaabh.intelligence.core.net.Scope
import com.astrolaabh.intelligence.core.net.body
import com.astrolaabh.intelligence.core.ui.clock
import com.astrolaabh.intelligence.core.ui.count
import com.astrolaabh.intelligence.core.ui.date
import com.astrolaabh.intelligence.core.ui.dateTime
import com.astrolaabh.intelligence.core.ui.day
import com.astrolaabh.intelligence.core.ui.due
import com.astrolaabh.intelligence.core.ui.listed
import com.astrolaabh.intelligence.core.ui.size
import com.astrolaabh.intelligence.core.ui.whole
import com.astrolaabh.intelligence.feature.admin.changes
import com.astrolaabh.intelligence.feature.admin.temporaryPassword
import com.astrolaabh.intelligence.feature.admin.weight
import com.astrolaabh.intelligence.feature.report.fileName
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SmallPartsTest {
    private val india = ZoneId.of("Asia/Kolkata")
    private val today = LocalDate.of(2026, 12, 25)

    @Test fun timesAreShownInTheZoneOfThePhone() {
        assertEquals("4:05 pm", day("2026-12-25T10:35:00+00:00", india, today))
        assertEquals("24 Dec", day("2026-12-24T10:35:00Z", india, today))
        assertEquals("31 Dec 2025", day("2025-12-31T10:35:00Z", india, today))
        assertEquals("25 Dec 2026, 12:10 am", dateTime("2026-12-24T18:40:00.123456+00:00", india))
        assertEquals("2 Jan 2027", date("2027-01-02", india))
        assertEquals("", day("not a time", india, today))
        assertEquals("", date(null, india))
    }

    @Test fun dueDatesSayHowUrgentTheyAre() {
        assertEquals("Due today", due("2026-12-25T18:00:00+05:30", india, today))
        assertEquals("Due tomorrow", due("2026-12-26T00:30:00+05:30", india, today))
        assertEquals("Due yesterday", due("2026-12-24T18:00:00+05:30", india, today))
        assertEquals("4 days late", due("2026-12-21T18:00:00+05:30", india, today))
        assertEquals("Due 3 Jan 2027", due("2027-01-03T10:00:00+05:30", india, today))
    }

    @Test fun numbersAreReadable() {
        assertEquals("4:09", clock(249_000)); assertEquals("1:04:09", clock(3_849_000)); assertEquals("0:00", clock(-5))
        assertEquals("1 KB", size(12)); assertEquals("4.2 MB", size(4_200_000)); assertEquals("", size(-1))
        assertEquals("1 chat", count(1, "chat")); assertEquals("1,200 chats", count(1200, "chat")); assertEquals("–", whole(null)); assertEquals("73", whole(72.6))
        assertEquals("Sales, 24 Dec", listed("Sales", null, " ", "24 Dec")); assertEquals("20", weight(20.0)); assertEquals("12.5", weight(12.5))
    }

    @Test fun fileNamesAreSafe() {
        assertEquals("Consultation – Priya.pdf".replace("–", "").replace("  ", " "), fileName("Consultation – Priya", ".pdf"))
        assertEquals("पुखराज report.pdf", fileName("पुखराज: report?", ".pdf"))
        assertEquals("Report.csv", fileName("///", ".csv"))
        assertEquals(-1, fileName("../../etc/passwd", ".txt").indexOf('/'))
    }

    @Test fun onlySecureAddressesAreAccepted() {
        assertEquals("https://192.168.1.20:8443/", Session.address(" 192.168.1.20:8443 ").toString())
        assertEquals("https://astro.example.com/", Session.address("https://astro.example.com/login?x=1").toString())
        assertNull(Session.address("http://astro.example.com")); assertNull(Session.address("")); assertNull(Session.address("my server"))
    }

    @Test fun temporaryPasswordsFollowTheServersRule() = repeat(200) {
        val p = temporaryPassword()
        assertTrue(p, p.length >= 10 && p.any(Char::isLetter) && p.any(Char::isDigit) && p.toSet().size >= 5 && p.none { it in "il1o0O" })
    }

    @Test fun onlyChangedPartsOfARubricAreSent() {
        val before = RubricDefinition(parameters = listOf(RubricParameter("a", "A", 60.0, "s", "w", criteria = listOf(Criterion("x", "text", "yes", "no"), Criterion("y", "other"))), RubricParameter("b", "B", 40.0)))
        assertTrue(changes(before, before).isEmpty())
        val after = before.copy(parameters = listOf(before.parameters[0].copy(weight = 55.0, criteria = listOf(Criterion("x", "new text", "yes", "no"), Criterion("y", "other"))), before.parameters[1]))
        assertEquals(listOf(body("key" to "a", "weight" to 55.0, "criteria" to listOf(body("key" to "x", "text" to "new text")))), changes(before, after))
    }

    @Test fun filtersAreSentToTheServer() {
        val query = Scope(days = 7, team = "Sales", type = "sales", demo = true).query(Instant.parse("2026-12-25T10:35:20Z")).toMap()
        assertEquals("2026-12-18T10:00:00Z", query["since"]); assertEquals("Sales", query["team"]); assertEquals(true, query["demo"]); assertNull(query["risk"])
        assertNull(Scope(days = null).query().toMap()["since"])
    }
}
