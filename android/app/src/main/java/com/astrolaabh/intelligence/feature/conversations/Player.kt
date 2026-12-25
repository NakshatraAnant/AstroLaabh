package com.astrolaabh.intelligence.feature.conversations

import androidx.annotation.OptIn
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player as MediaPlayer
import androidx.media3.common.util.UnstableApi
import androidx.media3.datasource.okhttp.OkHttpDataSource
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import com.astrolaabh.intelligence.Parts
import com.astrolaabh.intelligence.core.net.Media
import com.astrolaabh.intelligence.core.ui.*
import kotlinx.coroutines.delay

/** Plays the original recording from the server. Nothing is stored on the phone. */
@Stable
class Playback(context: android.content.Context, parts: Parts, media: Media) {
    @OptIn(UnstableApi::class)
    private val player = ExoPlayer.Builder(context).setMediaSourceFactory(DefaultMediaSourceFactory(OkHttpDataSource.Factory(parts.api.http.client)))
        .setAudioAttributes(AudioAttributes.Builder().setUsage(C.USAGE_MEDIA).setContentType(C.AUDIO_CONTENT_TYPE_SPEECH).build(), true).setHandleAudioBecomingNoisy(true).build()
    private val source = MediaItem.fromUri(parts.api.http.url("media/${media.id}").toString())
    private var stopAt = Long.MAX_VALUE
    var playing by mutableStateOf(false)
        private set
    var at by mutableLongStateOf(0L)
        private set
    var problem by mutableStateOf<String?>(null)
        private set
    val length = media.durationMs ?: 0L

    init {
        player.addListener(object : MediaPlayer.Listener {
            override fun onIsPlayingChanged(isPlaying: Boolean) { playing = isPlaying }
            override fun onPlayerError(error: PlaybackException) { problem = "The recording cannot be played right now. Check the connection and try again." }
        })
    }

    fun play(from: Long = at, until: Long? = null) {
        problem = null
        stopAt = until ?: Long.MAX_VALUE
        if (player.playbackState == MediaPlayer.STATE_IDLE) {
            player.setMediaItem(source, from)
            player.prepare()
        } else if (from != at || player.playbackState == MediaPlayer.STATE_ENDED) player.seekTo(from)
        at = from
        player.play()
    }

    fun pause() = player.pause()
    fun move(to: Long) {
        at = to
        if (player.playbackState != MediaPlayer.STATE_IDLE) player.seekTo(to)
    }

    suspend fun follow() {
        while (playing) {
            at = player.currentPosition
            if (at >= stopAt) player.pause()
            delay(200)
        }
    }

    fun close() = player.release()
}

@Composable
fun playback(media: Media): Playback {
    val context = LocalContext.current
    val parts = LocalParts.current
    val p = remember(media.id) { Playback(context.applicationContext, parts, media) }
    DisposableEffect(p) { onDispose { p.close() } }
    LifecycleEventEffect(Lifecycle.Event.ON_STOP) { p.pause() }
    LaunchedEffect(p.playing) { p.follow() }
    return p
}

@Composable
fun Player(media: Media, from: Long = 0, modifier: Modifier = Modifier, playback: Playback = playback(media)) {
    LaunchedEffect(playback, from) { if (!playback.playing) playback.move(from) }
    Column(modifier) {
        Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(6.dp), Alignment.CenterVertically) {
            IconAction(if (playback.playing) Icons.Pause else Icons.Play, if (playback.playing) "Pause" else "Play recording") { if (playback.playing) playback.pause() else playback.play() }
            val length = playback.length.coerceAtLeast(1)
            Slider(playback.at.coerceIn(0, length).toFloat(), { playback.move(it.toLong()) }, Modifier.weight(1f).semantics { contentDescription = "Position in the recording" }, valueRange = 0f..length.toFloat(), colors = SliderDefaults.colors(inactiveTrackColor = Astro.colors.line))
            Text("${clock(playback.at)} of ${clock(playback.length)}", color = Astro.colors.muted, style = Type.tiny)
        }
        playback.problem?.let { Note(it, color = Astro.colors.red) }
    }
}
