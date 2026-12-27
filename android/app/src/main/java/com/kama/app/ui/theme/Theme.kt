package com.kama.app.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

val KamaBlue = Color(0xFF1764E8)
val KamaInk = Color(0xFF10284B)
val KamaSlate = Color(0xFF52647B)
val KamaTeal = Color(0xFF11A8A0)
val KamaBackgroundLight = Color(0xFFF5F8FD)
val KamaBorderLight = Color(0xFFDCE5F2)

private val LightColors = lightColorScheme(
    primary = KamaBlue,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFE6EFFD),
    onPrimaryContainer = KamaInk,
    secondary = KamaTeal,
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFE0F6F2),
    onSecondaryContainer = Color(0xFF0A4D49),
    background = KamaBackgroundLight,
    onBackground = KamaInk,
    surface = Color.White,
    onSurface = KamaInk,
    surfaceVariant = Color(0xFFEBF1FA),
    onSurfaceVariant = KamaSlate,
    outline = Color(0xFFC8D8EF),
    outlineVariant = KamaBorderLight
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFF5B9BFF),
    onPrimary = Color(0xFF07224E),
    primaryContainer = Color(0xFF14356B),
    onPrimaryContainer = Color(0xFFDCEAFF),
    secondary = Color(0xFF2AD4CB),
    onSecondary = Color(0xFF043835),
    secondaryContainer = Color(0xFF0F4A46),
    onSecondaryContainer = Color(0xFFCFF7F3),
    background = Color(0xFF0B1220),
    onBackground = Color(0xFFE8EFFA),
    surface = Color(0xFF121C2E),
    onSurface = Color(0xFFE8EFFA),
    surfaceVariant = Color(0xFF1A2740),
    onSurfaceVariant = Color(0xFF9FB1C9),
    outline = Color(0xFF2D4061),
    outlineVariant = Color(0xFF22314D)
)

val KamaShapes = Shapes(
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(20.dp)
)

val KamaTypography = Typography(
    headlineMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 26.sp,
        lineHeight = 32.sp,
        letterSpacing = (-0.5).sp
    ),
    headlineSmall = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Bold,
        fontSize = 22.sp,
        lineHeight = 28.sp,
        letterSpacing = (-0.3).sp
    ),
    titleMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.SemiBold,
        fontSize = 16.sp,
        lineHeight = 22.sp
    ),
    bodyMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Normal,
        fontSize = 14.sp,
        lineHeight = 20.sp
    ),
    labelMedium = TextStyle(
        fontFamily = FontFamily.SansSerif,
        fontWeight = FontWeight.Medium,
        fontSize = 12.sp,
        lineHeight = 16.sp
    )
)

@Composable
fun KamaTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColors else LightColors,
        typography = KamaTypography,
        shapes = KamaShapes,
        content = content
    )
}
