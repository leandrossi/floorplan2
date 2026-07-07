# Technical Analysis: Importar ResPlan al Catálogo de Templates

Date: 2026-06-29

Status: ready for implementation planning

Related documents:

- `docs/BA_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md` - contrato de búsqueda exacta y previews.
- `apps/api/app/catalog/floorplan_templates/` - catálogo actual de templates.
- `apps/api/app/services/floorplan_template_import_service.py` - import desde catálogo estático a DB.
- `apps/api/app/services/template_floorplan_service.py` - materialización template -> `review_bundle.json`.

## Decisiones Cerradas

| Tema | Decisión |
|------|----------|
| Fuente ResPlan | `ResPlan.zip` debe estar disponible localmente y el repo debe quedar operativo con un subset/versionado curado. |
| Tamaño del catálogo | Generar 10 templates por variante/perfil soportado. |
| Tipos no nativos | Agregar etiqueta `otros`. |
| Preview | Usar el PNG disponible del dataset como fuente primaria. |
| Raster `struct/rooms` | Mantener grilla `40x40`. |
| Utilidades ResPlan | Adaptar utilidades mínimas al repo con atribución/licencia MIT. |

## Estado Actual

El catálogo actual vive en `apps/api/app/catalog/floorplan_templates/` y ya está integrado al flujo de selección:

- `catalog.json` lista los templates disponibles.
- `templates/*.json` guarda el contrato completo de cada template.
- `previews/*.png` contiene el preview servido por `GET /api/catalog/floorplan-templates/{id}/preview`.
- `build_seed_templates.py` genera templates sintéticos con cajas hardcodeadas sobre grilla `40x40`.
- `FloorplanTemplateImportService.import_from_catalog_dir()` importa los JSON estáticos a la tabla `floorplan_templates`.
- `filter_exact_templates()` filtra coincidencias exactas por `environment_counts`.
- `TemplateFloorplanService.materialize_for_floor()` copia `struct`, `rooms`, `rooms_inferred` a `review_bundle.json` y copia el PNG a `floor_like_preview.png`.

El problema técnico es que la metadata actual declara `source_name: ResPlan`, pero los layouts no salen de ResPlan. Son matrices procedurales simples, no planos residenciales reales.

Contrato actual de template:

```json
{
  "template_id": "res-2bed-1bath-001",
  "version": 1,
  "label": "2 dormitorios, 1 bano, living comedor",
  "environment_counts": {
    "dormitorios": 2,
    "banos": 1,
    "cocina": 1,
    "living_comedor": 1,
    "lavadero": 0,
    "cochera": 0,
    "oficina_escritorio": 0
  },
  "cell_size_m": 0.05,
  "grid_shape": [40, 40],
  "struct": [[0, 1, 4]],
  "rooms": [[0, 1, 1]],
  "rooms_inferred": [[0, 0, 0]],
  "preview_image": "res-2bed-1bath-001.png",
  "source_name": "ResPlan"
}
```

## Objetivo

Reemplazar el catálogo sintético por templates reales derivados de ResPlan sin romper:

- búsqueda exacta;
- endpoint de preview;
- selección de template por piso;
- pipeline template -> `review_bundle.json`;
- contrato de `struct`, `rooms`, `rooms_inferred`, `grid_shape`, `cell_size_m`;
- operación offline sin fetch runtime.

El resultado esperado es un catálogo estático versionado que se pueda importar a DB con el servicio actual, con previews residenciales reales y matrices compatibles con revisión.

## Formato ResPlan y Herramientas

Según el README de ResPlan, el dataset contiene 17.000 planos residenciales con:

- geometría vectorial;
- elementos arquitectónicos: `wall`, `door`, `window`, `front_door`;
- espacios funcionales: `living`, `bedroom`, `bathroom`, `kitchen`;
- categorías adicionales: `storage`, `stair`, `balcony`;
- utilidades en `resplan_utils.py`;
- render con `plot_plan`;
- conversión a máscaras con `geometry_to_mask`;
- `ResPlan.zip` con el PKL del dataset.

Herramientas relevantes:

- `normalize_keys(plan)` para corregir variantes como `balacony` -> `balcony`.
- `get_geometries(geom)` para expandir `Polygon`, `MultiPolygon`, `LineString` y colecciones.
- `geometry_to_mask(geom, shape=(H, W))` para rasterizar geometrías.
- `plot_plan(plan)` para render visual tipo `sample_plan.png`.
- `plan_to_graph(plan)` no es necesario para el catálogo MVP, salvo validación futura de conectividad.

