# Estructura del Proyecto — floorplan2

> **Audiencia:** desarrolladores, operadores y mantenedores.  
> **Última revisión:** junio 2026.  
> **Fuente de verdad:** código en el repositorio (no planes futuros salvo que se indiquen).

Sistema de **detección automática de planos** y **planificación de instalación de alarmas residenciales**: imagen de plano → matrices estructurales → revisión humana → diagnóstico de riesgo → propuesta de dispositivos → precio y checkout.

---

## Vista general (30 segundos)

```mermaid
flowchart LR
    subgraph Entrada
        IMG[Imagen plano]
        RF[Roboflow API]
    end

    subgraph Procesamiento
        S01[Step 01 Parse]
        S02[Step 02 Classify]
        S03[Step 03 Rooms]
        S04[Step 04 Matrix]
    end

    subgraph Revisión
        REV[Review bundle]
        MARK[Marcadores semánticos]
    end

    subgraph Planificación
        RISK[Diagnóstico riesgo]
        PROP[Propuesta alarmas]
        KIT[Kit + precio]
    end

    IMG --> RF --> S01 --> S02 --> S03 --> S04 --> REV
    REV --> MARK --> RISK --> PROP --> KIT
```

El repositorio contiene **dos runtimes** que comparten la misma lógica de planificación:

| Runtime | Stack | Uso principal |
|---------|-------|---------------|
| **Producto (actual)** | Next.js + FastAPI + PostgreSQL | Flujo B2B/B2C, admin, checkout |
| **MVP Streamlit (legacy)** | Streamlit + archivos en disco | Desarrollo rápido, pruebas de pipeline |

---

## Arquitectura de capas

```mermaid
flowchart TB
    subgraph UI["Capa de presentación"]
        WEB["apps/web — Next.js 16"]
        ST["src/app.py — Streamlit wizard"]
        ADMIN["apps/web — Admin panel"]
    end

    subgraph API["Capa de aplicación"]
        FAST["apps/api — FastAPI"]
        CTRL["src/application — WizardController"]
    end

    subgraph SVC["Capa de servicios"]
        API_SVC["apps/api/app/services/*"]
        SRC_SVC["src/services/*"]
        PKG["packages/planner — wrappers"]
    end

    subgraph CORE["Núcleo de procesamiento"]
        PIPE["src/final_step0*.py — pipeline CV"]
        INFRA["src/infrastructure — runner, artifacts"]
        ACALA["vendor/acala_engine — motor alarmas"]
    end

    subgraph DATA["Persistencia"]
        PG[(PostgreSQL)]
        FS["workspaces/ + storage/"]
        S3["S3 (cloud)"]
    end

    WEB --> FAST
    ST --> CTRL
    ADMIN --> FAST
    FAST --> API_SVC --> PKG
    CTRL --> SRC_SVC --> INFRA
    PKG --> SRC_SVC
    API_SVC --> PG
    API_SVC --> FS
    API_SVC --> S3
    INFRA --> PIPE --> ACALA
    PKG --> ACALA
```

---

## Árbol del repositorio

```text
floorplan2/
├── apps/
│   ├── api/          # Backend FastAPI (producto)
│   └── web/          # Frontend Next.js (producto)
├── packages/
│   └── planner/      # Contratos y wrappers del planner (sin Streamlit)
├── src/              # Pipeline CV + wizard Streamlit + servicios compartidos
├── vendor/
│   └── acala_engine/ # Motor determinista de planificación de alarmas
├── config/           # pipeline_config.json — umbrales y tamaño de celda
├── docs/             # Especificaciones, ADRs, diseño, este documento
├── scripts/          # Smoke tests, seeds, backups, sync
├── tests/            # Tests del pipeline y packages/planner
├── workspaces/       # Artefactos por sesión (gitignored)
├── deploy/           # Configuración de despliegue
├── docker-compose.yml          # Postgres + Adminer (dev local)
├── docker-compose.cloud.yml    # Stack completo: api + web + postgres
├── run_workflow_final.py       # CLI Roboflow → result_workflow_final.json
├── run_final_pipeline.py       # Orquestador steps 01–05 (headless)
└── requirements.txt            # Deps Python raíz (Streamlit + pipeline)
```

