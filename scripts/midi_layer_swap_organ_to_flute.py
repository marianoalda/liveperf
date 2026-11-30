#!/usr/bin/env python3
"""
Layer canal 1: piano + órgano → (tecla en el PC) → piano + flauta.

Sin Note Off, sin All Notes/Sound Off, sin MIDI reset.

Cómo cambia solo el timbre de la part del órgano:
  SysEx GS por part: 40 1p 01 = número de programa de esa part
  (bank MSB en 40 1p 00). No envía CP al canal 1 compartido.

Si el V3 ignorara ese SysEx: --via-temp-pc (part 2 a canal temporal → CP → vuelve a ch.1).

Importante: el Keystation va al USB Host del V3; este PC no ve esas notas.
La «tecla» que dispara el cambio es una tecla en **este terminal** (Enter o cualquier carácter).

  ./scripts/midi_layer_swap_organ_to_flute.py
  ./scripts/midi_layer_swap_organ_to_flute.py --via-temp-pc
  ./scripts/midi_layer_swap_organ_to_flute.py --dry-run
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from typing import List, Optional, Sequence, Tuple

PIANO = (0, "Grand Piano BÖS 270 Classic")
ORGAN = (78, "Organ 776555678 slow")
FLUTE = (102, "Flute")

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
        print("ERROR: conecta el USB-MIDI (`amidi -l`).", file=sys.stderr)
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


def sysex_dt1(midi: MidiOut, addr: Sequence[int], data: Sequence[int]) -> None:
    chk = gs_checksum(list(addr) + list(data))
    midi.send(0xF0, 0x41, 0x00, 0x42, 0x12, *addr, *data, chk, 0xF7)
    midi.pause(SYSEX_SETTLE)


def assign_part_channel(midi: MidiOut, part: int, midi_ch_0based_or_off: int) -> None:
    """nn: 0..15 = canal, 16 = OFF."""
    sysex_dt1(midi, [0x40, 0x10 | part, 0x02], [midi_ch_0based_or_off])


def set_part_program_sysex(midi: MidiOut, part: int, program: int, bank_msb: int = BANK_MSB) -> None:
    """
    GS: 40 1p 00 = tone/bank (CC0), 40 1p 01 = program number.
    Cambia solo esa part; no envía CP al canal MIDI compartido.
    """
    sysex_dt1(midi, [0x40, 0x10 | part, 0x00], [bank_msb & 0x7F])
    sysex_dt1(midi, [0x40, 0x10 | part, 0x01], [program & 0x7F])


def set_part_program_via_temp_pc(midi: MidiOut, part: int, program: int, temp_ch_1based: int = 2) -> None:
    """Aísla la part en un canal, CP, vuelve a ch.1. Sin panic."""
    temp0 = temp_ch_1based - 1
    assign_part_channel(midi, part, temp0)
    program_change(midi, temp_ch_1based, program)
    assign_part_channel(midi, part, 0)  # de nuevo canal MIDI 1


def build_two_layer(midi: MidiOut, a: Tuple[int, str], b: Tuple[int, str]) -> None:
    """Parts 1 y 2 → canal 1, con programas a y b. Resto melódico OFF."""
    print(f"Layer ch.1: «{a[1]}» + «{b[1]}»")
    # Part 1 en ch.1 temporalmente sola
    assign_part_channel(midi, 1, 0)
    volume(midi, 1, 110)
    program_change(midi, 1, a[0])
    # Part 2 en ch.2 para poder CP distinto
    assign_part_channel(midi, 2, 1)
    volume(midi, 2, 110)
    program_change(midi, 2, b[0])
    # Ambas escuchan canal 1
    assign_part_channel(midi, 1, 0)
    assign_part_channel(midi, 2, 0)
    for part in range(3, 16):
        assign_part_channel(midi, part, 16)
    print(f"  part 1: PC {a[0]} — {a[1]}")
    print(f"  part 2: PC {b[0]} — {b[1]}")


def wait_key(prompt: str) -> None:
    print()
    print(prompt)
    try:
        input()
    except EOFError:
        print("(EOF)")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="piano+órgano → tecla → piano+flauta (cambio solo part 2)"
    )
    ap.add_argument("--port")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument(
        "--via-temp-pc",
        action="store_true",
        help="Cambiar part 2 con canal temporal+CP en lugar de SysEx 40 1p 01",
    )
    args = ap.parse_args()

    if args.list:
        ports = list_amidi_ports()
        for hw, name in ports:
            print(f"{hw}\t{name}")
        return 0 if ports else 1

    port = pick_port(args.port, allow_missing=args.dry_run)
    midi = MidiOut(port, dry_run=args.dry_run)
    method = "temp-PC" if args.via_temp_pc else "SysEx part program"

    print(f"Destino: {port}\nMétodo de cambio part 2: {method}\n")

    build_two_layer(midi, PIANO, ORGAN)

    wait_key(
        ">>> TOCA y MANTÉN (deberías oír piano + órgano).\n"
        "    Cuando quieras el cambio a piano + flauta, pulsa ENTER en este terminal\n"
        "    (el PC no ve las teclas del Keystation en el USB Host).\n"
        "    No se enviará Note Off ni MIDI reset."
    )

    print(f"\nCambiando solo part 2: órgano → flauta ({method})…")
    if args.via_temp_pc:
        set_part_program_via_temp_pc(midi, part=2, program=FLUTE[0])
    else:
        set_part_program_sysex(midi, part=2, program=FLUTE[0])

    print(
        f"Layer ch.1: part 1 piano + part 2 PC {FLUTE[0]} «{FLUTE[1]}»\n"
        "\nObserva:\n"
        "  · Notas ya pulsadas: ¿siguen con órgano, pasan a flauta, o se cortan?\n"
        "  · Notas nuevas: ¿piano + flauta?\n"
    )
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