Para este refactor, el importador debe usar solo lo mínimo:

- cargar PKL/JSON exportado;
- leer geometrías por categoría;
- rasterizar a `40x40`;
- copiar PNG disponible del dataset;
- escribir JSON de catálogo compatible.

No debe depender de red ni de Kaggle/GitHub en runtime.

## Contrato Propuesto

Se mantiene el contrato actual y se agrega `otros` a `environment_counts`.

Nuevo set de conteos:

- `dormitorios`
- `banos`
- `cocina`
- `living_comedor`
- `lavadero`
- `cochera`
- `oficina_escritorio`
- `otros`

Mapeo ResPlan -> catálogo:

| ResPlan | `environment_counts` | Notas |
|---------|-----------------------|-------|
| `bedroom` | `dormitorios` | Contar polígonos/partes habitables. |
| `bathroom` | `banos` | Contar baños detectados. |
| `kitchen` | `cocina` | Contar cocinas; normalmente 1. |
| `living` | `living_comedor` | ResPlan no separa comedor; living cubre el ambiente social. |
| `storage` | `otros` | No mapear a `lavadero` sin anotación específica. |
| `stair` | `otros` | Escaleras quedan fuera de los 7 ambientes originales. |
| `balcony` | `otros` | Balcón/terraza no tiene campo propio. |
| `wall` | `struct = 1` | Raster estructural. |
| `window` | `struct = 2` | Raster estructural. |
| `door` | `struct = 3` | Raster estructural. |
| `front_door` | `struct = 3` | Puerta principal también es puerta para revisión. |
| interior de rooms | `struct = 4` | Celdas de ambiente transitable. |
| fuera del plano | `struct = 0` | Exterior. |

`lavadero`, `cochera` y `oficina_escritorio` quedan en `0` en el import automático desde ResPlan porque no hay etiquetas nativas confiables. Si luego se quieren perfiles comerciales con esos ambientes, se deben agregar mediante manifest curado/manual, no por heurística silenciosa.

Implicación del nuevo `otros`:

- `ENVIRONMENT_COUNT_KEYS` debe pasar de 7 a 8 claves.
- El endpoint `GET /api/projects/{project_id}/template-floorplans` debe aceptar query param `otros: int = 0`.
- La UI debe permitir pedir `otros` o mantenerlo oculto con default `0`; si queda oculto, los templates con `otros > 0` no aparecerán en búsquedas actuales por exact match.
- Tests de exact match deben cubrir que `otros=0` excluye templates con `otros>0`.

## Pipeline Propuesto

### 1. Preparar Fuentes

Crear una zona de datos fuente y una zona curada:

```text
apps/api/app/catalog/floorplan_templates/
  sources/
    ResPlan_LICENSE.txt
    ResPlan_ATTRIBUTION.md
    resplan_subset_manifest.json
  templates/
  previews/
  catalog.json
  import_resplan_templates.py
  resplan_minimal_utils.py
```

Reglas:

- `ResPlan.zip` completo debe poder vivir localmente para regenerar, pero no debería ser necesario para runtime.
- El repo debe incluir el subset operativo ya generado: `catalog.json`, `templates/*.json`, `previews/*.png`.
- Si el PKL completo es demasiado grande, no commitearlo completo en `apps/api`; commitear solo el subset/export curado necesario para operar. Si se decide commitear el ZIP completo, aislarlo bajo una ruta explícita y revisar impacto de tamaño del repo antes de merge.
- Guardar atribución MIT en `sources/`.

### 2. Selección de Templates

Entrada:

- `ResPlan.zip` local;
- PKL extraído;
- PNGs disponibles del dataset;
- manifest de perfiles objetivo.

Manifest propuesto:

```json
{
  "version": 1,
  "profiles": [
    {
      "profile_id": "1bed-1bath",
      "environment_counts": {
        "dormitorios": 1,
        "banos": 1,
        "cocina": 1,
        "living_comedor": 1,
        "lavadero": 0,
        "cochera": 0,
        "oficina_escritorio": 0,
        "otros": 0
      },
      "target_count": 10
    }
  ],
  "selected_plan_ids": {
    "1bed-1bath": ["000123", "000456"]
  }
}
```