---

## Pipeline de detección (steps 01–04)

Convierte la salida unificada de **Roboflow** (`result_workflow_final.json`) en matrices listas para revisión y planificación.

```mermaid
flowchart TD
    UP[Upload imagen] --> RF[Roboflow workflow]
    RF --> JSON[result_workflow_final.json]

    JSON --> S1["final_step01_parse_and_rasterize.py"]
    S1 --> |structural_mask.npy, room_polygons.npy| S2

    S2["final_step02_classify_space.py"] --> |interior/exterior| S3
    S3["final_step03_assign_rooms.py"] --> |room labels| S4
    S4["final_step04_build_matrix_csv.py"] --> |matrices CSV + review_bundle.json| REV

    REV[Revisión humana] --> S5["final_step05_plan_alarm.py"]
    S5 --> OUT[installation_proposal.json]
```

| Step | Archivo | Entrada | Salida principal |
|------|---------|---------|------------------|
| 01 | `src/final_step01_parse_and_rasterize.py` | JSON Roboflow | Máscaras estructurales y polígonos de habitación (`.npy`, previews PNG) |
| 02 | `src/final_step02_classify_space.py` | Máscaras step01 | Clasificación interior/exterior |
| 03 | `src/final_step03_assign_rooms.py` | Step02 + polígonos | Asignación de habitaciones |
| 04 | `src/final_step04_build_matrix_csv.py` | Steps anteriores | `final_structure_matrix.csv`, `final_rooms_matrix.csv`, `review_bundle.json` |
| 05 | `src/final_step05_plan_alarm.py` | `review_approved.json` | `installation_proposal.json`, grid final |

**Configuración:** `config/pipeline_config.json` — umbrales de confianza, tamaño de celda (`cell_size_cm`), reparación de muros, segmentación de habitaciones.

**Módulos de apoyo en `src/`:**

| Módulo | Función |
|--------|---------|
| `pipeline_common.py` | Utilidades compartidas (paths, I/O JSON, guardado de matrices) |
| `opening_adjacency.py` | Adyacencia de aberturas (puertas/ventanas) |
| `grid_topology_validate.py` | Validación topológica de la grilla |
| `struct_border_exterior_pad.py` | Padding del borde exterior |
| `review_bundle_io.py` | Lectura/escritura del bundle de revisión |

---

## Motor de alarmas (`vendor/acala_engine`)

Motor **determinista** basado en reglas. No usa ML en la fase de planificación.

```mermaid
flowchart LR
    FIX[Scenario / overlay JSON] --> IO[io_json.py]
    IO --> MODEL[model.py]
    MODEL --> GRID[grid_utils.py]
    GRID --> ZONES[zones.py]
    ZONES --> ENGINE[engine_alarm.py]
    ENGINE --> PROP[InstallationProposal]
    PROP --> DBG[debug_render.py]
```

| Módulo | Responsabilidad |
|--------|-----------------|
| `model.py` | Contrato de dominio: `GridMap`, `Room`, `Zone`, `DevicePlacement`, `InstallationProposal` |
| `io_json.py` | Carga fixtures JSON, exporta propuestas |
| `grid_utils.py` | Vecindad, componentes conectados, distancias, colisiones |
| `zones.py` | Zonas rojas/grises/prohibidas desde aberturas exteriores |
| `engine_alarm.py` | Colocación de panel, teclado, magnéticos, PIR/PIRCAM, sirenas |
| `alarm_rules.py` | Reglas de negocio por nivel de seguridad (MIN/OPTIMAL/MAX) |
| `scenario_builder.py` | Construcción de escenario desde overlay aprobado |

Documentación detallada: [`docs/alarm_engine.md`](alarm_engine.md), [`docs/model.md`](model.md).

---

## `packages/planner` — frontera para la API

Capa de abstracción que expone el pipeline Streamlit a **FastAPI** sin acoplar la API a Streamlit.

