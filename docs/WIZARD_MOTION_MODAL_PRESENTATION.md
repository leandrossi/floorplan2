# Wizard Motion Modal Presentation

Status: propuesta cerrada para implementacion.

## Alcance

Las animaciones SVG aprobadas en `docs/motion-prototypes` se presentan dentro del wizard como un modal dismissible. El contenido visual aprobado no se redefine aca; este documento define solamente el patron de presentacion, comportamiento, accesibilidad, responsive, estado y validacion.

El objetivo de UI es que la animacion se sienta como una ayuda contextual dentro del flujo, no como una experiencia full-screen ni como una landing intermedia.

## Decisiones Cerradas

- El auto-open se persiste por `project_id + step`.
- No se persiste por usuario, porque el producto no tiene usuario en este flujo.
- En `self_serve`, el modal se abre automaticamente solo la primera vez que el proyecto llega a cada paso con asset disponible.
- En `assisted_sales`, el modal no se abre automaticamente. La ayuda visual queda disponible solo como accion manual/colapsada, para evitar repeticion en uso de vendedor.
- Cerrar el modal por cualquier mecanismo dismissible marca ese `project_id + step` como visto y evita futuros auto-open para ese paso.
- El usuario siempre puede volver a abrir la ayuda manualmente desde el paso, aunque ya haya sido vista.

## Contexto Del Proyecto

El wizard principal vive en `apps/web/src/components/journey/PlanJourney.tsx`.

Ya existe una base tecnica en `apps/web/src/components/journey/visual-guidance`:

- `manifest.ts` modela assets, copy, `entryContext`, locale y step.
- `MotionPlayer.tsx` ya contempla reduced motion, loading, fallback y eventos.
- `VisualGuidanceCard.tsx` y `VisualGuidanceDrawer.tsx` resuelven la presentacion actual como card inline/drawer.
- `useVisualGuidanceAnalytics.ts` emite `wizard_help_opened` y `wizard_visual_asset_viewed`.

El cambio recomendado es evolucionar esa base hacia un `VisualGuidanceModal`, no incrustar los SVG como bloques inline dentro de cada step.

## Vision Tecnica Actual

### Comportamiento Actual Confirmado

- `PlanJourney` se monta desde `/cliente-final/plan/[projectId]` con `expectedEntryContext="self_serve"` y desde `/vendedor-alarmas/plan/[projectId]` con `expectedEntryContext="assisted_sales"`.
- La ruta legacy `/plan/[projectId]` usa `LegacyPlanRedirect` y redirige a la ruta canonica segun `project.entry_context`.
- `PlanJourney` controla `currentStep` con `stepForProject(project)` y permite navegar solo a pasos no futuros mediante `stepIndex`.
- `AssistantWidget` se renderiza dentro de `WizardShell` y se muestra solo cuando `entryContext = self_serve`.
- `AssistantWidget` ya usa `sessionStorage` por proyecto para historial de chat; la persistencia del modal debe usar una clave diferente en `localStorage`.
- El paso `upload` ya no es solo carga de archivo: ahora tiene un selector entre `file` y `draw`, `MAX_UPLOAD_BYTES = 20 MB`, y la accion `api.createDrawnFloorplan(...)` para empezar desde un canvas.
- La guia visual actual esta conectada solo en `UploadStep`.
- En `UploadStep`, `VisualGuidanceDrawer` se muestra solo para `assisted_sales`; la card inline de `self_serve` ya no esta en el flujo actual.
- El manifest actual solo conoce el asset `upload-quality-basics` y el tipo `in_product_animation` basado en componente React (`UploadQualityAnimation`), mas `gif_loop` y `static_fallback`.
- En `apps/web/public/visual-guidance` existe actualmente `upload-quality-poster.svg`; los ocho SVG aprobados todavia viven en `docs/motion-prototypes`.
- `useReducedMotion()` ya existe y resuelve `window.matchMedia("(prefers-reduced-motion: reduce)")`.
- `useVisualGuidanceAnalytics()` ya centraliza propiedades comunes: `entry_context`, `project_id`, `step`, `asset_id`, `asset_kind`, `locale`, `opened_from`, `reduced_motion`, carga y fallo.
- Existe `AdminModal`, pero es un modal admin-local: enfoca el boton de cierre y cierra con Escape/click exterior, aunque no implementa focus trap completo, inert del fondo, restauracion de foco ni estilos especificos del wizard.
- `apps/web/package.json` no incluye librerias de dialog/focus management como Radix, Headless UI o React Aria. La implementacion debe hacerse con React/DOM nativo o agregar una dependencia de forma explicita.