Selección automática:

1. Cargar planes.
2. Calcular conteos por mapeo.
3. Agrupar por `environment_counts`.
4. Para cada perfil, ordenar candidatos de forma determinística.
5. Tomar 10 por variante/perfil.
6. Escribir IDs elegidos al manifest para reproducibilidad.

Orden determinístico recomendado:

1. menor cantidad de geometrías vacías o inválidas;
2. mayor área útil;
3. existencia de PNG preview;
4. `plan_id` ascendente.

### 3. Normalización Geométrica

Cada plano seleccionado debe normalizarse antes de rasterizar:

1. `normalize_keys(plan)`.
2. Reparar geometrías inválidas con `buffer(0)` solo si Shapely marca `is_valid == False`.
3. Calcular bounds del conjunto habitable + muros + aberturas.
4. Escalar y trasladar a una grilla `40x40`.
5. Preservar aspect ratio.
6. Agregar padding mínimo de 1 celda para no cortar muros exteriores.

La grilla final siempre debe ser:

```json
"grid_shape": [40, 40],
"cell_size_m": 0.05
```

Riesgo conocido: `cell_size_m = 0.05` en `40x40` representa 2m x 2m nominales, que no coincide con una vivienda real completa. Hoy el pipeline ya usa ese contrato de forma simbólica para templates. En este refactor se mantiene por compatibilidad, pero el documento debe dejar claro que la escala métrica no queda físicamente fiel hasta que se permita grid variable o `cell_size_m` derivado.

### 4. Construcción de `struct`

Orden de escritura por prioridad:

1. exterior: inicializar todo en `0`;
2. interiores de ambientes: `4`;
3. ventanas: `2`;
4. puertas y `front_door`: `3`;
5. muros: `1`, con cuidado de no pisar puertas/ventanas.

Prioridad final recomendada:

```text
0 exterior
4 interior
1 wall
2 window
3 door
```

En la práctica:

- pintar rooms primero como interior;
- pintar muros encima;
- pintar ventanas y puertas al final para que queden visibles sobre el muro.

Validaciones mínimas:

- `struct.shape == (40, 40)`;
- valores permitidos `{0, 1, 2, 3, 4}`;
- al menos una celda `wall`;
- al menos una celda `interior`;
- puertas no vacías cuando ResPlan tenga `door` o `front_door`;
- ventanas no vacías si ResPlan tiene `window`.

### 5. Construcción de `rooms`

`rooms` debe identificar ambientes por ID entero.

Mapeo:

- cada geometría `living`, `bedroom`, `bathroom`, `kitchen`, `storage`, `stair`, `balcony` recibe un `room_id`;
- `rooms[r, c] = room_id` para celdas interiores del ambiente;
- muros/puertas/ventanas/exterior pueden quedar en `0`;
- `rooms_inferred` queda en matriz `0` por ahora porque el template ya viene anotado.

Orden estable de IDs:

1. `living`
2. `kitchen`
3. `bedroom`
4. `bathroom`
5. `storage`
6. `stair`
7. `balcony`

Dentro de cada categoría, ordenar geometrías por `(min_y, min_x, area desc)` después de normalizar.

### 6. Preview PNG

Fuente primaria: PNG disponible del dataset.

Reglas:

- copiar el PNG original seleccionado a `previews/{template_id}.png`;
- si el PNG no existe para un candidato, excluirlo de la selección automática salvo que falten candidatos para completar los 10;
- no usar preview generado desde matriz como fuente principal;
- permitir un comando `--render-fallback` que use `plot_plan` solo para desarrollo o regeneración excepcional.

El endpoint actual puede mantenerse porque ya sirve desde `preview_asset_path`.

### 7. Escritura de Catálogo

Por cada template:

```json
{
  "template_id": "resplan-1bed-1bath-001",
  "version": 1,
  "label": "1 dormitorio, 1 bano, living comedor",
  "environment_counts": {
    "dormitorios": 1,
    "banos": 1,
    "cocina": 1,
    "living_comedor": 1,
    "lavadero": 0,
    "cochera": 0,
    "oficina_escritorio": 0,
    "otros": 0
  },
  "cell_size_m": 0.05,
  "grid_shape": [40, 40],
  "struct": [],
  "rooms": [],
  "rooms_inferred": [],
  "preview_image": "resplan-1bed-1bath-001.png",
  "source_name": "ResPlan",
  "source_url": "https://github.com/m-agour/ResPlan",
  "source_plan_id": "000123",
  "license_notes": "MIT License. Derived from ResPlan dataset; subset normalized in-repo."
}
```

