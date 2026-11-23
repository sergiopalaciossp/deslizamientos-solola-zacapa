# Digitalización de polígonos de eventos (guía breve)

**Objetivo:** pasar de *puntos* CONRED a *polígonos* de cicatriz de deslizamiento para (1) etiquetar mejor los objetos, (2) validar el mapa (IoU), (3) estimar cuántos eventos son visibles a 30 m. **Meta: 50 eventos por departamento** (100 en total; con 25 + 25 ya se puede empezar). Lista priorizada: `data/processed/inventario/eventos_a_digitalizar.csv` (Sololá: 26 deslizamientos, 6 flujos, 3 caídas, 15 derrumbes; Zacapa: 45 deslizamientos, 4 flujos, 1 caída). **Versión 2 (2026-11-07):** se sustituyeron 8 eventos cuyas coordenadas quedaban fuera del departamento (SOL_009, 013, 014, 017, 020, 023; ZAC_018, 026); las columnas `reemplaza_idinc` y `motivo_reemplazo` indican el evento anterior. Cuatro eventos de Sololá compartían la coordenada de relleno (-91.093992, 14.830064). Se regenera con `scripts/13_sample_events_to_digitize.py` (elegibilidad: dentro de una unidad con margen de 45 m al borde, sin coordenadas de relleno).

## Preparación (una vez)
1. Proyecto QGIS nuevo, CRS del proyecto = GTM (el de `Fase_1_GIS.qgz`).
2. *Capa → Añadir capa de texto delimitado* → `eventos_a_digitalizar.csv`, X = `lon`, Y = `lat`, CRS EPSG:4326. Cargar también `Solola/Zacapa_unidades_fusion_01` (contorno, sin relleno) para ver contra qué objetos cae cada evento.
3. Crear el GeoPackage `data/raw/eventos/eventos_poligonos.gpkg`, capa `deslizamientos`, **tipo Polígono**, CRS GTM, con los campos:

| Campo | Tipo | Contenido |
|---|---|---|
| `evento_id` | texto | el de la lista (`SOL_001`, `ZAC_014`…) |
| `idinc` | texto | código CONRED |
| `fecha_evento` | fecha | de la lista |
| `fecha_img_pre` / `fecha_img_post` | fecha | imágenes usadas (antes / después) |
| `fuente_img` | texto | p. ej. `Sentinel-2`, `Planet`, `Esri` |
| `tipo` | texto | `deslizamiento`, `flujo`, `caida`, `derrumbe` |
| `confianza` | texto | `alta` (cicatriz clara antes/después) · `media` · `baja` |
| `digitalizador` | texto | iniciales |
| `notas` | texto | libre |

El área se calcula después (`$area`), no a mano.

## Por evento (≈ 5–10 min)
1. Ir al punto. **El punto de CONRED puede estar a decenas–cientos de metros**: buscar la cicatriz en un radio de ~500 m.
2. Ver una imagen **anterior** y una **posterior** a `fecha_evento` (idealmente ≤ 2 semanas antes y ≤ 1–2 meses después, sin nubes). Fuentes: Sentinel-2 en color real (10 m; Copernicus Browser o GEE, gratuito) y la imagen de alta resolución que tengan licencia de usar. *Ojo:* los teselados de Google del proyecto sirven para **mirar**, pero sus términos suelen impedir derivar datos de ellos; confirmen la licencia o usen Sentinel-2/otra fuente.
3. La cicatriz = suelo desnudo nuevo (más claro / sin vegetación) que **no estaba antes**. Dibujar **un polígono por deslizamiento**: incluir la zona de arranque y el recorrido hasta el depósito (el artículo cuenta el cuerpo completo; si lo separan, anótenlo en `notas`).
4. Si no hay cambio visible → **no dibujar**; marcar el evento en `notas` de una tabla aparte como `no_visible`. Es información valiosa (dice qué eventos CONRED no detectaría ningún sensor de 30 m).
5. Llenar los campos y guardar.

## Reglas para que sea consistente
- Tamaño mínimo ≈ 0.1 ha (un píxel Landsat = 0.09 ha); lo menor se anota como `no_visible`.
- Evitar contar como deslizamiento: cauces, bancos de arena, cortes de carretera nuevos sin movimiento, cultivos cosechados.
- Una segunda persona re-digitaliza ~10 % al azar: si el IoU entre ambos < 0.5, afinar la guía antes de seguir.
- No editar la lista; si un evento se cambia o descarta, decirlo en `notas`.

## Qué hace Claude después
Con el `.gpkg` en el repo: etiquetar objetos por intersección (≥ x % del objeto), medir cuántos eventos coinciden con un solo objeto o cruzan varios, y construir la validación (IoU a nivel de objeto/píxel). Los polígonos van **fuera de git** hasta decidir si se publican.
