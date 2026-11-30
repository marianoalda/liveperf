#!/usr/bin/env python3
"""
Prueba de oído: layering MIDI hacia V3Sound Grand Piano Pro (vía USB-MIDI / ALSA).

Objetivo
--------
Dejar preparados dos timbres muy distintos y comprobar qué se oye al tocar el
Keystation (USB Host del V3) y qué se oye cuando este PC envía notas.

Importante sobre «dos instrumentos en el canal 1»
-------------------------------------------------
- Un segundo Program Change en el **mismo** canal **sustituye** el sonido; no
  apila capas. La prueba incluye un paso que lo demuestra al oído.
- El layering real «varios sonidos en un mismo canal» del V3 se configura con
  **registros** (app V3 SOUND CONTROL + receptor BT, o MidiToolEx). No hay
  documentación pública usable aquí de SysEx para cargar esas capas.
- Con MIDI estándar multi-tímbral: un programa por canal. Piano en ch.1 y
  metales en ch.2; el script puede hacer sonar **ambos a la vez** enviando
  Note On en los dos canales. El teclado en USB Host suele emitir en un solo
  canal: oirás solo ese canal salvo que el V3 tenga un registro con capas.

Catálogo (v3sound-grandpianopro.json, bank MSB 0)
-------------------------------------------------
- Piano:  PC 0  — Grand Piano BÖS 270 Classic
- «Trompeta» (no hay Trumpet en el catálogo): PC 104 — Brass Section
  (alternativa: PC 77 Synth Brass MKS70)

Cableado de esta prueba
-----------------------
  PC ──USB──► interfaz USB-MIDI (p. ej. M-Audio Uno) ──DIN Out──► V3 MIDI IN
  Keystation ──USB──► V3 USB Host   (tú tocas aquí)

Uso
---
  ./scripts/midi_layer_ear_test.py              # auto-detecta el puerto
  ./scripts/midi_layer_ear_test.py --list
  ./scripts/midi_layer_ear_test.py --port hw:1,0,0
  ./scripts/midi_layer_ear_test.py --dry-run    # solo imprime, no envía
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from typing import Iterable, List, Optional, Sequence, Tuple

# bank MSB 0 (catálogo liveperf)
PIANO_PC = 0
PIANO_NAME = "Grand Piano BÖS 270 Classic"
BRASS_PC = 104
BRASS_NAME = "Brass Section"  # stand-in de trompeta (timbre metálico claro)

BANK_MSB = 0
NOTE = 60  # C4 — fácil de oír
VELOCITY = 100
GAP = 0.08  # s entre mensajes cortos
PC_SETTLE = 0.25  # s tras Program Change


def run(cmd: Sequence[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=check, capture_output=True, text=True)


def list_amidi_ports() -> List[Tuple[str, str]]:
    """Return [(hw_port, name), ...] from `amidi -l`."""
    try:
        out = run(["amidi", "-l"]).stdout
    except FileNotFoundError:
        print("ERROR: no está instalado `amidi` (paquete alsa-utils).", file=sys.stderr)
        sys.exit(1)
    ports: List[Tuple[str, str]] = []
    for line in out.splitlines():
        # IO  hw:1,0,0  USB Uno MIDI Interface MIDI 1
        m = re.match(r"^\s*\S+\s+(hw:\S+)\s+(.*)$", line)
        if m:
            ports.append((m.group(1), m.group(2).strip()))
    return ports


def pick_port(explicit: Optional[str], allow_missing: bool = False) -> str:
    if explicit:
        return explicit
    ports = list_amidi_ports()
    if not ports:
        if allow_missing:
            print("Aviso: sin puertos MIDI; dry-run con puerto ficticio hw:0,0,0")
            return "hw:0,0,0"
        print(
            "ERROR: no hay puertos MIDI ALSA. Conecta el adaptador USB-MIDI y reintenta.\n"
            "  amidi -l",
            file=sys.stderr,
        )
        sys.exit(1)
    preferred = [
        p
        for p in ports
        if re.search(r"uno|m-audio|usb.?midi|midi.?interface", p[1], re.I)
    ]
    chosen = (preferred or ports)[0]
    print(f"Puerto: {chosen[0]}  ({chosen[1]})")
    return chosen[0]


def hx(*bytes_: int) -> str:
    return " ".join(f"{b:02X}" for b in bytes_)


class MidiOut:
    def __init__(self, port: str, dry_run: bool = False) -> None:
        self.port = port
        self.dry_run = dry_run

    def send(self, *bytes_: int) -> None:
        payload = hx(*bytes_)
        if self.dry_run:
            print(f"  [dry-run] {payload}")
            return
        run(["amidi", "-p", self.port, "-S", payload])

    def pause(self, seconds: float) -> None:
        if self.dry_run:
            print(f"  [dry-run] sleep {seconds:.2f}s")
            return
        time.sleep(seconds)


def ch_status(status_nibble: int, channel_1based: int) -> int:
    """status_nibble 0xC / 0x9 / 0x8 / 0xB ; channel 1..16 → status byte."""
    return (status_nibble << 4) | (channel_1based - 1)


def program_change(midi: MidiOut, channel: int, program: int) -> None:
    # Bank select MSB/LSB then PC (catálogo V3: bank MSB 0)
    midi.send(ch_status(0xB, channel), 0x00, BANK_MSB)
    midi.pause(GAP)
    midi.send(ch_status(0xB, channel), 0x20, 0x00)
    midi.pause(GAP)
    midi.send(ch_status(0xC, channel), program & 0x7F)
    midi.pause(PC_SETTLE)


def volume(midi: MidiOut, channel: int, value: int = 110) -> None:
    midi.send(ch_status(0xB, channel), 0x07, value & 0x7F)
    midi.pause(GAP)


def note_on(midi: MidiOut, channel: int, note: int = NOTE, vel: int = VELOCITY) -> None:
    midi.send(ch_status(0x9, channel), note, vel)


def note_off(midi: MidiOut, channel: int, note: int = NOTE) -> None:
    midi.send(ch_status(0x8, channel), note, 0x00)


def panic(midi: MidiOut) -> None:
    for ch in range(1, 17):
        midi.send(ch_status(0xB, ch), 120, 0)  # All Sound Off
        midi.send(ch_status(0xB, ch), 123, 0)  # All Notes Off
    midi.pause(0.15)


def hold_note(midi: MidiOut, channels: Iterable[int], seconds: float, note: int = NOTE) -> None:
    chs = list(channels)
    for ch in chs:
        note_on(midi, ch, note)
    midi.pause(seconds)
    for ch in chs:
        note_off(midi, ch, note)
    midi.pause(0.15)


def banner(title: str) -> None:
    print()
    print("=" * 60)
    print(title)
    print("=" * 60)


def step_same_channel_pc_replaces(midi: MidiOut) -> None:
    banner(
        "PASO A — Dos Program Change en canal 1 (NO apila; el último gana)"
    )
    print(
        f"1) PC {PIANO_PC} «{PIANO_NAME}» en ch.1 → nota grave/media.\n"
        f"2) PC {BRASS_PC} «{BRASS_NAME}» en ch.1 → misma nota.\n"
        "Si solo oyes el segundo timbre, el PC no hace layering."
    )
    panic(midi)
    volume(midi, 1, 110)
    program_change(midi, 1, PIANO_PC)
    print(f"  → Solo piano ({PIANO_NAME})…")
    hold_note(midi, [1], 1.4)
    program_change(midi, 1, BRASS_PC)
    print(f"  → Solo metales ({BRASS_NAME}); el piano debería haber desaparecido…")
    hold_note(midi, [1], 1.4)
    panic(midi)


def step_multichannel_setup(midi: MidiOut) -> None:
    banner(
        "PASO B — Asignación multi-tímbral: piano ch.1 + metales ch.2"
    )
    print(
        f"Canal 1 ← PC {PIANO_PC}  {PIANO_NAME}\n"
        f"Canal 2 ← PC {BRASS_PC}  {BRASS_NAME}\n"
        "(Esto es lo que MIDI estándar permite sin registros V3.)"
    )
    panic(midi)
    volume(midi, 1, 110)
    volume(midi, 2, 110)
    program_change(midi, 1, PIANO_PC)
    program_change(midi, 2, BRASS_PC)


def step_ear_demo_from_pc(midi: MidiOut) -> None:
    banner("PASO C — Demostración desde el PC (fácil de identificar al oído)")
    print("1) Solo piano (ch.1)")
    hold_note(midi, [1], 1.2)
    print("2) Solo Brass Section (ch.2) — timbre metálico / «trompeta de sección»")
    hold_note(midi, [2], 1.2)
    print("3) AMBOS a la vez (ch.1 + ch.2) — layering multi-canal audible")
    hold_note(midi, [1, 2], 2.0)
    # Motivo corto: C–E–G en ambos canales
    print("4) Acorde arpegiado en ambos canales (C–E–G)")
    for n in (60, 64, 67):
        for ch in (1, 2):
            note_on(midi, ch, n)
        midi.pause(0.35)
        for ch in (1, 2):
            note_off(midi, ch, n)
        midi.pause(0.08)
    midi.pause(0.2)
    for n in (60, 64, 67):
        for ch in (1, 2):
            note_on(midi, ch, n)
    midi.pause(1.5)
    for n in (60, 64, 67):
        for ch in (1, 2):
            note_off(midi, ch, n)
    panic(midi)


def step_wait_for_keyboard() -> None:
    banner("PASO D — Toca tú el Keystation (USB Host del V3)")
    print(
        """Con la asignación del PASO B aún activa en el V3:

  • Keystation → USB Host suele enviar en **canal 1** → oirás sobre todo el **piano**.
  • Si en el Keystation cambias el canal de transmisión a **2**, oirás el **Brass**.
  • Para oír **piano + Brass a la vez con una sola tecla** en este cableado hace
    falta un **registro con capas en el mismo canal** dentro del V3 (app V3 SOUND
    CONTROL / MidiToolEx). Un segundo Program Change en ch.1 no basta (paso A).