`catalog.json` debe contener el subset indexable:

```json
{
  "templates": [
    {
      "template_id": "resplan-1bed-1bath-001",
      "version": 1,
      "label": "1 dormitorio, 1 bano, living comedor",
      "environment_counts": {},
      "preview_image": "resplan-1bed-1bath-001.png"
    }
  ]
}
```

## Archivos a Crear

| Archivo | Propósito |
|---------|-----------|
| `apps/api/app/catalog/floorplan_templates/import_resplan_templates.py` | CLI offline para generar catálogo desde ResPlan local. |
| `apps/api/app/catalog/floorplan_templates/resplan_minimal_utils.py` | Utilidades mínimas adaptadas: carga, geometría, raster, copia preview. |
| `apps/api/app/catalog/floorplan_templates/sources/resplan_subset_manifest.json` | Perfiles objetivo, IDs seleccionados y reproducibilidad. |
| `apps/api/app/catalog/floorplan_templates/sources/ResPlan_ATTRIBUTION.md` | Atribución, fuente, commit/tag usado, notas MIT. |
| `apps/api/tests/test_resplan_template_import.py` | Tests del importador offline con fixture pequeño. |
| `apps/api/tests/fixtures/resplan_mini/` | Fixture mínimo con 1-2 planes sintéticos estilo ResPlan para tests, no el dataset completo. |

## Archivos a Modificar

| Archivo | Cambio |
|---------|--------|
| `apps/api/app/catalog/floorplan_templates/catalog.json` | Reemplazar entradas sintéticas por templates ResPlan. |
| `apps/api/app/catalog/floorplan_templates/templates/*.json` | Reemplazar matrices sintéticas por matrices rasterizadas desde ResPlan. |
| `apps/api/app/catalog/floorplan_templates/previews/*.png` | Reemplazar previews sintéticos por PNGs reales del dataset. |
| `apps/api/app/db/models/floorplan_template.py` | Agregar `otros` a `ENVIRONMENT_COUNT_KEYS`. |
| `apps/api/app/routers/template_floorplans.py` | Agregar query param `otros=0`. |
| `apps/api/app/services/floorplan_template_matcher.py` | Incluir `otros` en normalización/pesos. |
| `apps/api/app/services/floorplan_template_import_service.py` | Validar shape `40x40`, claves completas y metadata ResPlan. |
| `apps/api/app/catalog/floorplan_templates/build_seed_templates.py` | Dejar como herramienta legacy o reemplazar por importador ResPlan. |
| `apps/api/tests/test_floorplan_template_matcher.py` | Cubrir exact match con `otros`. |
| `apps/api/tests/test_template_floorplans.py` | Ajustar expectativas de cantidad: 10 por variante/perfil. |
| `apps/web/src/components/journey/FloorSetupComponents.tsx` | Agregar `otros` si la UI debe exponerlo; si no, enviar default `0`. |

## Archivos a Eliminar o Deprecar

No conviene borrar `build_seed_templates.py` en el mismo PR si los tests todavía lo usan como fallback. Mejor fasearlo:

1. Crear `import_resplan_templates.py`.
2. Regenerar catálogo real.
3. Cambiar tests para no depender de generación sintética.
4. Marcar `build_seed_templates.py` como legacy.
5. Eliminarlo en un PR posterior si no queda uso.

También hay que eliminar previews/templates sintéticos que ya no estén listados en `catalog.json`, para evitar confusión y tamaño muerto.

## Dependencias

Ya existen:

- `numpy==1.26.4`
- `opencv-python-headless==4.10.0.84`
- `Pillow>=10.0.0`

Agregar para import offline:

- `shapely`
- `matplotlib`
- `networkx` solo si se usa `plan_to_graph` para validación futura; no requerido para MVP.

No agregar `geopandas` para el MVP salvo que el PKL real lo requiera al deserializar objetos. `geopandas` pesa más y complica instalación; si el PKL contiene geometrías Shapely puras, alcanza con `shapely`.

Ubicación recomendada:

