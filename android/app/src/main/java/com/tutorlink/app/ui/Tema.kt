package com.tutorlink.app.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.tutorlink.app.R

/** Colores tomados del logo de TutorLink. */
object Marca {
    val azul = Color(0xFF2B6FD6)
    val azulOscuro = Color(0xFF1A3C7E)
    val azulClaro = Color(0xFF5B9BF0)
    val turquesa = Color(0xFF00A389)
    val fondo = Color(0xFFF4F7FC)

    val degradado = Brush.linearGradient(listOf(azulOscuro, azul, azulClaro))

    /** Fondo del modo oscuro, el mismo azul noche del logo oscuro. */
    val noche = Color(0xFF0B1122)

    /** Colores del fondo animado del acceso. */
    fun fondoAcceso(oscuro: Boolean) =
        if (oscuro) listOf(noche, Color(0xFF14254A), azulOscuro) else listOf(azulOscuro, azul, azulClaro)

    /** Color estable por materia, para reconocer cada clase de un vistazo. */
    private val paleta = listOf(
        Color(0xFF2B6FD6), Color(0xFF00A389), Color(0xFFE5793B), Color(0xFF8E5BD8),
        Color(0xFFD64B7A), Color(0xFF2A9BB8), Color(0xFFB8912A),
    )

    fun deTexto(texto: String) = paleta[Math.floorMod(texto.trim().lowercase().hashCode(), paleta.size)]
}

private val colores = lightColorScheme(
    primary = Marca.azul,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFDCE7FB),
    onPrimaryContainer = Marca.azulOscuro,
    secondary = Marca.azulOscuro,
    secondaryContainer = Color(0xFFE3E9F6),
    onSecondaryContainer = Marca.azulOscuro,
    tertiary = Marca.turquesa,
    background = Marca.fondo,
    surface = Color.White,
    surfaceVariant = Color(0xFFEEF2FA),
    surfaceContainer = Color(0xFFFFFFFF),
    onSurfaceVariant = Color(0xFF5A6478),
    outlineVariant = Color(0xFFDDE3EE),
)

private val coloresOscuros = darkColorScheme(
    primary = Color(0xFF6AA6F8),
    onPrimary = Color(0xFF0A1A3A),
    primaryContainer = Color(0xFF1B3566),
    onPrimaryContainer = Color(0xFFD6E4FF),
    secondary = Color(0xFFAFC8F5),
    onSecondary = Color(0xFF10223F),
    secondaryContainer = Color(0xFF22304D),
    onSecondaryContainer = Color(0xFFDDE6F8),
    tertiary = Color(0xFF3CD1B1),
    background = Marca.noche,
    onBackground = Color(0xFFE6EBF5),
    surface = Color(0xFF141C30),
    onSurface = Color(0xFFE6EBF5),
    surfaceVariant = Color(0xFF1E2840),
    surfaceContainer = Color(0xFF141C30),
    onSurfaceVariant = Color(0xFFA3AFC6),
    outlineVariant = Color(0xFF2C3753),
)

/** Preferencia de tema del usuario (se guarda en el celular, no se borra al cerrar sesión). */
enum class ModoTema(val etiqueta: String) { SISTEMA("Igual que el celular"), CLARO("Claro"), OSCURO("Oscuro") }

/** true si la app se está mostrando en modo oscuro. */
val LocalModoOscuro = staticCompositionLocalOf { false }

/** Logo que corresponde al tema: el oscuro tiene trazos más claros para el fondo azul noche. */
@Composable
@ReadOnlyComposable
fun logoMarca(): Int = if (LocalModoOscuro.current) R.drawable.logo_tutorlink_oscuro else R.drawable.logo_tutorlink

private val tipografia = Typography().let {
    it.copy(
        headlineMedium = it.headlineMedium.copy(fontWeight = FontWeight.Bold),
        headlineSmall = it.headlineSmall.copy(fontWeight = FontWeight.Bold),
        titleLarge = it.titleLarge.copy(fontWeight = FontWeight.SemiBold),
        titleMedium = it.titleMedium.copy(fontWeight = FontWeight.SemiBold),
        labelLarge = it.labelLarge.copy(fontWeight = FontWeight.SemiBold),
    )
}

private val formas = Shapes(
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(24.dp),
)

@Composable
fun TemaTutorLink(modo: ModoTema, contenido: @Composable () -> Unit) {
    val oscuro = when (modo) {
        ModoTema.SISTEMA -> isSystemInDarkTheme()
        ModoTema.CLARO -> false
        ModoTema.OSCURO -> true
    }
    CompositionLocalProvider(LocalModoOscuro provides oscuro) {
        MaterialTheme(
            colorScheme = if (oscuro) coloresOscuros else colores,
            typography = tipografia, shapes = formas, content = contenido,
        )
    }
}