### Impacto De Cambios Recientes

Los cambios agregados desde el primer armado hacen que el modal no deba vivir dentro de `UploadStep` como caso especial. Debe integrarse en el nivel comun de `PlanJourney`, porque:

- los assets aprobados cubren ocho pasos, no solo `upload`;
- `upload` ahora tiene dos subflujos (`file` y `draw`) y no conviene duplicar auto-open por submodo;
- el assistant tambien vive en el nivel shell/self-serve y comparte superficie visual con el modal;
- las rutas canonicas ya separan `self_serve` y `assisted_sales`, por lo que la regla de auto-open puede resolverse de forma central con `expectedEntryContext`;
- la navegacion entre pasos puede ocurrir por `StepRouter`, `onRefresh`, o seleccion manual de pasos anteriores, y el tracking de visto debe responder al `currentStep` efectivo, no a componentes internos.

## Flujo Tecnico Recomendado

1. `PlanJourney` resuelve `project`, `currentStep`, `expectedEntryContext`, locale y analytics.
2. Un helper `getVisualGuidanceForStep({ step, entryContext, locale })` devuelve el asset correcto para el paso actual.
3. `PlanJourney` renderiza `VisualGuidanceController` como sibling de `StepRouter` y `AssistantWidget`.
4. `VisualGuidanceController` decide:
   - no renderizar nada si no hay asset;
   - no auto-abrir si `entryContext = assisted_sales`;
   - auto-abrir si `entryContext = self_serve` y `useVisualGuidanceSeen(projectId, step)` indica que no fue visto;
   - exponer una accion manual para reabrir la ayuda cuando el paso lo necesite.
5. `VisualGuidanceModal` contiene el dialog, overlay, cierre, foco, estilos y player.
6. `SvgMotionPlayer` carga el SVG aprobado desde `/visual-guidance/...` solo cuando el modal esta abierto.
7. Al cerrar por boton, Escape o overlay, `VisualGuidanceController` llama `markSeen()` para persistir `project_id + step`.
8. Los eventos de analytics se emiten en paralelo y nunca bloquean cierre, navegacion o CTA primario.

## Archivos Y Contratos Relevantes

Frontend:

- `apps/web/src/components/journey/PlanJourney.tsx`: punto de integracion recomendado para controller/modal.
- `apps/web/src/components/journey/WizardShell.tsx`: shell visual donde vive el body del wizard.
- `apps/web/src/components/journey/visual-guidance/manifest.ts`: contrato de assets/copy por step, contexto y locale.
- `apps/web/src/components/journey/visual-guidance/useVisualGuidanceAnalytics.ts`: contrato de eventos existentes.
- `apps/web/src/components/journey/visual-guidance/useReducedMotion.ts`: preferencia de movimiento.
- `apps/web/src/components/journey/visual-guidance/VisualGuidanceDrawer.tsx`: entrada manual para vendedor.
- `apps/web/src/components/assistant/AssistantWidget.tsx`: superficie flotante self-serve que debe quedar por debajo del modal.
- `apps/web/src/components/admin/AdminModal.tsx`: referencia util, pero no reusable sin mejorar accesibilidad.

Assets:

- `docs/motion-prototypes/*.svg`: fuente aprobada de contenido.
- `apps/web/public/visual-guidance`: destino publico recomendado para assets servidos por Next.

Tests:

- `apps/web/src/components/journey/visual-guidance/VisualGuidance.test.tsx`: base para reduced motion/player.
- `apps/web/src/components/journey/PlanJourney.test.tsx`: lugar para probar integracion por contexto/step.
- `apps/web/e2e`: lugar para validacion responsive/browser con Playwright.

## Contrato De Manifest Recomendado

Extender sin romper los tipos actuales:

```ts
export type VisualGuidanceAssetKind =
  | "in_product_animation"
  | "gif_loop"
  | "static_fallback"
  | "svg_motion";

export type VisualGuidanceSvgAsset = VisualGuidanceBaseAsset & {
  kind: "svg_motion";
  svgSrc: string;
  svgFileSizeBytes: number;
};

export type VisualGuidanceOpenedFrom =
  | "inline_card"
  | "drawer"
  | "error_callout"
  | "auto_modal"
  | "manual_modal";
```