- dependencias necesarias en runtime/import: `requirements.txt`;
- dependencias solo de herramienta offline: considerar `requirements-dev.txt` o sección documentada si el repo no tiene extras.

## Opciones Evaluadas

### Opción A - Reemplazo completo por subset ResPlan versionado

El repo incluye `catalog.json`, `templates/*.json` y `previews/*.png` ya generados. `ResPlan.zip` local se usa solo para regenerar.

Ventajas:

- runtime simple;
- sin fetch;
- endpoint actual casi intacto;
- DB seed actual sigue sirviendo.

Costos:

- el repo crece por PNGs/templates;
- hay que cuidar atribución y reproducibilidad.

Esta es la opción recomendada.

### Opción B - Committear ResPlan.zip completo

Ventajas:

- máxima reproducibilidad local;
- no depende de que alguien tenga el ZIP aparte.

Costos:

- alto impacto en tamaño del repo;
- clones más lentos;
- difícil de revisar;
- potencial fricción si el dataset cambia.

Solo conviene si el ZIP es razonable para el tamaño objetivo del repo o si se usa Git LFS.

### Opción C - Import runtime desde ZIP/PKL

Ventajas:

- no duplica artefactos generados.

Costos:

- mete Shapely/matplotlib/PKL en runtime;
- aumenta latencia y puntos de falla;
- contradice el requisito offline sin fetch runtime.

No recomendado.

## Recomendación

Implementar Opción A:

1. Mantener `ResPlan.zip` como input local de generación.
2. Versionar en el repo el subset operativo: `catalog.json`, `templates/*.json`, `previews/*.png`, manifest y atribución.
3. Agregar `otros` como octava clave del contrato de búsqueda.
4. Generar 10 templates por perfil/variante soportada.
5. Mantener `grid_shape = [40, 40]` por compatibilidad.
6. Copiar PNGs del dataset como previews.
7. Adaptar utilidades mínimas de ResPlan con atribución MIT.

## Riesgos

### Licencia y atribución

Riesgo: la metadata actual dice MIT, pero el repo debe conservar evidencia local de fuente/licencia para que el subset sea redistribuible.

Mitigación:

- guardar `ResPlan_ATTRIBUTION.md`;
- incluir URL, fecha, commit/tag si se usa;
- copiar texto de licencia si la licencia del dataset lo permite;
- documentar que los artefactos son derivados de ResPlan.

### Tamaño del repo

Riesgo: 10 templates por variante con PNGs puede crecer rápido.

Mitigación:

- versionar solo subset curado;
- comprimir PNGs razonablemente;
- evitar commitear PKL completo salvo decisión explícita;
- medir tamaño total antes del merge.

### Validez de `struct`

Riesgo: rasterizar geometría real a `40x40` puede perder puertas, ventanas o muros finos.

Mitigación:

- pintar puertas/ventanas al final;
- aplicar grosor mínimo de 1 celda para `wall`, `window`, `door`;
- validar presencia de `wall` e `interior`;
- revisar visualmente muestras por perfil.

### Escala física

Riesgo: `40x40` + `cell_size_m=0.05` no representa escala residencial real.

Mitigación:

- mantenerlo como compatibilidad MVP;
- no usar estos templates para métricas físicas precisas;
- abrir un refactor futuro para grid variable o escala derivada.

### Cambio de contrato por `otros`

Riesgo: agregar una octava clave rompe tests o clientes que asumen 7 claves.

Mitigación:

- default `otros=0` en backend;
- normalizar claves faltantes a `0`;
- actualizar UI y tests;
- documentar que exact match incluye `otros`.

### PKL y seguridad de deserialización

Riesgo: Pickle ejecuta código al cargar si el archivo no es confiable.

Mitigación:

- cargar solo `ResPlan.zip` obtenido de la fuente definida;
- no aceptar uploads de PKL;
- ejecutar importador offline en entorno de desarrollo/CI controlado;
- preferir export intermedio JSON si se arma pipeline recurrente.

## Plan por Fases

### Fase 1 - Contrato y fixture mínimo

Cambios:

- agregar `otros` a `ENVIRONMENT_COUNT_KEYS`;
- agregar query param `otros=0`;
- actualizar tests de matcher exacto;
- crear fixture mini estilo ResPlan;
- crear `resplan_minimal_utils.py` con raster básico.

Criterios de aceptación:

