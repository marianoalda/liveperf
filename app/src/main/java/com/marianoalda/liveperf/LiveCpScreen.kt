package com.marianoalda.liveperf

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.ceil
import kotlin.math.sqrt

private val CpGap = 8.dp

/**
 * Full-screen Program Change pad driven only by defined custom labels.
 * Grid side = ceil(√N); each cell keeps the same aspect ratio as the pad area.
 */
@Composable
fun LiveCpScreen(
    library: LiveperfLibrary,
    versionLabel: String,
    onBack: () -> Unit,
    onProgramChange: (Int) -> Unit,
) {
    val entries = remember(library.instrumentLabels, library) {
        library.labelEntries()
    }
    var activeProgram by remember {
        mutableIntStateOf(entries.firstOrNull()?.program ?: -1)
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Navy)
            .padding(12.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Row(
                    verticalAlignment = Alignment.Bottom,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    Text(
                        "Instrumentos",
                        color = Accent,
                        fontSize = 22.sp,
                        fontWeight = FontWeight.Bold,
                    )
                    Text(
                        versionLabel,
                        color = Soft.copy(alpha = 0.75f),
                        fontSize = 14.sp,
                        fontWeight = FontWeight.Medium,
                        modifier = Modifier.padding(bottom = 2.dp),
                    )
                }
            }
            OutlinedButton(onClick = onBack) {
                Text("Volver")
            }
        }

        Spacer(Modifier.height(10.dp))

        Box(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
        ) {
            if (entries.isEmpty()) {
                Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Text(
                        "No hay etiquetas definidas.\nCrea alguna en Configuración → Etiquetas.",
                        color = Soft,
                        textAlign = TextAlign.Center,
                        fontSize = 16.sp,
                    )
                }
            } else {
                // Filling the area with an S×S grid makes each cell share the area's aspect ratio.
                val side = ceil(sqrt(entries.size.toDouble())).toInt().coerceAtLeast(1)
                Box(modifier = Modifier.fillMaxSize()) {
                    Column(
                        modifier = Modifier.fillMaxSize(),
                        verticalArrangement = Arrangement.spacedBy(CpGap),
                    ) {
                        for (row in 0 until side) {
                            Row(
                                modifier = Modifier
                                    .weight(1f)
                                    .fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(CpGap),
                            ) {
                                for (col in 0 until side) {
                                    val index = row * side + col
                                    if (index < entries.size) {
                                        val entry = entries[index]
                                        val active = entry.program == activeProgram
                                        Box(
                                            modifier = Modifier
                                                .weight(1f)
                                                .fillMaxHeight()
                                                .background(
                                                    if (active) AccentHot else Panel,
                                                    RoundedCornerShape(12.dp),
                                                )
                                                .clickable {
                                                    activeProgram = entry.program
                                                    onProgramChange(entry.program)
                                                }
                                                .padding(10.dp),
                                            contentAlignment = Alignment.Center,
                                        ) {
                                            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                                Text(
                                                    entry.label,
                                                    color = if (active) Navy else Soft,
                                                    fontWeight = FontWeight.Bold,
                                                    fontSize = 18.sp,
                                                    textAlign = TextAlign.Center,
                                                    maxLines = 3,
                                                    overflow = TextOverflow.Ellipsis,
                                                )
                                                Text(
                                                    "CP ${entry.program}",
                                                    color = if (active) Navy.copy(alpha = 0.8f) else Accent,
                                                    fontSize = 20.sp,
                                                    fontWeight = FontWeight.SemiBold,
                                                    modifier = Modifier.padding(top = 6.dp),
                                                )
                                            }
                                        }
                                    } else {
                                        Spacer(
                                            modifier = Modifier
                                                .weight(1f)
                                                .fillMaxHeight(),
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
