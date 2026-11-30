# Notas de versión — liveperf

Historial de cambios relevantes por versión. Las versiones publicadas corresponden a tags git (`0.9.0`, `0.9.1`, …).

---

## 0.9.2

**Tag:** `0.9.2`.

### Cambios

- Documentación de ejemplo de montaje MIDI y límite USB Host → Thru (`doc/ejemplo-configuracion.md`), enlazada desde el README y el manual.
- Notas de versión en el repositorio (`doc/release-notes.md`).
- Etiqueta `-snapshot` en builds entre tags apunta a la **próxima** versión (`liveperf.upcomingVersion`), no al último tag.
- Se cancela el intento de teclado dividido (sin incluir esa función en la app).

---

## 0.9.1

**Tag:** `0.9.1` (commit de versión visible en pantalla).

### Cambios

- Versión mostrada junto al título **liveperf** en formato `vx.y.z`.
- Sufijo `-snapshot` en builds entre tags (entonces apuntaba al **último** tag; desde 0.9.2 apunta a la **próxima** versión, ver «Cómo se versiona»).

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
2. En tiempo de compilación la app muestra:
   - `vX.Y.Z` si HEAD coincide exactamente con ese tag;
   - `vX.Y.Z-snapshot` si no: **X.Y.Z es la próxima versión aún no cerrada** (`liveperf.upcomingVersion` en `gradle.properties`), no el último tag. Ejemplo: tras `0.9.2`, con `upcomingVersion=0.9.3`, los builds intermedios son `v0.9.3-snapshot`.
3. El APK generado usa el mismo número **sin** la `v` inicial: `liveperf-X.Y.Z.apk` o `liveperf-X.Y.Z-snapshot.apk`.
4. Al etiquetar una release, subir `liveperf.upcomingVersion` a la siguiente (p. ej. tras el tag `0.9.3` → `0.9.4`).
5. Este fichero resume el «qué» de cada versión; el detalle de uso está en el [manual](manual-usuario.md).