Cambios recomendados:

- Mantener `in_product_animation` para `UploadQualityAnimation` hasta retirarlo o migrarlo.
- Agregar `svg_motion` para los ocho SVG aprobados.
- Cambiar la busqueda por `assetId` a una busqueda por step: `getVisualGuidanceForStep({ step, entryContext, locale })`.
- Conservar `getVisualGuidanceItem(...)` temporalmente como compatibilidad para `UploadStep` mientras se migra.
- Mantener copy `en` y `es`; si un SVG aprobado esta en ingles, el modal puede localizar titulo/controles/resumen, pero no debe prometer que el texto embebido del SVG esta traducido hasta que exista version localizada.

## Persistencia Tecnica

Hook recomendado:

```ts
function useVisualGuidanceSeen(projectId: string, step: JourneyStep) {
  // returns { hydrated, seen, markSeen, resetSeenForTests }
}
```

Reglas:

- Clave: `floorplan2.visualGuidance.dismissed:${projectId}:${step}`.
- Canonicalizar `electric-board` como `alarm-panel-location` antes de construir la clave.
- No leer `localStorage` durante SSR/render inicial.
- Exponer `hydrated` para evitar auto-open antes de saber si la clave existe.
- Usar fallback en memoria ante excepciones de storage.
- No borrar ni tocar `assistant_chat_${projectId}` porque pertenece al assistant y usa `sessionStorage`.

## Modal Y Foco

Opcion recomendada sin nuevas dependencias:

- Implementar `VisualGuidanceModal` con `createPortal(document.body)`.
- Usar `role="dialog"`, `aria-modal="true"`, `aria-labelledby`, `aria-describedby`.
- Guardar `document.activeElement` al abrir y restaurarlo al cerrar.
- Enfocar el boton de cierre o el titulo con `tabIndex={-1}`.
- Implementar focus trap con sentinels o lista de elementos focusables dentro del panel.
- Cerrar por Escape.
- Cerrar por click en overlay.
- Bloquear scroll del body mientras esta abierto.
- Aplicar `aria-hidden` o `inert` al root de la app si esta disponible; si no, focus trap + overlay evita interaccion practica.
- Usar z-index mayor al assistant (`Assistant.module.css` usa `z-index: 40`), por ejemplo `z-index: 80`.

El `AdminModal` puede inspirar estructura, pero no debe copiarse tal cual para el wizard porque no cubre foco completo ni restauracion.

## Player SVG

Opcion recomendada para v1:

- Copiar los SVG aprobados a `apps/web/public/visual-guidance/motion/`.
- Renderizar con `<iframe title="..." src={item.asset.svgSrc}>` dentro del stage del modal.
- Usar `onLoad`/`onError` para analytics de carga.
- Para pausa/reproduccion, intentar acceder a `iframe.contentDocument` porque es same-origin y aplicar una clase o estilo global:
  - `svg * { animation-play-state: paused !important; }`
  - remover esa regla para reanudar;
  - para replay, actualizar `key` o recargar `src`.
- Para reduced motion, no mostrar controles de play/pause y confiar en el media query interno del SVG; ademas se puede inyectar regla `animation: none !important` como defensa.
- Si un navegador bloquea acceso al `contentDocument`, degradar sin romper: mantener reduced-motion por CSS media query y ocultar la promesa de pausa programatica solo en ese caso.

Opcion alternativa:

- Convertir cada SVG a componente React. Da control total de pausa/replay, pero aumenta esfuerzo y riesgo de romper contenido aprobado. No se recomienda para el primer corte.

## Integracion Con Upload Y Draw

El modal de `upload` debe explicar el concepto de floorplan claro y no bloquear ninguno de los dos caminos:

- `file`: el usuario puede cerrar y subir archivo normalmente.
- `draw`: el usuario puede cerrar y empezar canvas normalmente.

El auto-open de `upload` ocurre una vez al llegar al step, no una vez por modo `file/draw`.

El control manual de ayuda puede ubicarse cerca del header del paso, no dentro de cada submodo, para no duplicar controles.

## Integracion Con Assistant

Como `AssistantWidget` aparece solo en `self_serve`, el modal debe coordinar con el:

