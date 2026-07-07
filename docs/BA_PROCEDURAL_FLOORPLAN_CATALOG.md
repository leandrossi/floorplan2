# Business Analyst Handoff: Catálogo Procedural Offline de Planos

Date: 2026-06-30

Status: ready for technical analysis

Related documents:

- `docs/TA_PROCEDURAL_FLOORPLAN_CATALOG.md` — análisis técnico y arquitectura propuesta.
- `docs/BA_TEMPLATE_FLOORPLAN_SEARCH_CORRECTION.md` — contrato de búsqueda exacta por ambientes.
- `docs/TA_RESPLAN_CATALOG_IMPORT.md` — análisis técnico previo de catálogo ResPlan, parcialmente superseded por este documento.
- `apps/api/app/catalog/floorplan_templates/` — catálogo estático actual.
- `apps/api/app/services/floorplan_template_import_service.py` — importación del catálogo a DB.
- `apps/api/app/services/template_floorplan_service.py` — materialización template -> `review_bundle.json`.

## Problem Statement

El catálogo basado en ResPlan no cubre de forma confiable todas las combinaciones de ambientes necesarias y algunos templates pueden fallar al materializarse en matriz para Plan check. El usuario necesita elegir ejemplos que coincidan exactamente con los ambientes solicitados, sin recibir planos con errores estructurales ni opciones repetidas visualmente.

La solución requerida es generar internamente, por única vez y de forma offline, un catálogo completo de planos procedurales válidos. El catálogo debe cubrir todas las combinaciones soportadas, ofrecer **5 alternativas diversas por combinación**, identificar los ambientes generados y permitir búsqueda exacta simple desde DB.

## Users And Jobs

- **Cliente self-serve:** quiere elegir rápidamente un plano parecido a su vivienda entre alternativas válidas, sin corregir errores de matriz antes de avanzar.
- **Ventas asistida:** necesita ejemplos consistentes y repetibles para configurar proyectos sin depender de datos externos ni estados viejos de DB.
- **Equipo de operaciones/QA:** necesita regenerar y verificar el catálogo completo con un comando reproducible.

## Confirmed Product Decisions

| Tema | Decisión |
|------|----------|
| Fuente de planos | Generación procedural interna offline. |
| Cantidad de alternativas | 5 planos por combinación exacta de ambientes. |
| Realismo visual | No se requiere realismo extremo; prioridad en validez, claridad y diversidad. |
| Identificación de ambientes | Cada ambiente debe estar identificado por tipo (`baño`, `cocina`, `dormitorio`, etc.). |
| Texto sobre preview | No es obligatorio escribir texto dentro del plano. Se permite colorear ambientes y mostrar etiquetas/leyenda fuera o junto al preview. |
| Repetición | No se deben repetir planos para una misma combinación de ambientes. |
| Búsqueda | Exact match por ambientes; no fuzzy fallback en el flujo principal. |
| Momento de generación | Una vez offline/batch, no en runtime por búsqueda del usuario. |

## Supported Environment Range

El catálogo debe cubrir estas dimensiones:

| Ambiente | Rango |
|----------|-------|
| `dormitorios` | 0 a 4 |
| `banos` | 1 a 3 |
| `living_comedor` | siempre 1 |
| `cocina` | 0 a 1 |
| `lavadero` | 0 a 1 |
| `cochera` | 0 a 1 |
| `oficina_escritorio` | 0 a 1 |
| `otros` | 0 a 2 |

Total esperado:

- 720 combinaciones de ambientes.
- 5 alternativas por combinación.
- **3600 planos activos** en catálogo.

## In Scope

- Generar un catálogo procedural completo para las 720 combinaciones.
- Guardar 5 alternativas válidas y diversas por combinación.
- Persistir los templates en DB con atributos consultables para búsqueda exacta.
- Generar previews que permitan distinguir ambientes por color o leyenda.
- Guardar metadata de habitaciones para que cada ambiente tenga tipo identificable.
- Validar cada plano contra el mismo contrato que usa Plan check.
- Mantener el flujo existente: elegir ejemplo -> abrir Plan check -> usuario confirma manualmente.
- Agregar reportes de generación y tests automáticos de catálogo completo.

## Out Of Scope

- Generar planos en runtime cuando el usuario busca.
- Usar ResPlan como fuente principal.
- Reparar automáticamente planos externos inválidos.
- Buscar por similitud o completar con perfiles cercanos.
- Realismo arquitectónico avanzado, decoración, muebles, medidas comerciales exactas o renders fotorrealistas.
- Escribir nombres dentro de la imagen del plano como requisito obligatorio.