Cuando termines de probar, pulsa Enter aquí (o Ctrl+C)."""
    )
    try:
        input()
    except EOFError:
        pass


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Prueba de oído MIDI layer / multi-tímbral → V3Sound Grand Piano Pro"
    )
    ap.add_argument("--list", action="store_true", help="Lista puertos amidi y sale")
    ap.add_argument("--port", help="Puerto ALSA, p. ej. hw:1,0,0")
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="No envía MIDI; imprime los bytes",
    )
    ap.add_argument(
        "--skip-keyboard-wait",
        action="store_true",
        help="No espera al final (útil en automatización)",
    )
    ap.add_argument(
        "--only-setup",
        action="store_true",
        help="Solo asigna piano ch.1 + Brass ch.2 y espera (sin demos A/C)",
    )
    args = ap.parse_args()

    if args.list:
        ports = list_amidi_ports()
        if not ports:
            print("(ningún puerto)")
            return 1
        for hw, name in ports:
            print(f"{hw}\t{name}")
        return 0

    port = pick_port(args.port, allow_missing=args.dry_run)
    midi = MidiOut(port, dry_run=args.dry_run)

    print(
        f"Destino: {port}\n"
        f"Piano  ch.1 PC {PIANO_PC} — {PIANO_NAME}\n"
        f"Brass  ch.2 PC {BRASS_PC} — {BRASS_NAME} (sustituto de trompeta)"
    )

    if args.only_setup:
        step_multichannel_setup(midi)
        if not args.skip_keyboard_wait:
            step_wait_for_keyboard()
        return 0

    step_same_channel_pc_replaces(midi)
    step_multichannel_setup(midi)
    step_ear_demo_from_pc(midi)
    # Deja de nuevo la asignación lista para tocar
    step_multichannel_setup(midi)
    if not args.skip_keyboard_wait:
        step_wait_for_keyboard()
    else:
        print("Asignación lista (piano ch.1 + Brass ch.2).")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelado.")
        raise SystemExit(130)
    except subprocess.CalledProcessError as e:
        print(f"ERROR al ejecutar: {e.cmd}\n{e.stderr}", file=sys.stderr)
        raise SystemExit(1)