- el overlay del modal debe cubrir visualmente el assistant;
- el foco no debe poder entrar al assistant mientras el modal esta abierto;
- si el assistant estaba abierto, no hace falta cerrarlo, pero debe quedar inert/no interactuable hasta cerrar el modal;
- ambos componentes usan storage por proyecto, pero en namespaces distintos;
- los fallbacks del assistant pueden seguir diciendo "usa la guia del paso", porque la guia manual sigue disponible despues del dismiss.

## Opciones De Implementacion

### Opcion A: Controller Central En `PlanJourney` (Recomendada)

Crear `VisualGuidanceController` renderizado junto a `StepRouter`.

Ventajas:

- una sola regla de auto-open para todos los pasos;
- evita duplicar storage/analytics por step;
- convive con rutas canonicas y `expectedEntryContext`;
- facilita tests de contexto y step.

Costos:

- requiere extender manifest y pasar locale/analytics al controller;
- hay que decidir donde colocar el boton manual por step.

### Opcion B: Cada Step Renderiza Su Modal

Cada componente de step pide su asset y maneja auto-open.

Ventajas:

- cambios localizados por step;
- facil de introducir de a poco.

Costos:

- riesgo alto de comportamiento inconsistente;
- duplicacion de storage y eventos;
- `upload` ya tiene submodos y seria facil duplicar auto-open;
- mas dificil coordinar con assistant y navegacion.

### Opcion C: Reusar `AdminModal`

Usar `AdminModal` como base directa.

Ventajas:

- menor codigo inicial.

Costos:

- no tiene focus trap completo ni restauracion de foco;
- estilos/admin tokens no son el wizard;
- podria quedar por debajo o competir con assistant;
- no modela player/analytics/reduced motion.

Decision: implementar Opcion A y usar `AdminModal` solo como referencia minima de estructura.

## Secuencia De Implementacion Recomendada

1. Copiar assets aprobados de `docs/motion-prototypes` a `apps/web/public/visual-guidance/motion`.
2. Extender tipos del manifest con `svg_motion`, `auto_modal` y `manual_modal`.
3. Agregar entries de manifest para los ocho steps y ambos contextos cuando aplique.
4. Agregar `getVisualGuidanceForStep(...)` con fallback locale `en`.
5. Crear `useVisualGuidanceSeen(projectId, step)`.
6. Crear `SvgMotionPlayer`.
7. Crear `VisualGuidanceModal`.
8. Crear `VisualGuidanceController`.
9. Integrar controller en `PlanJourney` por debajo de `StepRouter` y antes/despues de `AssistantWidget` sin depender de orden visual gracias a portal/z-index.
10. Mantener `VisualGuidanceDrawer` para `assisted_sales`, pero alimentarlo desde el nuevo manifest por step.
11. Migrar o retirar el uso especifico de `upload-quality-basics` cuando el nuevo asset de `upload` quede activo.
12. Agregar tests unitarios y Playwright responsive.

## Mapping De Animaciones

Los primeros ocho SVG aprobados se asignan asi:

| Wizard step | SVG aprobado |
| --- | --- |
| `qualification` | `docs/motion-prototypes/home-basic-v4.svg` |
| `upload` | `docs/motion-prototypes/floor-plan-v1.svg` |
| `plan-validation` | `docs/motion-prototypes/plan-check-v1.svg` |
| `room-naming` | `docs/motion-prototypes/room-names-v1.svg` |
| `main-entry` | `docs/motion-prototypes/main-door-v1.svg` |
| `alarm-panel-location` | `docs/motion-prototypes/control-panel-v1.svg` |
| `risk` | `docs/motion-prototypes/diagnosis-v1.svg` |
| `proposals` | `docs/motion-prototypes/recommended-kit-v1.svg` |

`electric-board` se trata como alias legacy de `alarm-panel-location` y debe resolver al mismo asset del panel de alarma.

`price`, `checkout` y `confirmation` quedan fuera de esta tanda inicial de ocho SVG.

## Flujo De Usuario