- tests existentes de exact match siguen pasando;
- búsqueda con `otros=0` excluye templates con `otros=1`;
- importer fixture genera template válido `40x40`.

### Fase 2 - Importador offline

Cambios:

- crear `import_resplan_templates.py`;
- leer `ResPlan.zip`/PKL local;
- calcular `environment_counts`;
- seleccionar 10 por perfil;
- copiar PNGs;
- generar `catalog.json` y `templates/*.json`;
- escribir manifest con IDs seleccionados.

Criterios de aceptación:

- comando de import genera artefactos determinísticos;
- repetir el comando sin cambiar inputs no cambia diffs;
- cada template tiene preview PNG no vacío;
- cada template tiene `struct`, `rooms`, `rooms_inferred` shape `40x40`.

### Fase 3 - Catálogo real versionado

Cambios:

- reemplazar catálogo sintético por catálogo ResPlan;
- commitear previews reales;
- commitear manifest y atribución;
- deprecar `build_seed_templates.py`.

Criterios de aceptación:

- `GET /api/projects/{project_id}/template-floorplans` devuelve solo exactos;
- cada variante soportada devuelve hasta 10 templates;
- preview endpoint devuelve PNG real;
- seleccionar un template crea `review_bundle.json` compatible.

### Fase 4 - QA visual y limpieza

Cambios:

- revisar visualmente una muestra por perfil;
- eliminar archivos sintéticos no usados;
- documentar comando de regeneración;
- ajustar UI si `otros` queda visible.

Criterios de aceptación:

- previews se ven como planos residenciales reales;
- no quedan templates sintéticos listados;
- no hay assets huérfanos relevantes;
- QA puede reproducir catálogo desde manifest.

## Plan de Tests

La cobertura debe probar tres contratos: el importador genera artefactos válidos, el backend solo devuelve exact matches incluyendo `otros`, y la selección sigue produciendo un `review_bundle.json` usable. No usar el dataset completo en tests automatizados; usar fixture mini y dejar el dataset real para regeneración/QA visual.

### Fixtures

Crear `apps/api/tests/fixtures/resplan_mini/` con:

- `plans.pkl` o `plans.json`: 2-3 planos mínimos con geometrías estilo ResPlan.
- `previews/plan-a.png`, `previews/plan-b.png`: PNGs pequeños pero válidos.
- `manifest.json`: perfiles objetivo con `target_count` reducido para test, por ejemplo `2`.

Casos mínimos del fixture:

- `plan-a`: `1 dormitorio`, `1 bano`, `1 cocina`, `1 living_comedor`, `otros=0`.
- `plan-b`: mismo perfil base pero con `storage` o `balcony`, por lo tanto `otros=1`.
- `plan-invalid`: geometría o preview faltante para probar rechazo.

### Tests Unitarios del Importador

Crear `apps/api/tests/test_resplan_template_import.py`.

Tests requeridos:

- `test_resplan_counts_map_native_categories_and_otros`: verifica `bedroom -> dormitorios`, `bathroom -> banos`, `kitchen -> cocina`, `living -> living_comedor`, y `storage/stair/balcony -> otros`.
- `test_resplan_counts_keep_non_native_fields_zero`: `lavadero`, `cochera` y `oficina_escritorio` quedan en `0` si no hay anotación manual.
- `test_rasterizer_outputs_fixed_40x40_matrices`: `struct`, `rooms`, `rooms_inferred` salen con shape `40x40`.
- `test_rasterizer_uses_only_supported_struct_values`: `struct` solo contiene `{0, 1, 2, 3, 4}`.
- `test_rasterizer_paints_doors_and_windows_over_walls`: si una puerta/ventana cae sobre muro, el valor final es `3` o `2`, no `1`.
- `test_room_ids_are_stable`: mismo input produce mismos IDs de `rooms`.
- `test_preview_is_copied_from_dataset_png`: el PNG de salida es byte-equivalente al PNG fuente del fixture.
- `test_importer_rejects_candidate_without_preview_by_default`: si falta preview y no se usa fallback explícito, el candidato no entra al catálogo.
- `test_importer_writes_deterministic_catalog_order`: dos ejecuciones con el mismo fixture producen mismo `catalog.json`.

### Tests de Validación del Catálogo

Agregar a `apps/api/tests/test_template_floorplans.py` o crear `apps/api/tests/test_resplan_catalog_contract.py`.

Tests requeridos:

