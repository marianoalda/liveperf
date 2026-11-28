# Notas de versión — liveperf

Historial de cambios relevantes por versión. Las versiones publicadas corresponden a tags git (`0.9.0`, `0.9.1`, …).

---

## 0.9.3 (planificada)

**Estado:** en definición / milestone GitHub `0.9.3`.

### Previsto

- **Teclado dividido (2 zonas):** bajo (mano izquierda) e instrumento de la zona alta (mano derecha), con un único punto de ruptura.
  - El punto de ruptura pertenece a la **zona alta**. Ejemplo: si la ruptura es **C3**, la nota C3 suena con el instrumento de la parte superior del teclado.
  - Solo dos zonas (no más en esta versión).
  - Seguimiento: issue [#1](https://github.com/marianoalda/liveperf/issues/1) · milestone [0.9.3](https://github.com/marianoalda/liveperf/milestone/1).

---

## 0.9.1

**Tag:** `0.9.1` (commit de versión visible en pantalla).

### Cambios

- Versión mostrada junto al título **liveperf** en formato `vx.y.z`.
- Sufijo `-snapshot` cuando hay commits posteriores al último tag.
- Documentación de ejemplo de montaje MIDI y límite USB Host → Thru (`doc/ejemplo-configuracion.md`), enlazada desde el README y el manual.

---

## 0.9.0

**Tag:** `0.9.0`.

### Cambios

- MIDI RESET en directo (doble toque; CC 120/123).
- Edición de etiquetas (crear / renombrar / remapear / eliminar con confirmación 2×).
- Confirmación 2×: se cancela al pulsar fuera del botón.
- Paridad de etiquetas en el editor web (`webedit`).
- Manual de usuario en español (`doc/manual-usuario.md`) y README actualizado.

---

## Cómo se versiona

1. Tag anotado en git (`0.9.x`) sobre el commit de release.
2. La app obtiene la etiqueta en tiempo de compilación (`v0.9.x` o `v0.9.x-snapshot`).
3. Este fichero resume el «qué» de cada versión; el detalle de uso está en el [manual](manual-usuario.md).
