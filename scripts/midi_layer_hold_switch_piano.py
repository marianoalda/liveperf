#!/usr/bin/env python3
"""
Prueba interactiva: layer de 3 capas en canal 1 → mantener teclas →
cambiar a solo piano (sin Note Off / panic) → soltar y oír si Brass/Flauta callan.

Mecanismo (Dream SAM5716 / GS-compatible, como el motor del V3):
  SysEx «MIDI channel to part assign»
    F0 41 00 42 12 40 1p 02 nn xx F7
  p = part 0..15, nn = canal MIDI 0..15 (16 = OFF).
  Varias parts pueden escuchar el mismo canal; cada una conserva su Program Change
  si se asignó antes en un canal temporal distinto.

Flujo
-----
  1) Crea layer ch.1: Piano + Brass Section + Flute (parts 1,2,3).
  2) Te indica que toques y **mantengas** las teclas.
  3) Pulsas Enter aquí.
  4) El script deja solo Piano en ch.1 (parts 2 y 3 → OFF). Sin All Notes/Sound Off.
  5) Sueltas las teclas y compruebas si Brass y Flauta se apagan con el Note Off.

Cableado: PC → USB-MIDI → DIN IN del V3; Keystation → USB Host (canal 1).

  ./scripts/midi_layer_hold_switch_piano.py
  ./scripts/midi_layer_hold_switch_piano.py --port hw:1,0,0
  ./scripts/midi_layer_hold_switch_piano.py --dry-run
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from typing import List, Optional, Sequence, Tuple

# Catálogo v3sound-grandpianopro.json (bank MSB 0)
PIANO = (0, "Grand Piano BÖS 270 Classic")
BRASS = (104, "Brass Section")
FLUTE = (102, "Flute")

LAYER3 = [PIANO, BRASS, FLUTE]  # parts 1,2,3
BANK_MSB = 0
GAP = 0.05
PC_SETTLE = 0.2
SYSEX_SETTLE = 0.08


def run(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def list_amidi_ports() -> List[Tuple[str, str]]:
    try:
        out = run(["amidi", "-l"]).stdout
    except FileNotFoundError:
        print("ERROR: falta `amidi` (alsa-utils).", file=sys.stderr)
        sys.exit(1)
    ports: List[Tuple[str, str]] = []
    for line in out.splitlines():
        m = re.match(r"^\s*\S+\s+(hw:\S+)\s+(.*)$", line)
        if m:
            ports.append((m.group(1), m.group(2).strip()))
    return ports


def pick_port(explicit: Optional[str], allow_missing: bool) -> str:
    if explicit:
        return explicit
    ports = list_amidi_ports()
    if not ports:
        if allow_missing:
            print("Aviso: sin puertos; dry-run con hw:0,0,0")
            return "hw:0,0,0"
        print("ERROR: conecta el USB-MIDI y reintenta (`amidi -l`).", file=sys.stderr)
        sys.exit(1)
    preferred = [
        p for p in ports if re.search(r"uno|m-audio|usb.?midi|midi.?interface", p[1], re.I)
    ]
    chosen = (preferred or ports)[0]
    print(f"Puerto: {chosen[0]}  ({chosen[1]})")
    return chosen[0]


def hx(*bytes_: int) -> str:
    return " ".join(f"{b:02X}" for b in bytes_)


def gs_checksum(addr_and_data: Sequence[int]) -> int:
    """Roland GS: (128 - (sum & 0x7F)) & 0x7F. Dream marca xx como don't-care; igual lo calculamos."""
    return (0x80 - (sum(addr_and_data) & 0x7F)) & 0x7F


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


def ch_status(nibble: int, channel_1based: int) -> int:
    return (nibble << 4) | (channel_1based - 1)


def program_change(midi: MidiOut, channel: int, program: int) -> None:
    midi.send(ch_status(0xB, channel), 0x00, BANK_MSB)
    midi.pause(GAP)
    midi.send(ch_status(0xB, channel), 0x20, 0x00)
    midi.pause(GAP)
    midi.send(ch_status(0xC, channel), program & 0x7F)
    midi.pause(PC_SETTLE)


def volume(midi: MidiOut, channel: int, value: int = 110) -> None:
    midi.send(ch_status(0xB, channel), 0x07, value & 0x7F)
    midi.pause(GAP)


