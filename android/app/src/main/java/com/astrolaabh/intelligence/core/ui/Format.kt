package com.astrolaabh.intelligence.core.ui

import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale
import kotlin.math.roundToInt

private val DAY = DateTimeFormatter.ofPattern("d MMM", Locale.ENGLISH)
private val DAY_YEAR = DateTimeFormatter.ofPattern("d MMM yyyy", Locale.ENGLISH)
private val TIME = DateTimeFormatter.ofPattern("h:mm a", Locale.ENGLISH)

fun instant(text: String?): Instant? = text?.let { runCatching { OffsetDateTime.parse(it).toInstant() }.recoverCatching { _ -> Instant.parse(it) }.getOrNull() }

/** "4:05 pm" today, "24 Dec" this year, "24 Dec 2025" before. */
fun day(text: String?, zone: ZoneId = ZoneId.systemDefault(), today: LocalDate = LocalDate.now(zone)): String {
    val at = (instant(text) ?: return "").atZone(zone)
    return when {
        at.toLocalDate() == today -> TIME.format(at).lowercase()
        at.year == today.year -> DAY.format(at)
        else -> DAY_YEAR.format(at)
    }
}

fun date(text: String?, zone: ZoneId = ZoneId.systemDefault()): String = (instant(text)?.atZone(zone)?.let(DAY_YEAR::format) ?: runCatching { DAY_YEAR.format(LocalDate.parse(text)) }.getOrNull()).orEmpty()
fun dateTime(text: String?, zone: ZoneId = ZoneId.systemDefault()): String = instant(text)?.atZone(zone)?.let { "${DAY_YEAR.format(it)}, ${TIME.format(it).lowercase()}" }.orEmpty()

fun due(text: String?, zone: ZoneId = ZoneId.systemDefault(), today: LocalDate = LocalDate.now(zone)): String {
    val at = instant(text)?.atZone(zone)?.toLocalDate() ?: return ""
    return when (val days = ChronoUnit.DAYS.between(today, at).toInt()) {
        0 -> "Due today"
        1 -> "Due tomorrow"
        -1 -> "Due yesterday"
        in Int.MIN_VALUE..-2 -> "${-days} days late"
        else -> "Due ${if (at.year == today.year) DAY.format(at) else DAY_YEAR.format(at)}"
    }
}

/** Position in a recording: 4:09 or 1:04:09. */
fun clock(ms: Long): String = Duration.ofMillis(ms.coerceAtLeast(0)).let { d ->
    if (d.toHours() > 0) "%d:%02d:%02d".format(d.toHours(), d.toMinutes() % 60, d.seconds % 60) else "%d:%02d".format(d.toMinutes(), d.seconds % 60)
}

fun size(bytes: Long): String = when {
    bytes < 0 -> ""
    bytes < 1_000_000 -> "${(bytes / 1000).coerceAtLeast(1)} KB"
    else -> "%.1f MB".format(Locale.ENGLISH, bytes / 1_000_000.0)
}

fun whole(value: Double?): String = value?.roundToInt()?.toString() ?: "–"
fun count(n: Int, one: String, many: String = one + "s"): String = "%,d %s".format(Locale.ENGLISH, n, if (n == 1) one else many)
fun String.capital(): String = replaceFirstChar { it.uppercase(Locale.ENGLISH) }

/** "Sales, Priya, 24 Dec" without empty parts. */
fun listed(vararg parts: String?): String = parts.filterNot { it.isNullOrBlank() }.joinToString(", ")
