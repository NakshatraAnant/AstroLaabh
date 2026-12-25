package com.astrolaabh.intelligence.core.ui

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.unit.dp

/** One set of line icons drawn for this app on a 24-unit grid. */
object Icons {
    val Home = line("M4 11.5L12 5l8 6.5V19a1 1 0 0 1-1 1h-4.5v-5h-5v5H5a1 1 0 0 1-1-1z")
    val Chats = line("M5 5h14a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-7l-4.5 4v-4H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM8 9h8M8 12h5")
    val Plus = line("M12 5v14M5 12h14")
    val Flag = line("M6 21V4M6 5h11l-2 4 2 4H6")
    val Menu = line("M5 7h14M5 12h14M5 17h14")
    val Bell = line("M6 10a6 6 0 0 1 12 0c0 5 2 6 2 7H4c0-1 2-2 2-7zM10 20a2 2 0 0 0 4 0")
    val Back = line("M15 5l-7 7 7 7", mirrored = true)
    val Next = line("M9 5l7 7-7 7", mirrored = true)
    val Down = line("M5 9l7 7 7-7")
    val Up = line("M5 15l7-7 7 7")
    val Close = line("M6 6l12 12M18 6L6 18")
    val Check = line("M5 12.5l4.5 4.5L19 7.5")
    val Done = line("M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18zM8 12.5l2.7 2.7L16 9.5")
    val Alert = line("M12 4l9 16H3zM12 10v4.5M12 17.2v.1")
    val Info = line("M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18zM12 11v5.5M12 7.7v.1")
    val Question = line("M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18zM9.5 9.5a2.5 2.5 0 1 1 3.6 2.2c-.8.4-1.1.9-1.1 1.8M12 16.7v.1")
    val Search = line("M11 5a6 6 0 1 0 0 12a6 6 0 1 0 0-12zM15.5 15.5L20 20")
    val Filter = line("M4 7h9M18 7h2M15.5 4.7v4.6M4 17h2M11 17h9M8.5 14.7v4.6")
    val Edit = line("M5 19l1-4L16.5 4.5l3 3L9 18zM14 7l3 3")
    val Trash = line("M5 7h14M10 7V4.5h4V7M7 7l1 13h8l1-13M10.5 11v5.5M13.5 11v5.5")
    val Share = line("M12 15V4M8 7.5L12 3.5l4 4M5 12v7a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-7")
    val Save = line("M12 4v11M8 11.5l4 4 4-4M5 19.5h14")
    val Copy = line("M9 9h10v11H9zM5 15V4h10")
    val Play = solid("M8 5.5v13l11-6.5z")
    val Pause = solid("M7 5.5h3.5v13H7zM13.5 5.5H17v13h-3.5z")
    val Mic = line("M12 4a2.5 2.5 0 0 0-2.5 2.5v5a2.5 2.5 0 0 0 5 0v-5A2.5 2.5 0 0 0 12 4zM6.5 11.5a5.5 5.5 0 0 0 11 0M12 17v3.5")
    val Phone = line("M6.5 4H10l1.5 4.5-2 1.5a11 11 0 0 0 4.5 4.5l1.5-2L20 14v3.5a2 2 0 0 1-2.2 2A15 15 0 0 1 4.5 6.2A2 2 0 0 1 6.5 4z")
    val Video = line("M4 7h11v10H4zM15 10.5l5-3v9l-5-3")
    val Image = line("M4 5h16v14H4zM4 16l5-5 4 4 2.5-2.5L20 17M15.5 9v.1")
    val Document = line("M7 3.5h7l4 4V20H7zM14 3.5V8h4M9.5 12h6M9.5 15.5h6")
    val Book = line("M5 5.5A1.5 1.5 0 0 1 6.5 4H19v13H6.5A1.5 1.5 0 0 0 5 18.5zM5 18.5A1.5 1.5 0 0 0 6.5 20H19v-3M9 8h6")
    val Gem = line("M7 5h10l4 5-9 10L3 10zM3 10h18M9 10l3 10 3-10")
    val Person = line("M12 4a3.7 3.7 0 1 0 0 7.4a3.7 3.7 0 1 0 0-7.4zM5 20c0-4 3-6 7-6s7 2 7 6")
    val People = line("M9 5a3.2 3.2 0 1 0 0 6.4a3.2 3.2 0 1 0 0-6.4zM3 19c0-3.5 2.5-5 6-5s6 1.5 6 5M15.5 5.3a3.2 3.2 0 0 1 0 5.9M17.5 14.3c2.2.6 3.5 2.1 3.5 4.7")
    val Star = line("M12 4v16M4 12h16M7.5 7.5l9 9M16.5 7.5l-9 9")
    val Chart = line("M5 19v-7M12 19V5M19 19v-5")
    val Clock = line("M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17zM12 7.5V12l3 2")
    val Shield = line("M12 3.5l7 2.5v5.5c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z")
    val Rubric = line("M4 6h2M4 12h2M4 18h2M10 6h10M10 12h10M10 18h6")
    val Flask = line("M9.5 4h5M10.5 4v6L5.5 18.5A1 1 0 0 0 6.4 20h11.2a1 1 0 0 0 .9-1.5L13.5 10V4M8 15h8")
    val Settings = line("M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6zM12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1")
    val History = line("M4 12a8 8 0 1 0 2.5-5.8M4 4.5V8h3.5M12 8v4.5l3 1.5")
    val Lock = line("M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3")
    val Leave = line("M10 5H5v14h5M14 8l4 4-4 4M9 12h9")
    val Refresh = line("M19 12a7 7 0 1 1-2.1-5M19 4v4h-4")
    val Eye = line("M3 12c2.5-4.5 5.5-6.5 9-6.5s6.5 2 9 6.5c-2.5 4.5-5.5 6.5-9 6.5S5.5 16.5 3 12zM12 9.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5z")
    val Undo = line("M8.5 8H15a4.5 4.5 0 0 1 0 9H8M8.5 8l3-3.5M8.5 8l3 3.5")
    val Calendar = line("M5 6.5h14V20H5zM5 10.5h14M9 4v4M15 4v4")
    val Server = line("M5 5h14v5.5H5zM5 13.5h14V19H5zM8 7.8v.1M8 16.3v.1")
    val Quote = line("M9 7c-2.5 1-4 3-4 6v4h5v-5H7.5M19 7c-2.5 1-4 3-4 6v4h5v-5h-2.5")
    val Paste = line("M9 5H6v15h12V5h-3M9 3.5h6V7H9z")
    val More = line("M12 6v.1M12 12v.1M12 18v.1", width = 3f)

    private fun line(path: String, mirrored: Boolean = false, width: Float = 1.7f) = ImageVector.Builder(defaultWidth = 24.dp, defaultHeight = 24.dp, viewportWidth = 24f, viewportHeight = 24f, autoMirror = mirrored)
        .addPath(addPathNodes(path), stroke = SolidColor(Color.Black), strokeLineWidth = width, strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round).build()

    private fun solid(path: String) = ImageVector.Builder(defaultWidth = 24.dp, defaultHeight = 24.dp, viewportWidth = 24f, viewportHeight = 24f).addPath(addPathNodes(path), fill = SolidColor(Color.Black)).build()
}