def assign_part_to_midi_channel(midi: MidiOut, part: int, midi_ch_0based_or_off: int) -> None:
    """
    part: 0..15
    midi_ch_0based_or_off: 0..15 = canal MIDI, 16 = OFF (mute part)
    """
    if not (0 <= part <= 15):
        raise ValueError(part)
    if not (0 <= midi_ch_0based_or_off <= 16):
        raise ValueError(midi_ch_0based_or_off)
    addr = [0x40, 0x10 | part, 0x02]
    data = [midi_ch_0based_or_off]
    chk = gs_checksum(addr + data)
    # F0 41 00 42 12 <addr> <data> <chk> F7
    midi.send(0xF0, 0x41, 0x00, 0x42, 0x12, *addr, *data, chk, 0xF7)
    midi.pause(SYSEX_SETTLE)


def set_channel1_layer(midi: MidiOut, programs: Sequence[Tuple[int, str]]) -> None:
    """
    programs[i] → part (i+1), all listening on MIDI channel 1 (nn=0).
    Part 0 (drums) se deja en canal 10 (nn=9) por defecto GS.
    """
    if not (1 <= len(programs) <= 15):
        raise ValueError("hace falta entre 1 y 15 sonidos")

    n = len(programs)
    print(f"Configurando layer de {n} capa(s) en canal MIDI 1…")

    # 1) Cada part a un canal temporal distinto; allí se fija el PC
    for i, (pc, name) in enumerate(programs):
        part = i + 1
        temp_ch_0 = i  # part1→ch1, part2→ch2, …
        temp_ch_1 = i + 1
        assign_part_to_midi_channel(midi, part, temp_ch_0)
        volume(midi, temp_ch_1, 110)
        program_change(midi, temp_ch_1, pc)
        print(f"  part {part}: PC {pc} «{name}» (vía canal temporal {temp_ch_1})")

    # 2) Todas las parts del layer escuchan canal MIDI 1
    for i in range(n):
        assign_part_to_midi_channel(midi, i + 1, 0)

    # 3) Resto de parts melódicas OFF (no tocamos part 0 = drums)
    for part in range(n + 1, 16):
        assign_part_to_midi_channel(midi, part, 16)

    print("Layer activo en canal 1:")
    for i, (pc, name) in enumerate(programs):
        print(f"  · part {i + 1}: PC {pc} — {name}")


def wait_enter(prompt: str) -> None:
    print()
    print(prompt)
    try:
        input()
    except EOFError:
        print("(EOF: continuo)")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Layer 3 (piano/brass/flute) → Enter → solo piano, sin panic"
    )
    ap.add_argument("--port", help="Puerto amidi, p. ej. hw:1,0,0")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    if args.list:
        for hw, name in list_amidi_ports() or []:
            print(f"{hw}\t{name}")
        return 0 if list_amidi_ports() else 1

    port = pick_port(args.port, allow_missing=args.dry_run)
    midi = MidiOut(port, dry_run=args.dry_run)

    print(
        "Prueba Note Off tras reducir layer (sin All Notes/Sound Off).\n"
        f"Destino: {port}"
    )

    # --- Paso 1: layer de 3 ---
    set_channel1_layer(midi, LAYER3)

    wait_enter(
        ">>> TOCA y MANTÉN pulsadas varias teclas (piano + brass + flauta).\n"
        "    Brass y flauta deberían seguir sonando al mantener.\n"
        "    Cuando las tengas aguantadas, pulsa ENTER aquí…"
    )

    # --- Paso 2: solo piano (parts 2 y 3 OFF; sin panic) ---
    print()
    print("Cambiando a layer de SOLO piano (parts 2 y 3 → OFF)…")
    assign_part_to_midi_channel(midi, 1, 0)
    program_change(midi, 1, PIANO[0])
    assign_part_to_midi_channel(midi, 2, 16)
    assign_part_to_midi_channel(midi, 3, 16)
    for part in range(4, 16):
        assign_part_to_midi_channel(midi, part, 16)
    print(f"Canal 1: solo part 1 — PC {PIANO[0]} «{PIANO[1]}»")
    print(
        "\n>>> Ahora SUELTA las teclas.\n"
        "    ¿Callan Brass y Flauta con el Note Off?\n"
        "    (Si siguen, el teardown de parts no libera esas voces.)"
    )
    wait_enter("Pulsa ENTER para terminar…")
    print("Fin.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelado.")
        raise SystemExit(130)
    except subprocess.CalledProcessError as e:
        print(f"ERROR: {e.cmd}\n{e.stderr}", file=sys.stderr)
        raise SystemExit(1)
