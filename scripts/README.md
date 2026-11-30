# Scripts de prueba MIDI

## `midi_layer_swap_organ_to_flute.py`

Layer **piano + órgano** en ch.1 → ENTER en el PC → cambia solo la part 2 a **flauta** (SysEx programa por part; sin Note Off ni reset). Opción `--via-temp-pc` si el SysEx no responde.

```bash
./scripts/midi_layer_swap_organ_to_flute.py
```

## `midi_pc_hold_switch_organ.py`

Sin SysEx: CP piano ch.1 → tocas y mantienes → a los 5 s CP a órgano. Para ver si el CP corta, cambia el timbre o deja el piano hasta el Note Off.

```bash
./scripts/midi_pc_hold_switch_organ.py
```

## `midi_layer_hold_switch_piano.py`

Prueba el caso: **layer 3 en canal 1** (piano + Brass + Flute) → mantienes teclas → **Enter** → queda solo piano (SysEx parts OFF, sin panic) → sueltas y compruebas si Brass/Flauta callan.

```bash
./scripts/midi_layer_hold_switch_piano.py
```

Usa SysEx Dream/GS `MIDI channel to part assign` para apilar varias parts en el canal 1.

## `midi_layer_ear_test.py`

Prueba de **conexión directa PC → adaptador USB-MIDI → V3Sound Grand Piano Pro** antes de implementar layering en liveperf.

### Cableado

```
PC ──USB──► Uno (u otra interfaz) ──DIN Out──► V3 MIDI IN
Keystation ──USB──► V3 USB Host
```

### Ejecutar (cuando tengas el adaptador y el V3)

```bash
# Ver puertos
./scripts/midi_layer_ear_test.py --list

# Prueba completa (demos al oído + espera para tocar el teclado)
./scripts/midi_layer_ear_test.py

# Solo asignar piano ch.1 + Brass ch.2 y esperar
./scripts/midi_layer_ear_test.py --only-setup

# Sin hardware (imprime bytes)
./scripts/midi_layer_ear_test.py --dry-run --skip-keyboard-wait
```

Requisito: `amidi` (`alsa-utils`).

### Qué demostrarás al oído

| Paso | Qué oyes |
|------|----------|
| A | Dos PC seguidos en **canal 1**: solo queda el último (no hay layer por PC). |
| B–C | Piano en ch.1 + Brass Section en ch.2; el PC hace sonar solo / solo / **ambos**. |
| D | Tú tocas el Keystation: en ch.1 de transmisión → piano; en ch.2 → Brass. |

Sonidos (bank MSB 0, catálogo del repo): **PC 0** piano BÖS 270 Classic; **PC 104** Brass Section (no hay «Trumpet» en el catálogo).

### Limitación relevante para liveperf

El layering «varios instrumentos en el **mismo** canal» del V3 se hace con **registros** (V3 SOUND CONTROL / MidiToolEx), no con dos Program Change. Este script valida el camino MIDI y el contraste piano/metales; la app tendrá que alinearse con lo que el módulo acepte de verdad.