1. El usuario entra o vuelve a un paso del wizard.
2. El wizard resuelve `entry_context`, `project_id`, `currentStep`, locale y asset de guidance.
3. Si `entry_context = self_serve`, existe asset para el paso y la clave `project_id + step` no esta vista, el modal se abre automaticamente despues de montar el contenido principal del paso.
4. El usuario puede cerrar con boton de cierre, tecla Escape o click fuera del panel.
5. Al cerrar, se persiste la clave vista para ese `project_id + step`.
6. El wizard queda visible debajo del overlay atenuado durante todo el tiempo.
7. El paso conserva su CTA principal visible al cerrar; el modal nunca reemplaza el contenido de trabajo del wizard.
8. Un control manual tipo "Ver ejemplo" / "Abrir ayuda visual" queda disponible en el paso para reabrir el modal.
9. En `assisted_sales`, se saltea el auto-open y se muestra solo el control manual colapsado cuando exista asset.

## Presentacion Del Modal

El modal debe tener estas reglas visuales:

- Overlay `fixed` sobre el wizard, con fondo oscuro/translucido moderado para que el wizard siga reconocible.
- Panel centrado, con ancho maximo cercano al canvas aprobado de `960px`, sin ocupar toda la pantalla en desktop.
- Ancho recomendado: `width: min(960px, calc(100vw - 32px))`.
- Alto recomendado: `max-height: calc(100dvh - 48px)`.
- En desktop, el SVG mantiene proporcion `16 / 9` y no supera aproximadamente `64dvh` de alto.
- En mobile, el panel usa margen visible, no pega a los bordes, y permite scroll interno si el contenido no entra.
- El panel usa el lenguaje existente del wizard: borde fino, radio bajo, fondo claro, tipografia sobria y sin tratamiento hero.
- El cierre esta siempre visible en la esquina superior derecha del panel.
- El header del modal puede contener titulo corto y proposito; no debe repetir todo el texto ya embebido en el SVG.
- Los controles de movimiento viven debajo del visual, no superpuestos al SVG.

## Comportamiento Del Player SVG

Los SVG aprobados tienen animacion CSS interna y `prefers-reduced-motion`. Por eso no deben tratarse como una imagen opaca sin controles si van a auto-animar.

El player recomendado debe:

- Cargar el SVG de forma lazy solo cuando el modal se abre o cuando el usuario lo solicita manualmente.
- Mostrar fallback estatico si falla la carga.
- Respetar `prefers-reduced-motion: reduce` y mostrar el estado final estatico.
- Incluir control de pausa/reproduccion cuando hay movimiento.
- Detener o pausar la animacion al cerrar el modal.
- Evitar que la carga del SVG bloquee el CTA primario del paso.

Implementacion recomendada para v1:

- Publicar los SVG aprobados bajo `apps/web/public/visual-guidance`.
- Renderizarlos en un contenedor controlable de mismo origen, preferentemente `iframe` con `title` accesible o player inline si se convierten a componente.
- Para pausa, aplicar una regla al documento del SVG o al wrapper inline que fuerce `animation-play-state: paused`.
- Para replay, recargar el `iframe` o resetear el key del player.
- Para reduced motion, confiar en el media query del SVG y ademas evitar mostrar controles de play/pause cuando `useReducedMotion()` da `true`.

## Persistencia De Visto

Clave recomendada:

`floorplan2.visualGuidance.dismissed:${projectId}:${step}`

Persistencia recomendada para v1:

- `localStorage`, porque no hay usuario y no se requiere persistencia cross-device.
- Fallback en memoria si `localStorage` no esta disponible.
- La lectura debe ocurrir en cliente despues de montar para evitar diferencias SSR/hidratacion.
- La escritura ocurre al cerrar el modal, sin depender de analytics.

## Estados

Estados minimos del modal:

- `not_eligible`: no hay asset para el step o no aplica por contexto.
- `pending_auto_open`: self-serve con asset y clave no vista.
- `open_auto`: modal abierto por primera vez del paso.
- `open_manual`: modal abierto por accion explicita.
- `dismissed`: cerrado y persistido como visto.
- `loading_asset`: SVG o fallback cargando.
- `asset_loaded`: visual listo.
- `asset_failed`: se muestra fallback estatico y texto de recuperacion.
- `reduced_motion`: se muestra estado estatico; no se auto-anima.
- `paused`: visual cargado con animacion detenida por el usuario.

## Accesibilidad

El modal debe cumplir:

