# Asistente del Wizard — Plan técnico (v1)

> Acompaña a `WIZARD_CHAT_FAQ.md` (contenido) y a los casos de uso UC-01..UC-09.
> Estado: análisis técnico aprobado, listo para implementar. Avatar Lottie pendiente de validación del asset.

## Decisiones confirmadas

| Tema | Decisión |
|---|---|
| LLM | OpenAI **gpt-4o-mini**, vía **adapter propio sobre `httpx`** (ya es dependencia) |
| Llamada | Desde el **backend** (oculta API key, valida, rate-limit) |
| Endpoint | **Atado a `project_id`**: hereda acceso + snapshot del proyecto |
| Rate limit | **In-memory** por `project_id`/IP (piloto; no multi-worker-safe, documentar) |
| Seed FAQ | **YAML machine-readable** derivado del MD + seeder idempotente |
| Versionado | **Prompt versionado** (filas + `is_active`); **FAQ mutable** con `updated_by` |
| Conversación | Efímera en `sessionStorage` (sin persistencia server) |
| Idioma | Sigue el idioma del wizard (`document.documentElement.lang`) |
| Avatar | Lottie (`lottie-react`), estados idle/thinking/ok/help |

## Arquitectura (flujo de un mensaje)

```
Widget (PlanJourney, self_serve)
  → POST /api/projects/{project_id}/assistant/messages  { messages, step_id, lang }
     dep: require_project_context_access  (acceso + Project)  + guard entry_context==self_serve
  → AssistantService
       1. rate-limit (in-memory) por project_id/IP
       2. load prompt activo + FAQ enabled (TTL cache ≤60s)  ← DB
       3. filtra FAQ por step/scope
       4. arma project snapshot (ProposalService / PricingService)
       5. OpenAI gpt-4o-mini, temperature=0, structured output {can_answer, answer}
       6. guard server-side: si no hay evidencia (FAQ/snapshot) → fallback de DB
       7. EventService.record(chat_*)
  → { answer, can_answer, used_fallback }
```

## Modelo de datos (migración `20260611_0008`)

`assistant_prompts` (versionado):
- `id uuid pk`, `version int`, `system_prompt text`
- `fallback_idk_es/en`, `fallback_no_price_es/en`, `fallback_out_of_scope_es/en` (FB-01/02/03)
- `is_active bool`, `created_by str`, `created_at/updated_at`
- Activar versión nueva = insertar fila `is_active=true` y desactivar la anterior (revert = reactivar previa).

`assistant_faq_entries` (mutable):
- `id uuid pk`, `entry_key str unique` (ej. `UP-04`), `step str`, `scope str`
- `needs_project str|null`, `q_es/q_en/a_es/a_en text`
- `enabled bool`, `sort_order int`, `updated_by str`, `created_at/updated_at`
- Historial de FAQ: **deferido a v2**.

Sigue `Base`/`TimestampMixin`/`uuid_pk` de `apps/api/app/db/base.py`.

## Cambios por archivo

### Backend (`apps/api`)
- `app/db/models/assistant.py` — modelos nuevos.
- `app/db/models/__init__.py` — registrar.
- `alembic/versions/20260611_0008_assistant_tables.py` — tablas + seed desde YAML.
- `app/data/assistant_faq_seed.yaml` — seed canónico (derivado de `WIZARD_CHAT_FAQ.md`).
- `app/adapters/llm/__init__.py`, `base.py`, `openai.py` — adapter (patrón `adapters/payment`).
- `app/services/assistant_service.py` — orquestación + TTL cache + guards anti-alucinación.
- `app/services/assistant_admin_service.py` — CRUD prompt/FAQ (o extender `AdminService`).
- `app/schemas/assistant.py`, `app/schemas/assistant_admin.py` — request/response.
- `app/routers/assistant.py` — `POST /api/projects/{id}/assistant/messages`.
- `app/routers/admin.py` (o `assistant_admin.py`) — `/admin/assistant/*` bajo `require_admin_or_supervisor`.
- `app/routers/api.py` — `include_router`.
- `app/deps.py` — `get_assistant_service`, `get_llm_adapter`.
- `app/config.py` — `OPENAI_API_KEY`, `ASSISTANT_MODEL` (default `gpt-4o-mini`), `ASSISTANT_ENABLED`, `ASSISTANT_RATE_LIMIT_PER_HOUR`, `MAX_UPLOAD_MB` (default 20). Agregar a `validate_runtime()` para prod.
- `app/services/upload_service.py` — enforcement 20 MB (UP-04).
- `docker-compose.yml` / `docker-compose.cloud.yml` — `OPENAI_API_KEY`, `MAX_UPLOAD_MB`.

### Frontend (`apps/web`)
- `src/components/assistant/AssistantWidget.tsx` — FAB + panel + chips + estados.
- `src/components/assistant/AssistantAvatar.tsx` — Lottie (`lottie-react`).
- `public/assistant/*.json` — assets Lottie (pendiente validación).
- `src/components/journey/PlanJourney.tsx` — montar widget gateado a `entry_context==="self_serve"`; validar `file.size>20MB` en `UploadStep`.
- `src/lib/api.ts` — `sendAssistantMessage(...)` + métodos admin (`adminHeaders`).
- `src/app/admin/assistant/page.tsx` + `src/components/admin/AdminPages.tsx` — UI de edición (patrón catalog).
- `src/lib/adminAuth` — reusar token admin existente.
- `package.json` — `lottie-react`.

## Esfuerzo (rough)

| Bloque | Esfuerzo |
|---|---|
| Upload 20MB (independiente, mergeable ya) | S |
| Endpoint chat + adapter + service + guards | M |
| Tablas + migración + seed YAML | M |
| Admin CRUD backend | M |
| Admin UI web | M |
| Widget + Lottie | M |
| Rate limit in-memory | S |

## Validación

- Unit: `AssistantService` con adapter mockeado — answer / fallback / precio sin snapshot → FB-02.
- API: self_serve 200, assisted_sales 403, rate-limit 429.
- Admin: CRUD + 403 sin token + validación ES/EN faltante.
- Upload: archivo >20MB → `validation_status="invalid"`.
- Front: render gateado por `entry_context` + persistencia `sessionStorage`.

## Riesgos

- Cache por-worker (≤60s de inconsistencia tras edición admin en multi-worker). Aceptable; documentar.
- Modelo que ignora `can_answer` → guard server-side fuerza fallback si no hay evidencia.
- `require_project_context_access` permite anónimo en self_serve (correcto); **excluir** assisted_sales explícito en v1.
- Drift seed YAML vs MD: YAML = seed canónico, MD = documentación.
- Costo: mitigado por backend + rate-limit + `temperature=0` + salida corta (~USD 1–4/mes a volumen piloto).