```mermaid
classDiagram
    class ProcessingPlanner {
        +save_upload()
        +run(ProcessingRequest)
    }
    class ReviewPlanner {
        +validate()
        +approve()
    }
    class RiskPlanner {
        +build(RiskBuildRequest)
    }
    class ProposalPlanner {
        +build(ProposalBuildRequest)
    }
    class KitPlanner {
        +build(KitBuildRequest)
    }
    class WorkspacePlanner {
        +get_or_create(session_id)
    }

    ProcessingPlanner --> FloorplanProcessingService
    ReviewPlanner --> ReviewService
    RiskPlanner --> RiskService
    ProposalPlanner --> ProposalService
    KitPlanner --> KitService
```

| Archivo | Rol |
|---------|-----|
| `contracts.py` | DTOs tipados (request/result) |
| `processing.py` | Wrapper de `FloorplanProcessingService` |
| `review.py` | Validación y aprobación de revisión |
| `risk.py` | Generación de overlay de riesgo |
| `proposal.py` | Propuestas por nivel de seguridad |
| `kit.py` | Ensamblado de kit comercial |
| `workspaces.py` | Gestión de workspace por sesión |
| `artifacts.py` | Rutas y copia de artefactos |
| `errors.py` | `PlannerError` y subclases |

---

## `apps/api` — Backend FastAPI

```mermaid
flowchart TB
    MAIN[app/main.py] --> HEALTH[/health]
    MAIN --> API["/api/*"]

    API --> PROJ[projects]
    API --> UPL[uploads]
    API --> RUN[planner_runs]
    API --> REV[reviews]
    API --> RISK[risk]
    API --> PROP[proposals]
    API --> PRICE[pricing]
    API --> CHK[checkout]
    API --> EVT[events]
    API --> ADM[admin]
    API --> SALES[sales]
    API --> ART[artifacts]

    PROJ --> PS[project_service]
    RUN --> PO[planner_orchestrator]
    PO --> PKG[packages/planner]

    PS --> DB[(PostgreSQL)]
    PO --> FS[storage local / S3]
```

### Routers (`apps/api/app/routers/`)

| Router | Prefijo | Función |
|--------|---------|---------|
| `health` | `/health` | Liveness |
| `projects` | `/api/projects` | CRUD de proyecto, calificación, estado del journey |
| `uploads` | `/api/projects/{id}/floorplan-uploads` | Upload multipart del plano |
| `planner_runs` | `/api/planner-runs` | Inicio y polling del procesamiento |
| `reviews` | `/api/.../reviews` | Validación y aprobación del review bundle |
| `risk` | `/api/.../risk` | Diagnóstico de riesgo |
| `proposals` | `/api/.../proposals` | Propuestas de instalación |
| `pricing` | `/api/pricing` | Catálogo y cálculo de precio |
| `checkout` | `/api/checkout` | Órdenes y pagos (Stripe/manual) |
| `events` | `/api/events` | Analytics de funnel |
| `admin` | `/api/admin` | Operaciones internas |
| `sales` | `/api/sales` | Flujo vendedor |
| `artifacts` | `/api/artifacts` | Acceso firmado a artefactos |

### Servicios clave

| Servicio | Responsabilidad |
|----------|-----------------|
| `planner_orchestrator.py` | Puente UUID proyecto/run → workspace del planner |
| `planner_run_service.py` | Ciclo de vida del run (sync en dev) |
| `upload_service.py` | Persistencia de uploads |
| `review_service.py` | Estado de revisión en DB + filesystem |
| `risk_service.py` | Overlay de riesgo |
| `proposal_service.py` | Propuestas persistidas |
| `pricing_service.py` | Catálogo y totales |
| `checkout_service.py` | Órdenes, webhooks de pago, email |

### Modelos DB (`apps/api/app/db/models/`)

```mermaid
erDiagram
    users ||--o{ projects : owns
    customers ||--o{ projects : has
    projects ||--o{ floorplan_uploads : has
    projects ||--o{ planner_runs : triggers
    planner_runs ||--o{ artifacts : produces
    projects ||--o| reviews : has
    projects ||--o{ proposals : has
    projects ||--o| orders : may_have
    catalog_items ||--o{ order_lines : referenced
```

