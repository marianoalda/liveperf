#!/usr/bin/env python3
"""
Prueba sin SysEx: CP piano en canal 1 → tú tocas → a los 5 s CP a órgano.

Objetivo: oír si las notas ya pulsadas cambian de timbre, se cortan, o siguen
como piano hasta el Note Off.

  PC 0  — Grand Piano BÖS 270 Classic
  PC 78 — Organ 776555678 slow

Cableado: PC → USB-MIDI → DIN IN del V3; Keystation → USB Host.

  ./scripts/midi_pc_hold_switch_organ.py
  ./scripts/midi_pc_hold_switch_organ.py --delay 5
  ./scripts/midi_pc_hold_switch_organ.py --port hw:1,0,0
  ./scripts/midi_pc_hold_switch_organ.py --dry-run
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from typing import List, Optional, Sequence, Tuple

PIANO_PC = 0
PIANO_NAME = "Grand Piano BÖS 270 Classic"
ORGAN_PC = 78
ORGAN_NAME = "Organ 776555678 slow"
BANK_MSB = 0
GAP = 0.05
PC_SETTLE = 0.2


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
    # Solo bank + PC. Sin All Notes Off / All Sound Off / SysEx.
    midi.send(ch_status(0xB, channel), 0x00, BANK_MSB)
    midi.pause(GAP)
    midi.send(ch_status(0xB, channel), 0x20, 0x00)
    midi.pause(GAP)
    midi.send(ch_status(0xC, channel), program & 0x7F)
    midi.pause(PC_SETTLE)


def volume(midi: MidiOut, channel: int, value: int = 110) -> None:
    midi.send(ch_status(0xB, channel), 0x07, value & 0x7F)
    midi.pause(GAP)


def main() -> int:
    ap = argparse.ArgumentParser(
        description="CP piano → espera → CP órgano (canal 1, sin SysEx ni panic)"
    )
    ap.add_argument("--port")
    ap.add_argument("--delay", type=float, default=5.0, help="Segundos antes del CP a órgano (default 5)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    if args.list:
        ports = list_amidi_ports()
        for hw, name in ports:
            print(f"{hw}\t{name}")
        return 0 if ports else 1

    port = pick_port(args.port, allow_missing=args.dry_run)
    midi = MidiOut(port, dry_run=args.dry_run)

    print(
        f"Destino: {port}\n"
        "Sin SysEx, sin All Notes/Sound Off.\n"
    )

    volume(midi, 1, 110)
    program_change(midi, 1, PIANO_PC)
    print(f"Canal 1 ← PC {PIANO_PC} «{PIANO_NAME}»")
    print()
    print(
        f">>> TOCA y MANTÉN las teclas ahora.\n"
        f"    En {args.delay:g} s se enviará CP {ORGAN_PC} «{ORGAN_NAME}»…"
    )
    print()

    if args.dry_run:
        midi.pause(args.delay)
    else:
        # Cuenta atrás visible
        end = time.monotonic() + args.delay
        while True:
            left = end - time.monotonic()
            if left <= 0:
                break
            print(f"\r    … {left:4.1f} s  ", end="", flush=True)
            time.sleep(min(0.1, left))
        print("\r    … ahora.     ")

    print(f"Enviando PC {ORGAN_PC} «{ORGAN_NAME}» (solo Program Change)…")
    program_change(midi, 1, ORGAN_PC)
    print(
        "\n¿Qué oíste en las notas que ya estaban pulsadas?\n"
        "  A) Siguen como piano hasta soltar\n"
        "  B) Pasan a órgano sin cortarse\n"
        "  C) Se cortan / silencio\n"
        "  D) Otro\n"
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