- `test_catalog_entries_have_matching_template_and_preview`: cada entrada en `catalog.json` tiene `templates/{template_id}.json` y `previews/{preview_image}`.
- `test_catalog_environment_counts_include_otros`: todos los templates tienen las 8 claves exactas.
- `test_catalog_templates_are_resplan_sourced`: `source_name == "ResPlan"` y `source_url` apunta a `https://github.com/m-agour/ResPlan`.
- `test_catalog_templates_are_fixed_40x40`: `grid_shape == [40, 40]` y las tres matrices respetan esa dimensión.
- `test_catalog_previews_are_dataset_pngs`: previews existen, son PNG no vacíos y no son placeholders de 0 bytes.
- `test_catalog_has_ten_templates_per_supported_profile`: para cada perfil en `resplan_subset_manifest.json`, hay 10 templates exactos en `catalog.json`.
- `test_catalog_has_no_listed_synthetic_seed_ids`: ningún template listado depende de IDs sintéticos legacy como `res-1bed-1bath-001` salvo decisión explícita de compatibilidad.

### Tests del Matcher Exacto

Actualizar `apps/api/tests/test_floorplan_template_matcher.py`.

Tests requeridos:

- `test_filter_exact_templates_includes_otros_in_exact_match`: `otros` participa del exact match.
- `test_filter_exact_templates_excludes_candidate_with_extra_otros`: pedir `otros=0` no devuelve un template con `otros=1`.
- `test_filter_exact_templates_matches_requested_otros`: pedir `otros=1` devuelve solo templates con `otros=1`.
- `test_filter_exact_templates_defaults_missing_otros_to_zero`: compatibilidad para payloads viejos o requests sin `otros`.
- `test_rank_templates_weights_otros_low_but_nonzero`: si se mantiene `rank_templates`, `otros` tiene peso menor pero afecta distancia.

### Tests API de Búsqueda

Actualizar `apps/api/tests/test_template_floorplans.py`.

Tests requeridos:

- `test_template_search_accepts_otros_query_param`: endpoint acepta `otros`.
- `test_template_search_defaults_otros_to_zero`: omitir `otros` equivale a `otros=0`.
- `test_template_search_returns_only_exact_matches_with_otros`: todos los candidates tienen los 8 conteos iguales al request.
- `test_template_search_returns_ten_for_supported_resplan_profile`: perfil soportado devuelve 10 candidates.
- `test_template_search_returns_empty_when_otros_does_not_match`: no rellena con cercanos si solo difiere `otros`.
- `test_template_search_candidates_have_dataset_preview_urls`: cada candidate tiene `preview_url`.
- `test_template_preview_endpoint_serves_resplan_png`: `GET /api/catalog/floorplan-templates/{id}/preview` devuelve PNG real.

### Tests de Selección y `review_bundle`

Actualizar `apps/api/tests/test_template_floorplans.py`.

Tests requeridos:

- `test_template_select_creates_resplan_template_pipeline_run`: seleccionar un template ResPlan crea planner run `pipeline_version = "template"`.
- `test_template_select_materializes_fixed_40x40_review_bundle`: `review_bundle.json` contiene `grid_shape == [40, 40]`.
- `test_template_select_preserves_struct_encoding`: bundle contiene `0 exterior`, `1 wall`, `2 window`, `3 door`, `4 interior`.
- `test_template_select_copies_dataset_preview_to_review_dir`: `floor_like_preview.png` existe y no está vacío.
- `test_template_select_review_bundle_matrices_are_consistent`: `struct`, `rooms`, `rooms_inferred` tienen misma dimensión y tipos serializables.

### Tests Web/E2E

Actualizar `apps/web/e2e/multifloor-template.spec.ts`.

Tests requeridos:

- Mockear candidates con `environment_counts` incluyendo `otros`.
- Si `otros` queda oculto en UI, assert que el request de búsqueda omite `otros` o lo envía como `0`, y que backend mocked responde consistente.
- Si `otros` queda visible en UI, assert que cambiarlo actualiza la query.
- `test template cards render preview images`: candidate con `preview_url` renderiza `<img>`.
- `test no partial match copy is shown`: la UI no muestra textos tipo `Difiere en...` en cards.
- `test selecting template advances floor to review`: selección sigue llevando el piso a `ready_for_review`.

### QA Visual Manual

