# Diccionario de datos

## `data/processed/series_semanales/Series209_{Solola,Zacapa}.csv.gz`
Una fila = un polígono (unidad de ladera) × una semana. 209 filas por polígono, ordenadas por `objeto_id` y `semana`.

| Columna | Tipo | Descripción |
|---|---|---|
| `departamento` | texto | `Solola` o `Zacapa` |
| `objeto_id` | texto | `<Depto>_<7 dígitos>` — identificador de la unidad de ladera (`unidades_fusion_01`) |
| `semana` | 1–209 | Intervalos de 7 días desde 2022-01-01. La 209 va del 27 al 31 dic 2025 (5 días) |
| `fecha_semanal` | fecha | Primer día del intervalo |
| `R, G, B, NIR` | reflectancia | Media zonal de la reflectancia de superficie (DN × 0.0000275 − 0.2) |
| `NDVI, BSI` | índice | Calculados por píxel y luego promediados en el polígono |
| `calidad` | categoría | `observada_semanal` · `interpolada_lineal` · `sin_dato` |
| `n_observaciones` | entero | Fechas aceptadas en la semana (0 si no es observada). Siempre 1 en los datos actuales |
| `cobertura_valida_pct` | % | Cobertura de píxeles válidos del polígono (≥ 80 para aceptar) |
| `fechas_fuente` | fecha | Fecha(s) de adquisición de las escenas. Series solo-L8: separadas por `;`. Series L8+L9: separadas por `\|` |
| `satelites_fuente` | texto | Solo series L8+L9: `LANDSAT_8`, `LANDSAT_9` o `LANDSAT_8\|LANDSAT_9` (vacío en semanas no observadas; en las solo-L8 no existe) |
| `separacion_extremos_dias` | días | Solo interpoladas: distancia entre las dos semanas observadas que flanquean (14–28) |
| `semana_anterior`, `semana_siguiente` | 1–209 | Solo interpoladas: semanas observadas usadas como extremos |

Tamaños: Sololá 7,431 polígonos · 1,553,079 filas · 77.5 % sin dato. Zacapa 19,084 polígonos · 3,988,556 filas · 81.0 % sin dato. Integridad: `CHECKSUMS.sha256` (del CSV sin comprimir).

## Capas SIG (no están aún en el repositorio — ver `data/README.md`)
Nombres según *Avance en GIS – fase 1*: `{Depto}_unidades_fusion_01` (unidades de ladera finales), `{Depto}_{normal|invertido}_{fill|acumulacion|direccion_D8|cuencas|cauces}`, `{Depto}_{pendiente_grados|aspecto_grados|rugosidad|TPI|TWI|SPI|sombreado|radiacion_global_d001}`, `{Depto}_aspecto_GRASS` (auxiliar para `r.sun`).