Migraciones: `apps/api/alembic/versions/` (Alembic).

### Adaptadores (`apps/api/app/adapters/`)

| Adaptador | Implementaciones | Uso |
|-----------|------------------|-----|
| `storage/` | `local`, `s3` | Uploads y artefactos |
| `payment/` | `manual`, `stripe` | Checkout |
| `email/` | `logging`, `smtp` | Confirmaciones de pedido |

---

## `apps/web` — Frontend Next.js

```mermaid
flowchart LR
    subgraph Rutas públicas
        HOME["/ — Landing"]
        CF["/cliente-final"]
        VA["/vendedor-alarmas"]
    end

    subgraph Journey
        PLAN["/plan/[projectId]"]
        CFPLAN["/cliente-final/plan/[projectId]"]
        VAPLAN["/vendedor-alarmas/plan/[projectId]"]
    end

    subgraph Post-venta
        CHK["/checkout/return"]
        CONF["/confirmation/[orderId]"]
    end

    subgraph Admin
        ADM["/admin/*"]
    end

    HOME --> PLAN
    CF --> CFPLAN
    VA --> VAPLAN
    PLAN --> CHK --> CONF
```

### Journey del usuario (`apps/web/src/lib/flow.ts`)

```mermaid
stateDiagram-v2
    [*] --> qualification: Crear proyecto
    qualification --> upload: Datos básicos
    upload --> plan_validation: Subir plano
    plan_validation --> room_naming: Procesamiento OK
    room_naming --> main_entry: Nombres habitaciones
    main_entry --> alarm_panel: Puerta principal
    alarm_panel --> risk: Ubicación panel
    risk --> proposals: Diagnóstico
    proposals --> price: Kit recomendado
    price --> checkout: Precio final
    checkout --> confirmation: Pago
    confirmation --> [*]
```

| Paso UI | Componente principal | API relacionada |
|---------|---------------------|-----------------|
| Home basics | `PlanJourney` / `LandingPage` | `PATCH /projects/{id}/qualification` |
| Floorplan | `MatrixViewport` | `POST /floorplan-uploads`, `POST /planner-runs` |
| Plan check | Review UI | `GET /planner-runs/{id}`, reviews |
| Room names / Main door / Panel | Wizard steps | `reviews` endpoints |
| Diagnosis | Risk overlay | `risk` endpoints |
| Recommended kit | Proposal cards | `proposals` endpoints |
| Final price | Pricing | `pricing` endpoints |
| Checkout | `CheckoutReturnPage` | `checkout` + Stripe |

### Estructura `apps/web/src/`

| Carpeta | Contenido |
|---------|-----------|
| `app/` | App Router de Next.js (páginas y rutas API internas) |
| `components/journey/` | Wizard completo (`PlanJourney`, `WizardShell`, guía visual) |
| `components/journey/visual-guidance/` | Animaciones SVG/GIF de ayuda contextual |
| `components/admin/` | Panel de administración |
| `components/ui/` | Design system (`Button`, `Card`, `Stepper`, …) |
| `lib/api.ts` | Cliente HTTP hacia FastAPI |
| `lib/flow.ts` | Máquina de estados del journey |
| `lib/types.ts` | Tipos TypeScript del dominio |
| `middleware.ts` | Auth admin / sales |

---

## `src/` — Wizard Streamlit (legacy) y servicios compartidos

```mermaid
stateDiagram-v2
    [*] --> INTRO
    INTRO --> UPLOAD
    UPLOAD --> PROCESSING
    PROCESSING --> REVIEW
    REVIEW --> REVIEW_MARKERS
    REVIEW_MARKERS --> RISK
    RISK --> PROPOSAL
    PROPOSAL --> KIT
    KIT --> [*]
```

