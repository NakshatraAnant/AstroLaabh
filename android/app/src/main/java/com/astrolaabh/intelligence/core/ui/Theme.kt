package com.astrolaabh.intelligence.core.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextMotion
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.astrolaabh.intelligence.R

/**
 * The look of an observatory instrument: cool stone, dark ink, teal for what can be pressed and brass for evidence.
 * Text colours reach at least 5:1 contrast on the surfaces they are used on. Chart colours were checked for colour blindness.
 */
@Immutable
data class Palette(
    val dark: Boolean, val ground: Color, val surface: Color, val ink: Color, val muted: Color, val line: Color, val teal: Color, val onTeal: Color, val tealWash: Color, val brass: Color, val brassWash: Color,
    val red: Color, val redWash: Color, val amber: Color, val amberWash: Color, val green: Color, val greenWash: Color, val chartA: Color, val chartB: Color,
)

private val Light = Palette(
    false, ground = Color(0xFFEEF3F3), surface = Color.White, ink = Color(0xFF12262B), muted = Color(0xFF50646A), line = Color(0xFFD5DFE0), teal = Color(0xFF0F5257), onTeal = Color.White, tealWash = Color(0xFFDCECEC), brass = Color(0xFF7F5613), brassWash = Color(0xFFF4EAD6),
    red = Color(0xFFA33327), redWash = Color(0xFFF8E4E0), amber = Color(0xFF7D5200), amberWash = Color(0xFFF7EACB), green = Color(0xFF25684A), greenWash = Color(0xFFDDEFE5), chartA = Color(0xFF00889C), chartB = Color(0xFFB07D2B),
)
private val Dark = Palette(
    true, ground = Color(0xFF0E1B1E), surface = Color(0xFF172A2E), ink = Color(0xFFE7EFEF), muted = Color(0xFFA6B8BB), line = Color(0xFF2C4348), teal = Color(0xFF86CDD3), onTeal = Color(0xFF08282B), tealWash = Color(0xFF1F3F44), brass = Color(0xFFDDB062), brassWash = Color(0xFF3A3222),
    red = Color(0xFFF2A79B), redWash = Color(0xFF47251F), amber = Color(0xFFE8BF6B), amberWash = Color(0xFF413318), green = Color(0xFF8FD0AC), greenWash = Color(0xFF1D3D2E), chartA = Color(0xFF22A5B3), chartB = Color(0xFFC98F35),
)

private val Sans = FontFamily(Font(R.font.source_sans_regular, FontWeight.Normal), Font(R.font.source_sans_semibold, FontWeight.SemiBold))
private val Serif = FontFamily(Font(R.font.source_serif_semibold, FontWeight.SemiBold))

object Type {
    /** Exact glyph widths. With the default hinting, the percent sign of this font is measured as almost nothing. */
    private val heading = TextStyle(fontFamily = Serif, fontWeight = FontWeight.SemiBold, textMotion = TextMotion.Animated)
    val display = heading.copy(fontSize = 28.sp, lineHeight = 34.sp)
    val title = heading.copy(fontSize = 22.sp, lineHeight = 28.sp)
    val section = heading.copy(fontSize = 19.sp, lineHeight = 25.sp)
    val body = TextStyle(fontFamily = Sans, fontSize = 16.sp, lineHeight = 23.sp)
    val strong = body.copy(fontWeight = FontWeight.SemiBold)
    val small = TextStyle(fontFamily = Sans, fontSize = 14.sp, lineHeight = 20.sp)
    val smallStrong = small.copy(fontWeight = FontWeight.SemiBold)
    val tiny = TextStyle(fontFamily = Sans, fontSize = 13.sp, lineHeight = 18.sp)
    fun score(size: Float) = heading.copy(fontSize = size.sp, lineHeight = (size * 1.05f).sp)
}

private val LocalPalette = staticCompositionLocalOf { Light }

object Astro {
    val colors: Palette @Composable @ReadOnlyComposable get() = LocalPalette.current
}

@Composable
fun AstroTheme(choice: String = "system", content: @Composable () -> Unit) {
    val dark = choice == "dark" || (choice == "system" && isSystemInDarkTheme())
    val p = if (dark) Dark else Light
    val base = if (dark) darkColorScheme() else lightColorScheme()
    val scheme = base.copy(
        primary = p.teal, onPrimary = p.onTeal, primaryContainer = p.tealWash, onPrimaryContainer = p.ink, secondary = p.teal, onSecondary = p.onTeal, secondaryContainer = p.tealWash, onSecondaryContainer = p.ink, tertiary = p.brass, tertiaryContainer = p.brassWash, onTertiaryContainer = p.ink,
        background = p.ground, onBackground = p.ink, surface = p.surface, onSurface = p.ink, surfaceVariant = p.ground, onSurfaceVariant = p.muted, surfaceTint = p.surface, surfaceContainerLowest = p.surface, surfaceContainerLow = p.surface, surfaceContainer = p.surface, surfaceContainerHigh = p.surface, surfaceContainerHighest = p.ground,
        outline = p.muted, outlineVariant = p.line, error = p.red, onError = p.surface, errorContainer = p.redWash, onErrorContainer = p.red, inverseSurface = p.ink, inverseOnSurface = p.surface, inversePrimary = if (dark) Light.teal else Dark.teal,
    )
    val type = Typography(displaySmall = Type.display, headlineSmall = Type.title, titleLarge = Type.title, titleMedium = Type.section, titleSmall = Type.strong, bodyLarge = Type.body, bodyMedium = Type.small, bodySmall = Type.tiny, labelLarge = Type.strong, labelMedium = Type.smallStrong, labelSmall = Type.tiny)
    val shapes = Shapes(extraSmall = RoundedCornerShape(4.dp), small = RoundedCornerShape(6.dp), medium = RoundedCornerShape(8.dp), large = RoundedCornerShape(12.dp), extraLarge = RoundedCornerShape(16.dp))
    CompositionLocalProvider(LocalPalette provides p) { MaterialTheme(scheme, shapes, type, content) }
}
