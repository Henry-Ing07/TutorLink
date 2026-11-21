package com.tutorlink.app.ui

import android.graphics.Color.TRANSPARENT
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import com.tutorlink.app.R

/** Ícono de luna que abre el menú Claro / Oscuro / Igual que el celular. */
@Composable
fun BotonTema(vm: AppViewModel, tinte: Color = LocalContentColor.current) {
    var abierto by remember { mutableStateOf(false) }
    Box {
        IconButton(onClick = { abierto = true }) {
            Icon(painterResource(R.drawable.ic_tema), "Tema de la app", tint = tinte)
        }
        DropdownMenu(abierto, onDismissRequest = { abierto = false }) {
            ModoTema.entries.forEach { modo ->
                DropdownMenuItem(
                    text = { Text(modo.etiqueta) },
                    leadingIcon = { RadioButton(selected = vm.modoTema == modo, onClick = null) },
                    onClick = {
                        vm.cambiarTema(modo)
                        abierto = false
                    },
                )
            }
        }
    }
}

/** Íconos de la barra de estado claros u oscuros según el tema elegido en la app. */
@Composable
fun BarrasDelSistema() {
    val oscuro = LocalModoOscuro.current
    val actividad = LocalContext.current.actividad()
    LaunchedEffect(oscuro) {
        val estilo = if (oscuro) {
            SystemBarStyle.dark(TRANSPARENT)
        } else {
            SystemBarStyle.light(TRANSPARENT, TRANSPARENT)
        }
        actividad.enableEdgeToEdge(statusBarStyle = estilo, navigationBarStyle = estilo)
    }
}