- `role="dialog"` y `aria-modal="true"`, o `<dialog>.showModal()` con labels equivalentes.
- `aria-labelledby` conectado al titulo del modal.
- `aria-describedby` conectado a una descripcion breve del objetivo del visual.
- Foco inicial dentro del modal al abrir.
- Retorno de foco al control o elemento previo al cerrar.
- Cierre por Escape.
- Boton de cierre con nombre accesible localizado.
- Navegacion por teclado contenida dentro del modal mientras esta abierto.
- Fondo del wizard no interactuable mientras el modal esta abierto.
- Alt/title accesible para el SVG a nivel del player, incluso si el SVG ya contiene `title` y `desc`.
- Estado de carga/fallo comunicado con `aria-live="polite"` cuando corresponda.
- Reduced motion sin animacion obligatoria y con el mismo significado visual en estado estatico.

## Responsive

Desktop:

- Modal centrado.
- Panel maximo `960px`.
- SVG visible completo sin recortes.
- Overlay deja ver el wizard atenuado.

Tablet:

- Panel ocupa la mayor parte del ancho disponible, manteniendo margen lateral.
- Controles bajo el visual, en una sola fila si entran.

Mobile:

- Panel usa `calc(100vw - 24px)` y `calc(100dvh - 24px)`.
- Header compacto.
- SVG mantiene `16 / 9`; si no entra, el cuerpo del modal scrollea.
- Boton de cierre siempre visible.
- Controles envuelven a varias lineas sin desbordar.

## Analytics

Mantener los eventos existentes y agregar detalles:

- `wizard_help_opened`
  - `opened_from`: `auto_modal` o `manual_modal`
  - `entry_context`
  - `project_id`
  - `step`
  - `asset_id`
  - `locale`
  - `reduced_motion`

- `wizard_visual_asset_viewed`
  - `asset_kind`: `svg_motion` o `static_fallback`
  - `asset_loaded`
  - `asset_load_failed`
  - `asset_load_ms`
  - `opened_from`

Se puede agregar `wizard_help_dismissed` si producto quiere medir cierre temprano, pero no es requisito para el comportamiento.

## Cambios De Componentes

Cambios recomendados:

- Extender `visual-guidance/manifest.ts` para soportar assets `svg_motion` con `svgSrc`, `posterSrc`, `fileSizeBytes` y copy por step.
- Crear `VisualGuidanceModal.tsx` como contenedor modal reusable.
- Crear o extender un `SvgMotionPlayer.tsx` para los SVG aprobados.
- Crear `useVisualGuidanceSeen(projectId, step)` para leer/escribir `project_id + step`.
- Reemplazar el auto-open inline del upload por un patron comun en el nivel de `PlanJourney` o en un wrapper de step.
- Mantener `VisualGuidanceDrawer` para `assisted_sales` como entrada manual compacta.
- Mantener el boton manual en `self_serve` despues de cerrar el modal.

## Criterios De Aceptacion

- En `self_serve`, cada step con asset abre su modal automaticamente una sola vez por `project_id + step`.
- Al cerrar el modal y volver al mismo step del mismo proyecto, no se vuelve a abrir automaticamente.
- En otro step del mismo proyecto, el modal puede abrirse si ese `project_id + step` todavia no fue visto.
- En `assisted_sales`, ningun step abre modal automaticamente.
- El vendedor puede abrir la ayuda visual manualmente cuando exista asset.
- El modal no se ve full-screen en desktop.
- El wizard queda visible y atenuado debajo del overlay.
- El cierre es posible por boton, Escape y click fuera del panel.
- El foco queda contenido dentro del modal y vuelve al origen al cerrar.
- `prefers-reduced-motion: reduce` muestra estado estatico sin animacion obligatoria.
- La animacion puede pausarse cuando no hay reduced motion.
- La carga/fallo del SVG no bloquea el CTA principal del step.
- Mobile no tiene desbordes horizontales ni botones con texto cortado.
- Los eventos de analytics no bloquean la interaccion si fallan.

## Validacion Recomendada

- Unit tests para `useVisualGuidanceSeen`: clave por `project_id + step`, fallback sin `localStorage` y no mezcla proyectos.
- Unit tests para `VisualGuidanceModal`: auto-open self-serve, no auto-open assisted, cierre persiste visto, Escape cierra, manual reopen funciona.
- Tests de reduced motion con `window.matchMedia("(prefers-reduced-motion: reduce)")`.
- Test de accesibilidad basico con Testing Library: role dialog, labels, foco, boton de cierre.
- Playwright desktop y mobile para verificar tamano, overlay, scroll interno y ausencia de overflow.
- Verificacion visual de que los ocho SVG renderizan completos dentro del panel.