Ejecutar sobre catálogo real después de regenerar:

1. Abrir la búsqueda para cada perfil soportado.
2. Confirmar que hay 10 cards por variante/perfil.
3. Revisar 2 previews por perfil:
   - se ven como planos residenciales reales;
   - no parecen grillas/cajas sintéticas;
   - muros, puertas y ventanas son distinguibles;
   - imagen no está rotada/cortada de forma confusa.
4. Seleccionar 1 template por perfil y abrir revisión:
   - `floor_like_preview.png` coincide visualmente con la card;
   - el bundle permite entrar al flujo de revisión sin errores.

### Comandos de Verificación

API enfocado:

```bash
python -m pytest \
  apps/api/tests/test_resplan_template_import.py \
  apps/api/tests/test_floorplan_template_matcher.py \
  apps/api/tests/test_template_floorplans.py \
  -q
```

API completo:

```bash
python -m pytest apps/api/tests -q
```

Web enfocado:

```bash
cd apps/web && npm run typecheck && npx playwright test e2e/multifloor-template.spec.ts
```

Web completo:

```bash
cd apps/web && npm run test && npm run typecheck && npm run test:e2e
```

Regeneración + validación del catálogo real:

```bash
python apps/api/app/catalog/floorplan_templates/import_resplan_templates.py \
  --resplan-zip /path/to/ResPlan.zip \
  --manifest apps/api/app/catalog/floorplan_templates/sources/resplan_subset_manifest.json \
  --output-dir apps/api/app/catalog/floorplan_templates \
  --templates-per-profile 10

python -m pytest \
  apps/api/tests/test_resplan_template_import.py \
  apps/api/tests/test_template_floorplans.py \
  -q
```

### Criterio de "Todo OK"

El refactor está listo para merge cuando:

- el importador es determinístico con fixture y con dataset local;
- `catalog.json` tiene 10 templates por perfil soportado;
- todos los templates tienen `environment_counts` con 8 claves;
- todos los templates tienen matrices `40x40`;
- todos los previews listados responden `200 image/png`;
- búsqueda devuelve solo exactos y respeta `otros`;
- selección genera `review_bundle.json` y copia preview;
- Playwright confirma que la UI muestra previews y no parciales;
- QA visual confirma que las imágenes parecen planos residenciales reales.

## Comando Propuesto

Ejemplo de CLI:

```bash
python apps/api/app/catalog/floorplan_templates/import_resplan_templates.py \
  --resplan-zip /path/to/ResPlan.zip \
  --manifest apps/api/app/catalog/floorplan_templates/sources/resplan_subset_manifest.json \
  --output-dir apps/api/app/catalog/floorplan_templates \
  --templates-per-profile 10
```

Salida esperada:

```text
Loaded ResPlan plans: 17000
Profiles requested: N
Templates written: N * 10
Catalog: apps/api/app/catalog/floorplan_templates/catalog.json
Previews: apps/api/app/catalog/floorplan_templates/previews/
```

## Notas de Implementación

`FloorplanTemplateImportService._is_valid_template_payload()` hoy valida solo presencia de claves y que `struct` sea lista. Con ResPlan conviene endurecerlo:

- claves completas en `environment_counts`;
- `grid_shape == [40, 40]`;
- dimensiones reales de matrices iguales a `grid_shape`;
- valores de `struct` permitidos;
- `preview_image` no vacío;
- `source_name == "ResPlan"`.

`filter_exact_templates()` no necesita cambiar de algoritmo. Solo debe tomar la nueva clave `otros` desde `ENVIRONMENT_COUNT_KEYS`.

`rank_templates()` puede mantenerse para usos futuros, pero el flujo principal debe seguir usando `filter_exact_templates()`.

`TemplateFloorplanService.materialize_for_floor()` no necesita rediseño. Si el template JSON es correcto, el bundle queda compatible automáticamente.

## Fuentes

- ResPlan GitHub: `https://github.com/m-agour/ResPlan`
- ResPlan README: describe `ResPlan.zip`, `resplan_utils.py`, `plot_plan`, geometrías vectoriales, PNGs y categorías del dataset.
- Código local revisado: `build_seed_templates.py`, `floorplan_template_import_service.py`, `template_floorplan_service.py`, `floorplan_template_matcher.py`, `floorplan_template.py`, `catalog_templates.py`, `template_floorplans.py`.
