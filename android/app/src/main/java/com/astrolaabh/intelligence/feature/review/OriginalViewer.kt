package com.astrolaabh.intelligence.feature.review

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.dp
import androidx.core.graphics.createBitmap
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.astrolaabh.intelligence.Parts
import com.astrolaabh.intelligence.core.net.Failure
import com.astrolaabh.intelligence.core.net.Media
import com.astrolaabh.intelligence.core.ui.*
import java.io.File
import java.util.UUID
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** The uploaded pictures or PDF pages, full screen and zoomable. */
@Composable
fun OriginalViewer(media: List<Media>, start: Int, close: () -> Unit) {
    val parts = LocalParts.current
    val files = media.filter { it.mime.startsWith("image/") || it.mime == "application/pdf" }
    var attempt by remember { mutableIntStateOf(0) }
    val pages by produceState<Result<List<suspend () -> Bitmap>>?>(null, files, attempt) { value = null; value = tried { files.flatMap { open(parts, it) } } }
    Dialog(close, DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        Column(Modifier.fillMaxSize().background(Astro.colors.ground).safeDrawingPadding()) {
            val list = pages?.getOrNull()
            val pager = rememberPagerState(start.coerceAtLeast(0)) { list?.size ?: 0 }
            Row(Modifier.fillMaxWidth().padding(horizontal = 6.dp), Arrangement.spacedBy(4.dp), Alignment.CenterVertically) {
                IconAction(Icons.Close, "Close", close)
                Text(if (list.isNullOrEmpty()) "Original" else "Page ${pager.currentPage + 1} of ${list.size}", color = Astro.colors.ink, style = Type.strong)
            }
            if (pages == null) Waiting("Opening the original") else if (list == null) NotShown(pages) { attempt++ } else HorizontalPager(pager, Modifier.weight(1f)) { n -> Zoomable(list[n]) }
        }
    }
}

/** Without a network, or with a file that this phone cannot draw. */
private suspend fun <T> tried(load: suspend () -> T): Result<T> = try {
    Result.success(load())
} catch (e: CancellationException) {
    throw e
} catch (e: Failure) {
    Result.failure(e)
} catch (e: Exception) { // Android's own reader for PDF files throws many kinds
    Result.failure(Failure("unreadable", "This phone cannot show the file.", cause = e))
}

@Composable
private fun NotShown(result: Result<*>?, again: () -> Unit) = (result?.exceptionOrNull() as? Failure)?.let { Problem(it, again) } ?: Unit

@Composable
private fun Zoomable(load: suspend () -> Bitmap) {
    var attempt by remember { mutableIntStateOf(0) }
    val picture by produceState<Result<Bitmap>?>(null, load, attempt) { value = null; value = tried(load) }
    var scale by remember { mutableFloatStateOf(1f) }
    var shift by remember { mutableStateOf(Offset.Zero) }
    Box(Modifier.fillMaxSize().clipToBounds().pointerInput(Unit) {
        // One finger keeps turning pages until the picture is enlarged.
        awaitZoom { zoom, pan ->
            scale = (scale * zoom).coerceIn(1f, 6f)
            shift = if (scale == 1f) Offset.Zero else Offset((shift.x + pan.x).coerceIn(-size.width * (scale - 1) / 2, size.width * (scale - 1) / 2), (shift.y + pan.y).coerceIn(-size.height * (scale - 1) / 2, size.height * (scale - 1) / 2))
            scale > 1f
        }
    }, Alignment.Center) {
        val shown = picture
        if (shown == null) Waiting("Loading") else if (shown.isFailure) NotShown(shown) { attempt++ } else shown.getOrNull()?.let {
            Image(it.asImageBitmap(), "Original page", Modifier.fillMaxSize().graphicsLayer { scaleX = scale; scaleY = scale; translationX = shift.x; translationY = shift.y }, contentScale = ContentScale.Fit)
        }
    }
}

private suspend fun androidx.compose.ui.input.pointer.PointerInputScope.awaitZoom(change: (Float, Offset) -> Boolean) {
    awaitPointerEventScope {
        var enlarged = false
        while (true) {
            val event = awaitPointerEvent()
            val down = event.changes.filter { it.pressed && it.previousPressed }
            if (down.isEmpty()) continue
            if (down.size < 2 && !enlarged) continue
            val centre = down.fold(Offset.Zero) { a, p -> a + p.position } / down.size.toFloat()
            val before = down.fold(Offset.Zero) { a, p -> a + p.previousPosition } / down.size.toFloat()
            val spread = down.sumOf { (it.position - centre).getDistance().toDouble() }
            val was = down.sumOf { (it.previousPosition - before).getDistance().toDouble() }
            enlarged = change(if (down.size > 1 && was > 0) (spread / was).toFloat() else 1f, centre - before)
            event.changes.forEach { it.consume() }
        }
    }
}

/** Pages are decoded one at a time and scaled down, so that large pictures do not fill the memory. */
private suspend fun open(parts: Parts, media: Media): List<suspend () -> Bitmap> {
    val file = File(parts.shared, "original-${media.id}")
    suspend fun fetched(): File {
        if (!file.isFile) {
            val part = File(parts.shared, UUID.randomUUID().toString())
            parts.api.download("media/${media.id}", part)
            part.renameTo(file)
        }
        return file
    }
    if (media.mime != "application/pdf") return listOf(suspend {
        val from = fetched()
        withContext(Dispatchers.IO) {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeFile(from.path, bounds)
            var sample = 1
            while (bounds.outWidth / (sample * 2) >= 1080 || bounds.outHeight / (sample * 2) >= 3200) sample *= 2
            BitmapFactory.decodeFile(from.path, BitmapFactory.Options().apply { inSampleSize = sample }) ?: throw Failure("unreadable", "This picture cannot be shown.")
        }
    })
    val source = fetched()
    val count = withContext(Dispatchers.IO) { ParcelFileDescriptor.open(source, ParcelFileDescriptor.MODE_READ_ONLY).use { fd -> PdfRenderer(fd).use { it.pageCount } } }
    return List(count) { n ->
        suspend {
            withContext(Dispatchers.IO) {
                ParcelFileDescriptor.open(source, ParcelFileDescriptor.MODE_READ_ONLY).use { fd ->
                    PdfRenderer(fd).use { pdf ->
                        pdf.openPage(n).use { page ->
                            val scale = 1440f / page.width
                            createBitmap(1440, (page.height * scale).toInt().coerceAtMost(4096)).also { it.eraseColor(android.graphics.Color.WHITE); page.render(it, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY) }
                        }
                    }
                }
            }
        }
    }
}