| Capa | Archivos | Función |
|------|----------|---------|
| **Entry** | `app.py`, `wizard_app.py` | Punto de entrada Streamlit |
| **Application** | `application/wizard_controller.py`, `wizard_state.py`, `navigation.py` | Estado y navegación del wizard |
| **Domain** | `domain/contracts.py`, `domain/enums.py` | Contratos y pantallas (`WizardScreen`) |
| **Services** | `services/*.py` | Misma lógica que consume `packages/planner` |
| **Infrastructure** | `infrastructure/pipeline_runner.py`, `artifact_store.py`, adapters | Ejecución del pipeline y I/O |
| **UI** | `ui/screens/*`, `ui/components/*`, `ui/theme/*` | Pantallas y design tokens Streamlit |
| **Pipeline** | `final_step0*.py` | Steps CV headless |

**Arranque local:**

```bash
PYTHONPATH=src:vendor/acala_engine/src streamlit run src/app.py
```

---

## Flujo de datos end-to-end (producto)

```mermaid
sequenceDiagram
    actor U as Usuario
    participant W as apps/web
    participant A as apps/api
    participant P as packages/planner
    participant CV as Pipeline src/
    participant E as acala_engine

    U->>W: Subir plano + calificación
    W->>A: POST /projects, POST /floorplan-uploads
    A->>P: save_upload + run processing
    P->>CV: steps 01–04 (Roboflow + matrices)
    CV-->>P: review_bundle.json
    P-->>A: artefactos en storage
    A-->>W: planner_run succeeded

    U->>W: Revisar plano, marcar entradas
    W->>A: POST reviews (validate/approve)
    A->>P: approve review
    P->>E: build risk + proposals
    E-->>A: installation_proposal
    A-->>W: proposals + pricing

    U->>W: Checkout
    W->>A: POST checkout
    A-->>W: order + confirmation
```

---

## Workspaces y artefactos

Cada sesión de procesamiento usa un directorio bajo `workspaces/` (o `APP_WORKSPACES_ROOT`):

```text
workspaces/session_<id>/
├── uploads/              # Imagen original
├── processing/
│   ├── roboflow/         # result_workflow_final.json
│   ├── step01/ … step04/ # Salidas intermedias del pipeline
│   └── step05/           # Propuesta final (post-aprobación)
└── review/
    ├── review_bundle.json
    └── review_approved.json   # Generado tras revisión humana
```

En producción cloud, la API persiste metadatos en **PostgreSQL** y archivos en **storage local** (`/data/storage`) o **S3** según `STORAGE_PROVIDER`.

---

## Infraestructura y despliegue

```mermaid
flowchart TB
    subgraph Dev local
        DC[docker-compose.yml]
        DC --> PG1[(Postgres :5432)]
        DC --> ADM[Adminer :8080]
    end

    subgraph Cloud / staging
        DCC[docker-compose.cloud.yml]
        DCC --> PG2[(Postgres)]
        DCC --> API_C[api :8000]
        DCC --> WEB_C[web :3000]
        API_C --> PG2
        WEB_C --> API_C
    end

    subgraph Legacy MVP
        RENDER[render.yaml — Streamlit]
    end
```

| Recurso | Descripción |
|---------|-------------|
| `docker-compose.yml` | Solo Postgres + Adminer para dev de la API |
| `docker-compose.cloud.yml` | Stack api + web + postgres con healthchecks |
| `render.yaml` | Despliegue Streamlit MVP (servicio persistente) |
| `deploy/` | Scripts y notas de despliegue |
| `docs/DOCKER_DEPLOYMENT.md` | Guía operativa Docker |
| `docs/PHASE_9_PRODUCTION_RUNBOOK.md` | Runbook de producción |

### Variables de entorno críticas

| Variable | Dónde | Propósito |
|----------|-------|-----------|
| `ROBOFLOW_API_KEY` | API / pipeline | Detección en Roboflow |
| `DATABASE_URL` | API | PostgreSQL |
| `APP_WORKSPACES_ROOT` | API / Streamlit | Raíz de workspaces |
| `LOCAL_STORAGE_ROOT` | API | Storage de uploads |
| `NEXT_PUBLIC_API_BASE_URL` | Web (build) | URL del backend |
| `ADMIN_API_TOKEN` / `ADMIN_WEB_TOKEN` | API / Web | Auth admin |

---

## Tests y calidad

