package com.pauselab.elder.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import androidx.compose.material3.Typography
import androidx.compose.material3.MotionScheme
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi

/**
 * M3 Expressive 主题:严格按用户指定的 Purple 色板实现。
 * - 浅色:primary #6750A4
 * - 深色:primary #D2BCFC
 */

// 浅色角色
private val Primary = Color(0xFF6750A4)
private val OnPrimary = Color(0xFFFFFFFF)
private val PrimaryContainer = Color(0xFFEADDFF)
private val OnPrimaryContainer = Color(0xFF21005D)
private val Secondary = Color(0xFF635A75)
private val SecondaryContainer = Color(0xFFE8DEF8)
private val OnSecondaryContainer = Color(0xFF1D192B)
private val TertiaryContainer = Color(0xFFFFD8E4)
private val OnTertiaryContainer = Color(0xFF31111D)
private val Surface = Color(0xFFFEF7FF)
private val SurfaceContainerLow = Color(0xFFF7F2FA)
private val SurfaceContainer = Color(0xFFF3EDF7)
private val SurfaceContainerHigh = Color(0xFFECE6F0)
private val SurfaceContainerHighest = Color(0xFFE6E0E9)
private val OnSurface = Color(0xFF1D1B20)
private val OnSurfaceVariant = Color(0xFF49454F)
private val Outline = Color(0xFF79747E)
private val OutlineVariant = Color(0xFFCAC4D0)
private val InverseSurface = Color(0xFF322F35)
private val InverseOnSurface = Color(0xFFF5EFF7)
private val InversePrimary = Color(0xFFD0BCFF)
private val ErrorLight = Color(0xFFB3261E)
private val OnError = Color(0xFFFFFFFF)
private val ErrorContainer = Color(0xFFF9DEDC)
private val OnErrorContainer = Color(0xFF410E0B)
private val Ok = Color(0xFF1E7A59)
private val OkBg = Color(0xFFDDF0E7)

// 深色角色
private val PrimaryDark = Color(0xFFD2BCFC)
private val OnPrimaryDark = Color(0xFF32226F)
private val PrimaryContainerDark = Color(0xFF4C3889)
private val OnPrimaryContainerDark = Color(0xFFE9DDFF)
private val SecondaryDark = Color(0xFFCDC1E1)
private val SecondaryContainerDark = Color(0xFF4B425D)
private val OnSecondaryContainerDark = Color(0xFFE9DDFD)
private val TertiaryContainerDark = Color(0xFF6C3644)
private val OnTertiaryContainerDark = Color(0xFFFDDAE1)
private val SurfaceDark = Color(0xFF141317)
private val SurfaceContainerLowDark = Color(0xFF1C1B1F)
private val SurfaceContainerDark = Color(0xFF201F23)
private val SurfaceContainerHighDark = Color(0xFF2B292D)
private val SurfaceContainerHighestDark = Color(0xFF363438)
private val OnSurfaceDark = Color(0xFFE4E1E7)
private val OnSurfaceVariantDark = Color(0xFFC9C4D1)
private val OutlineDark = Color(0xFF938F9B)
private val OutlineVariantDark = Color(0xFF494550)
private val InverseSurfaceDark = Color(0xFFE4E1E7)
private val InverseOnSurfaceDark = Color(0xFF313034)
private val InversePrimaryDark = Color(0xFF6750A4)
private val ErrorDark = Color(0xFFF2B8B5)
private val OnErrorDark = Color(0xFF601410)
private val ErrorContainerDark = Color(0xFF8C1D18)
private val OnErrorContainerDark = Color(0xFFF9DEDC)
private val OkDark = Color(0xFF46C98C)

private val LightColors = lightColorScheme(
    primary = Primary, onPrimary = OnPrimary,
    primaryContainer = PrimaryContainer, onPrimaryContainer = OnPrimaryContainer,
    secondary = Secondary,
    secondaryContainer = SecondaryContainer, onSecondaryContainer = OnSecondaryContainer,
    tertiaryContainer = TertiaryContainer, onTertiaryContainer = OnTertiaryContainer,
    surface = Surface,
    surfaceContainerLow = SurfaceContainerLow,
    surfaceContainer = SurfaceContainer,
    surfaceContainerHigh = SurfaceContainerHigh,
    surfaceContainerHighest = SurfaceContainerHighest,
    onSurface = OnSurface, onSurfaceVariant = OnSurfaceVariant,
    outline = Outline, outlineVariant = OutlineVariant,
    inverseSurface = InverseSurface, inverseOnSurface = InverseOnSurface,
    inversePrimary = InversePrimary,
    error = ErrorLight, onError = OnError,
    errorContainer = ErrorContainer, onErrorContainer = OnErrorContainer,
)