## Functional Requirements

### RF-1 — Enumeración completa de combinaciones

El sistema debe poder enumerar todas las combinaciones soportadas a partir de los rangos definidos en este documento. Cada combinación debe representarse como `environment_counts` con las 8 keys actuales:

- `dormitorios`
- `banos`
- `cocina`
- `living_comedor`
- `lavadero`
- `cochera`
- `oficina_escritorio`
- `otros`

### RF-2 — Cinco alternativas por combinación

Para cada combinación exacta, el catálogo activo debe contener exactamente 5 templates.

Los templates deben tener `variant_index` o equivalente del 1 al 5 para ordenar resultados de manera determinística.

### RF-3 — Diversidad dentro de la misma combinación

Las 5 alternativas de una misma combinación no deben ser duplicados ni cambios triviales.

La diversidad mínima esperada debe cubrir al menos diferencias en una o más de estas dimensiones:

- distribución relativa de ambientes;
- posición del living/comedor;
- posición de dormitorios;
- ubicación de cocina/lavadero;
- ubicación de cochera si aplica;
- forma general del layout;
- orientación o ubicación de puerta principal.

### RF-4 — Identificación de ambientes

Cada template debe conservar información suficiente para identificar el tipo de cada habitación generada.

La identificación puede resolverse con:

- metadata por `room_id` -> `room_type`;
- preview con colores por tipo de ambiente;
- leyenda o labels fuera del dibujo principal;
- `alt`/metadata accesible en UI.

No es obligatorio insertar texto dentro del PNG del plano.

### RF-5 — Preview visual claro

Cada template debe tener una preview PNG.

La preview debe:

- mostrar paredes, puertas y ventanas;
- distinguir ambientes por color o patrón;
- permitir comparación visual entre las 5 alternativas;
- mantener proporción sin deformar la imagen;
- incluir o exponer etiquetas de ambiente en UI.

### RF-6 — Puertas y ventanas

Cada plano generado debe incluir:

- al menos una puerta principal que toque exterior;
- puertas internas suficientes para que los ambientes sean accesibles según el grafo del layout;
- ventanas en ambientes relevantes cuando haya pared exterior disponible, por ejemplo living/comedor, dormitorios, cocina u oficina.

Las puertas y ventanas deben codificarse en la matriz `struct` usando los valores existentes del sistema.

### RF-7 — Validez de matriz

Ningún template debe entrar al catálogo activo si produce errores bloqueantes en Plan check.

Como mínimo, cada template debe validar:

- shape `40x40`;
- valores `struct` soportados;
- existencia de interior;
- existencia de paredes;
- puerta principal sugerible;
- ubicación de tablero sugerible;
- `validate_grid_for_alarm()` sin `blocking_errors`;
- `ReviewPlanner.validate()` sin `blocking_errors` luego de materializar el template a `review_bundle.json`.

### RF-8 — Persistencia en DB

Los templates generados deben importarse a la DB de forma que la búsqueda exacta no dependa de escanear JSON en memoria.

La DB debe poder filtrar por:

- `dormitorios`
- `banos`
- `cocina`
- `living_comedor`
- `lavadero`
- `cochera`
- `oficina_escritorio`
- `otros`
- `is_active`

La DB también debe guardar metadata útil para auditoría:

- `template_id`;
- `variant_index`;
- `generator_version`;
- `generation_seed`;
- `matrix_checksum`;
- `validation_status`;
- `preview_asset_path`;
- source `procedural`.

### RF-9 — Búsqueda exacta simple

Cuando el usuario busca ejemplos para una combinación soportada, el backend debe devolver exactamente 5 candidatos activos que coincidan con todos los ambientes solicitados.

El orden debe ser determinístico por `variant_index` o por un ranking estable equivalente.

### RF-10 — Regeneración reproducible

El proceso offline debe poder correrse nuevamente y producir resultados determinísticos para la misma versión del generador y los mismos seeds.

Si cambia `generator_version`, el sistema debe poder distinguir catálogos anteriores de catálogos nuevos.

### RF-11 — Reporte de generación

Cada corrida debe producir un reporte con:

- total de combinaciones esperadas;
- total de templates generados;
- perfiles con menos de 5 válidos;
- cantidad de candidatos rechazados por error;
- errores agrupados por código (`INT_EXT_ADJ`, `EXTERIOR_ISLAND`, etc.);
- duración total;
- versión del generador.

## Non-Functional Requirements