```mermaid
flowchart LR
    T1["pytest apps/api"] --> API_Tests
    T2["pytest tests/"] --> Pipeline_Tests
    T3["pytest vendor/acala_engine"] --> Engine_Tests
    T4["npm test — apps/web"] --> Vitest
    T5["playwright — apps/web"] --> E2E
    T6["scripts/run_all_tests.sh"] --> All
    T7["scripts/smoke_live_stack.py"] --> Smoke
```

| Suite | Ubicación | Qué valida |
|-------|-----------|------------|
| API | `apps/api/tests/` | Endpoints, DB, checkout, roles |
| Pipeline | `tests/` | Wrappers planner, topología grid |
| Engine | `vendor/acala_engine/tests/` | Reglas de alarmas, fixtures |
| Web unit | `apps/web/src/**/*.test.tsx` | Componentes y flow |
| E2E | `apps/web/e2e/` | Journey completo (Playwright) |

---

## Scripts operativos (`scripts/`)

| Script | Función |
|--------|---------|
| `run_all_tests.sh` | Ejecuta todas las suites |
| `smoke_live_stack.py` | Smoke test del stack api+web en vivo |
| `smoke_cloud.sh` | Smoke en entorno cloud |
| `seed_api_catalog.py` | Seed del catálogo de precios |
| `run_planner_flow.py` | Flujo planner headless |
| `backup_api_db.sh` / `restore_api_db.sh` | Backup/restore Postgres |
| `sync_acala_engine.sh` | Sincroniza vendor/acala_engine |

---

## Documentación relacionada

| Documento | Tema |
|-----------|------|
| [`README.md`](../README.md) | Quick start Streamlit |
| [`apps/api/README.md`](../apps/api/README.md) | Setup API y endpoints |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Arquitectura MVP original (Milestone -1) |
| [`overview.md`](overview.md) | Visión del motor ACALA |
| [`DETECTION_PIPELINE_SPEC.md`](DETECTION_PIPELINE_SPEC.md) | Especificación del pipeline |
| [`DETECTION_PIPELINE_TECHNICAL_IMPLEMENTATION.md`](DETECTION_PIPELINE_TECHNICAL_IMPLEMENTATION.md) | Implementación técnica CV |
| [`OVERLAY_JSON_CONTRACT.md`](OVERLAY_JSON_CONTRACT.md) | Contrato JSON de overlay |
| [`WIZARD_DUAL_MODE_FUNCTIONAL_SPEC.md`](WIZARD_DUAL_MODE_FUNCTIONAL_SPEC.md) | Wizard dual B2B/B2C |
| [`DOCKER_DEPLOYMENT.md`](DOCKER_DEPLOYMENT.md) | Despliegue Docker |
| [`design-system/`](design-system/) | Sistema de diseño UI |

---

## Mapa mental — ¿dónde tocar qué?

```mermaid
mindmap
  root((floorplan2))
    Cambiar reglas de alarmas
      vendor/acala_engine
      docs/alarm_engine.md
    Mejorar detección CV
      src/final_step0*.py
      config/pipeline_config.json
    Nuevo endpoint API
      apps/api/app/routers
      apps/api/app/services
    Nueva pantalla wizard web
      apps/web/src/components/journey
      apps/web/src/lib/flow.ts
    UI Streamlit legacy
      src/ui/screens
      src/application
    Precios y checkout
      apps/api pricing/checkout
      apps/web checkout pages
    Despliegue
      docker-compose.cloud.yml
      docs/PHASE_9_PRODUCTION_RUNBOOK.md
```

---

## Glosario rápido

| Término | Significado |
|---------|-------------|
| **Review bundle** | JSON con matrices, previews y metadatos para revisión humana |
| **Review approved** | Overlay corregido por el usuario (entradas, panel, pintura estructural) |
| **Planner run** | Ejecución del pipeline 01–04 asociada a un proyecto |
| **Security level** | MIN / OPTIMAL / MAX — densidad de dispositivos |
| **Red zone** | Área de riesgo derivada de aberturas exteriores |
| **Workspace** | Directorio aislado por sesión con todos los artefactos |
