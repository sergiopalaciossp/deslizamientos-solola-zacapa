# Guía: crear el repositorio en GitHub (desde cero)

## A. Crear cuenta y repositorio (5 min)
1. Entrar a <https://github.com> → **Sign up** (correo, contraseña, usuario). Verificar el correo.
2. *(Recomendado para un equipo de 10)* Crear una **organización**: botón **+** (arriba a la derecha) → **New organization** → plan **Free** → nombre p. ej. `geosense-gt`. El repositorio queda a nombre del equipo y no de una persona.
3. **+** → **New repository**:
   - *Owner*: la organización (o tu usuario).
   - *Repository name*: `landslide-fusion-guatemala` (minúsculas y guiones).
   - *Description*: "Réplica en Guatemala de Wen & Teo (2025): fusión espectral + elevación para mapear deslizamientos".
   - **Private** (hay un DEM de terceros y datos sin publicar; se puede pasar a público después).
   - **No** marcar "Add a README", ".gitignore" ni "license": el proyecto ya los trae y chocarían.
   - **Create repository**.
4. **Settings → Collaborators** (o *People* en la organización) → invitar a los compañeros con rol **Write**.

## B. Subir el proyecto (elige UNA ruta)

### Ruta 1 — GitHub Desktop (sin comandos; recomendada)
1. Instalar <https://desktop.github.com> e iniciar sesión.
2. Descomprimir `landslide-fusion-guatemala_v0.1.zip` en una carpeta fija (p. ej. `Documentos\GitHub\`).
3. *File → Add local repository…* → elegir la carpeta. Si dice que no es un repositorio, clic en **create a repository** (dejar todo igual; no agregar .gitignore ni licencia).
4. Abajo a la izquierda: *Summary* = "Estructura inicial" → **Commit to main**.
5. **Publish repository** → desmarcar "Keep this code private" **solo si** quieren que sea público; elegir la organización → **Publish**.

### Ruta 2 — Terminal (Git instalado: <https://git-scm.com>)
```bash
cd landslide-fusion-guatemala
git init -b main
git add .
git commit -m "Estructura inicial"
git remote add origin https://github.com/<organizacion-o-usuario>/landslide-fusion-guatemala.git
git push -u origin main        # abre el navegador para iniciar sesión la primera vez
```

### Ruta 3 — Que lo suba Claude (conserva el commit inicial ya hecho en esta sesión)
Crear el repositorio vacío (paso A), pasar `organizacion/nombre` y autorizar el acceso de escritura cuando se pida.

## C. Qué incluir y qué no

| Incluir ✅ | No incluir ❌ (o con cuidado) |
|---|---|
| Código (`src/`, `scripts/`, `gee/`), `tests/`, `configs/` | **DEM de 15 m** y cualquier ráster (`*.tif`): pesan GB y el DEM es de un tercero |
| Documentación (`docs/`, `README.md`) y el artículo (CC BY 4.0) | Escenas Landsat exportadas, mosaicos, modelos entrenados (`*.pt`) |
| Series semanales `.csv.gz` (18 + 42 MB; límite de GitHub: 100 MB por archivo) | Credenciales, tokens, claves de GEE, archivos `.env` — **nunca**, el historial no se limpia fácil |
| Capas vectoriales **finales y pequeñas** (`unidades_fusion_01.gpkg`, segmentos, límites) si pesan < 50 MB | Los CSV crudos de CONRED (19 MB): son del dueño de los datos; dejar solo el inventario procesado y citar la fuente |
| Inventario procesado de CONRED (sin texto libre ni nombres) | Datos personales: la columna `Fuente` de CONRED trae nombres de personas |
| `CHECKSUMS.sha256`, `reports/` | Archivos temporales de QGIS (`*.qgz~`, `.aux.xml`) |

**Datos pesados:** GitHub avisa desde 50 MB y rechaza > 100 MB. *Git LFS* gratis da solo 1 GB de almacenamiento y 1 GB/mes de descarga. Para ráster del DEM y derivados: subirlos a la **carpeta compartida del equipo** (el DEM y las unidades solo se comparten dentro del equipo: no usar Zenodo público para ellos) y escribir en `data/README.md` el enlace, el nombre exacto de cada archivo y su suma de verificación (`sha256sum`). Cada versión nueva de un `.csv.gz` engorda el historial: regenerarlo pocas veces, o publicar la versión final en Zenodo.

## D. Forma de trabajar entre varios
- `main` siempre debe funcionar (`make test` en verde). Settings → Branches → *Add rule* sobre `main` → exigir *pull request*.
- Cada tarea en una **rama**: `git checkout -b segmentacion-isegment` (en GitHub Desktop: *Current Branch → New Branch*). Al terminar, **Pull request** y que otra persona lo revise.
- Antes de empezar el día: **Pull / Fetch**. Commits pequeños con mensaje claro ("Agrega mosaico BSI top 30 %").
- No editar el mismo archivo grande entre dos personas a la vez (sobre todo `.gpkg`: no se pueden fusionar; coordinar quién lo toca).
- Decisiones de método → `docs/03_decisiones.md`; cualquier número que se cite (IoU, kappa…) debe poder regenerarse con un script del repo.
- Cuando algo esté listo para citar: *Releases → Draft a new release* (`v0.2.0`) y, si se publica, conectar con Zenodo para obtener un DOI.

## E. Licencia
Pendiente de decidir (no ponerla aún si el DEM o los datos no son de ustedes). Opciones habituales: **MIT** para el código y **CC BY 4.0** para documentación y series derivadas. El artículo de Wen & Teo ya es CC BY 4.0 (incluirlo con atribución está permitido).