- La generación debe ser offline y no bloquear la experiencia del usuario.
- La búsqueda en runtime debe responder usando DB, sin generar planos en caliente.
- El catálogo debe ser determinístico y versionable.
- Los templates activos deben ser seguros de materializar en Plan check.
- El proceso debe poder ejecutarse localmente y en CI/job controlado.
- La validación debe fallar el build/job si alguna combinación queda sin 5 templates válidos.

## Acceptance Criteria

### AC-1 — Cobertura completa

Dado el rango de ambientes definido, cuando se ejecuta el generador offline, entonces se generan 720 combinaciones y 3600 templates válidos activos.

### AC-2 — Cinco resultados exactos

Dada cualquier combinación soportada, cuando el usuario busca ejemplos, entonces el backend devuelve exactamente 5 candidatos y todos tienen `environment_counts` idéntico al request.

### AC-3 — Sin errores al materializar

Dado cualquier template activo, cuando se selecciona como ejemplo y se materializa a `review_bundle.json`, entonces `ReviewPlanner.validate()` responde sin `blocking_errors`.

### AC-4 — Primer resultado validado

Dado un usuario con una planta que busca `2 dormitorios`, `1 baño`, `1 cocina`, `1 living_comedor`, cuando selecciona el primer ejemplo, entonces Plan check abre sin errores bloqueantes de matriz.

### AC-5 — Ambientes identificables

Dado cualquier preview de template, cuando el usuario compara alternativas, entonces puede identificar qué ambiente corresponde a dormitorio, baño, cocina, living/comedor, lavadero, cochera, oficina u otros mediante color/leyenda/metadata visible.

### AC-6 — Alternativas diversas

Dada una combinación soportada, cuando se observan sus 5 alternativas, entonces no hay dos previews iguales ni dos matrices con el mismo `matrix_checksum`.

### AC-7 — Puertas y ventanas

Dado cualquier template activo, entonces contiene al menos una puerta principal válida, puertas internas para accesibilidad y ventanas cuando exista pared exterior disponible para ambientes principales.

### AC-8 — DB stale no usa matrices viejas

Dado que existe un template en DB con el mismo `template_id` pero payload distinto al catálogo actual, cuando se dispara búsqueda o seed de catálogo, entonces el registro se actualiza antes de devolver resultados.

### AC-9 — Reporte auditable

Dada una corrida del generador, entonces se produce un `generation_report.json` con conteos, rechazos, errores por código y versión del generador.

### AC-10 — No generación runtime

Dada una búsqueda de templates en UI, entonces el backend no ejecuta generación procedural en ese request; solo consulta templates activos ya generados/importados.

## Success Metrics

- 100% de combinaciones soportadas con 5 templates activos.
- 0 templates activos con `blocking_errors` al materializar.
- 0 búsquedas exactas soportadas con menos de 5 resultados.
- 0 duplicados por `matrix_checksum` dentro de una misma combinación.
- Tiempo de búsqueda backend p95 menor a 200 ms en ambiente local/dev con catálogo completo cargado.

## Risks And Assumptions

- **Assumption:** la grilla `40x40` sigue siendo el contrato objetivo para templates.
- **Assumption:** 5 alternativas por combinación reemplaza el objetivo anterior de 10 ejemplos.
- **Assumption:** living/comedor siempre existe y debe ser `1`.
- **Assumption:** `banos` mínimo `1`; no se soportan perfiles sin baño.
- **Risk:** si el generador produce layouts demasiado parecidos, el usuario puede percibir poca variedad aunque no haya duplicados técnicos.
- **Risk:** si se colorean ambientes, la UI debe mostrar leyenda o etiquetas accesibles para evitar ambigüedad.
- **Risk:** 3600 templates con matrices JSON puede aumentar tamaño de DB y tiempo de import inicial; debe evaluarse si conviene comprimir payload o guardar matrices como artefactos.
- **Risk:** ventanas pueden ser difíciles en habitaciones sin pared exterior; el criterio debe permitir excepción cuando no haya pared exterior disponible.

## Implementation Decisions For This Slice

- Los 5 ejemplos reemplazan el objetivo anterior de 10 ejemplos para el catálogo procedural completo.
- La UI debe mostrar ambientes identificables mediante colores y etiquetas/leyenda accesibles; no se requiere texto dentro del PNG.
- La fuente `procedural` debe quedar como metadata interna, no como copy visible para el cliente.
- La primera versión del proceso debe regenerar y validar el catálogo completo; regeneración parcial puede evaluarse después si el tiempo de corrida lo justifica.