private val DarkColors = darkColorScheme(
    primary = PrimaryDark, onPrimary = OnPrimaryDark,
    primaryContainer = PrimaryContainerDark, onPrimaryContainer = OnPrimaryContainerDark,
    secondary = SecondaryDark,
    secondaryContainer = SecondaryContainerDark, onSecondaryContainer = OnSecondaryContainerDark,
    tertiaryContainer = TertiaryContainerDark, onTertiaryContainer = OnTertiaryContainerDark,
    surface = SurfaceDark,
    surfaceContainerLow = SurfaceContainerLowDark,
    surfaceContainer = SurfaceContainerDark,
    surfaceContainerHigh = SurfaceContainerHighDark,
    surfaceContainerHighest = SurfaceContainerHighestDark,
    onSurface = OnSurfaceDark, onSurfaceVariant = OnSurfaceVariantDark,
    outline = OutlineDark, outlineVariant = OutlineVariantDark,
    inverseSurface = InverseSurfaceDark, inverseOnSurface = InverseOnSurfaceDark,
    inversePrimary = InversePrimaryDark,
    error = ErrorDark, onError = OnErrorDark,
    errorContainer = ErrorContainerDark, onErrorContainer = OnErrorContainerDark,
)

// 字体样式(M3 Expressive 强调字重)
val AppTypography = Typography(
    displayLarge = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.Normal, fontSize = 57.sp, lineHeight = 64.sp),
    displayMedium = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.Normal, fontSize = 45.sp, lineHeight = 52.sp),
    displaySmall = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.Normal, fontSize = 36.sp, lineHeight = 44.sp),
    headlineLarge = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.SemiBold, fontSize = 32.sp, lineHeight = 40.sp),
    headlineMedium = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.SemiBold, fontSize = 28.sp, lineHeight = 36.sp),
    headlineSmall = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.SemiBold, fontSize = 24.sp, lineHeight = 32.sp),
    titleLarge = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.Medium, fontSize = 22.sp, lineHeight = 28.sp),
    titleMedium = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.Medium, fontSize = 16.sp, lineHeight = 24.sp),
    titleSmall = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.Medium, fontSize = 14.sp, lineHeight = 20.sp),
    bodyLarge = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.Normal, fontSize = 16.sp, lineHeight = 24.sp),
    bodyMedium = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.Normal, fontSize = 14.sp, lineHeight = 20.sp),
    bodySmall = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.Normal, fontSize = 12.sp, lineHeight = 16.sp),
    labelLarge = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.Medium, fontSize = 14.sp, lineHeight = 20.sp),
    labelMedium = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.Medium, fontSize = 12.sp, lineHeight = 16.sp),
    labelSmall = TextStyle(fontFamily = FontFamily.Default, fontWeight = FontWeight.Medium, fontSize = 11.sp, lineHeight = 16.sp),
)

// 字体缩放(老人用户可调)
val LocalFontScale = compositionLocalOf { 1f }

enum class ThemeMode { System, Light, Dark }

private val LightMotionScheme: MotionScheme
    @OptIn(ExperimentalMaterial3ExpressiveApi::class)
    get() = MotionScheme.standard()

@Composable
fun PauseLabTheme(
    themeMode: ThemeMode = ThemeMode.System,
    fontScale: Float = 1f,
    content: @Composable () -> Unit,
) {
    val sysDark = isSystemInDarkTheme()
    val useDark = when (themeMode) {
        ThemeMode.System -> sysDark
        ThemeMode.Light -> false
        ThemeMode.Dark -> true
    }
    CompositionLocalProvider(LocalFontScale provides fontScale) {
        MaterialTheme(
            colorScheme = if (useDark) DarkColors else LightColors,
            typography = AppTypography,
            content = content,
        )
    }
}

object AppColors {
    val ok: Color get() = Ok
    val okDark: Color get() = OkDark
    val okBg: Color get() = OkBg
}
