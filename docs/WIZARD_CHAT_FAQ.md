# Asistente del Wizard — Listado de FAQ (v1, para revisión)

> Estado: **borrador para revisar/corregir**. Esta es la base de conocimiento autorizada del chat. El bot SOLO puede responder con esto + el estado del proyecto. Si una pregunta no está cubierta acá ni en el estado del proyecto → fallback "no sé" (UC-05).
>
> Avatar v1: **Lottie, pendiente de validación antes de avanzar.**

## Cómo leer este documento

Cada entrada tiene:

- **ID**: identificador estable (ej. `UP-01`).
- **step**: paso(s) del wizard donde aplica, o `global`.
- **scope**: `proceso` | `dominio` | `comercial`.
- **needs_project**: campo del estado del proyecto que la respuesta necesita (si aplica). Si el campo no existe en runtime → fallback específico, no inventar.
- **q (ES/EN)** y **a (ES/EN)**.

Pasos del wizard (orden real): `qualification`, `upload`, `plan-validation`, `room-naming`, `main-entry`, `alarm-panel-location`, `risk`, `proposals`, `price`, `checkout`, `confirmation`.

Hechos del producto usados (verificados en código):
- Upload acepta: **PNG, JPEG, PDF**.
- Niveles de propuesta: **Basic / Recommended / Maximum** (Recommended es el destacado).
- Dispositivos del catálogo: panel, teclado, sensor de movimiento (PIR), sensor de apertura (magnético), sirena interior, sirena exterior.
- Pago: **Stripe** (checkout).
- `self_serve` = cliente final anónimo hasta antes de la propuesta/precio (pide nombre + email ahí).

---

## 0. Global / Meta

### GL-01
- **step:** global · **scope:** proceso
- **q (ES):** ¿Quién sos / qué podés hacer?
- **q (EN):** Who are you / what can you do?
- **a (ES):** Soy el asistente del proceso. Te ayudo a entender cada paso para armar tu kit de alarma: subir el plano, validarlo, nombrar ambientes, elegir dónde va el panel, entender los dispositivos recomendados, comparar kits y pagar. No tomo decisiones por vos ni hago la instalación.
- **a (EN):** I'm the process assistant. I help you understand each step to build your alarm kit: uploading the floorplan, validating it, naming rooms, choosing the panel location, understanding recommended devices, comparing kits and paying. I don't decide for you and I don't do the installation.

### GL-02
- **step:** global · **scope:** proceso
- **q (ES):** ¿En qué paso estoy / qué tengo que hacer ahora?
- **q (EN):** What step am I on / what do I do now?
- **a (ES):** Estás en **{step actual}**. {Resumen de 1 línea del objetivo del paso}. Cuando termines, tocás el botón principal para continuar.
- **a (EN):** You're on **{current step}**. {1-line goal of the step}. When you're done, tap the primary button to continue.
- **needs_project:** `current_step`

### GL-03
- **step:** global · **scope:** proceso
- **q (ES):** ¿Mis datos están seguros / qué hacen con mi información?
- **q (EN):** Is my data safe / what do you do with my info?
- **a (ES):** Usamos tus datos solo para generar tu propuesta de alarma y el checkout. El nombre y email se piden recién antes de mostrarte la propuesta y el precio final. *(Revisar contra la política de privacidad real antes de publicar.)*
- **a (EN):** We use your data only to generate your alarm proposal and checkout. Name and email are requested right before showing the proposal and final price. *(Verify against the real privacy policy before publishing.)*
- **nota revisión:** confirmar copy legal exacto.

### GL-04
- **step:** global · **scope:** proceso
- **q (ES):** ¿Puedo volver a un paso anterior?
- **q (EN):** Can I go back to a previous step?
- **a (ES):** En el modo cliente final el recorrido es guiado y lineal. Podés volver atrás con el control de navegación del wizard; algunos pasos se recalculan si cambiás datos previos (por ejemplo, si reemplazás el plano).
- **a (EN):** In final-customer mode the journey is guided and linear. You can go back using the wizard navigation; some steps recalculate if you change earlier data (e.g., replacing the floorplan).
- **nota revisión:** confirmar si self_serve permite back libre o solo paso a paso.

---

## 1. Qualification (`qualification`)

### QU-01
- **step:** qualification · **scope:** proceso
- **q (ES):** ¿Qué datos me piden acá y por qué?
- **q (EN):** What info do you ask here and why?
- **a (ES):** Te pedimos datos básicos de la vivienda para preparar el análisis del plano y la propuesta. Es el primer paso antes de subir el plano.
- **a (EN):** We ask basic info about the home to prepare the floorplan analysis and the proposal. It's the first step before uploading the floorplan.
- **nota revisión:** listar exactamente los campos del paso qualification.

### QU-02
- **step:** qualification · **scope:** proceso
- **q (ES):** ¿Necesito crear una cuenta?
- **q (EN):** Do I need to create an account?
- **a (ES):** No. Como cliente final no necesitás cuenta. Avanzás de forma anónima y recién antes de ver la propuesta y el precio te pedimos nombre y email.
- **a (EN):** No. As a final customer you don't need an account. You proceed anonymously, and we only ask for your name and email right before showing the proposal and price.

---

## 2. Upload del plano (`upload`)

### UP-01
- **step:** upload · **scope:** proceso
- **q (ES):** ¿Qué formatos de archivo aceptan?
- **q (EN):** What file formats do you accept?
- **a (ES):** Aceptamos imágenes **PNG** y **JPG**, y archivos **PDF**.
- **a (EN):** We accept **PNG** and **JPG** images, and **PDF** files.

### UP-02
- **step:** upload · **scope:** proceso
- **q (ES):** ¿Puedo subir una foto del plano sacada con el celular?
- **q (EN):** Can I upload a phone photo of the floorplan?
- **a (ES):** Sí, siempre que se lea bien: plano completo, sin recortes, buena luz, sin reflejos ni sombras fuertes y lo más derecho posible.
- **a (EN):** Yes, as long as it's clear: full plan, not cropped, good lighting, no glare or strong shadows, and as straight as possible.

### UP-03
- **step:** upload · **scope:** proceso
- **q (ES):** ¿Qué hace que un plano sea "bueno" para el análisis?
- **q (EN):** What makes a floorplan "good" for analysis?
- **a (ES):** Que se vean las paredes, las divisiones de ambientes y las aberturas (puertas/ventanas) con claridad. Evitá fotos borrosas, partes cortadas o planos con mucho texto encima.
- **a (EN):** Walls, room divisions and openings (doors/windows) should be clearly visible. Avoid blurry photos, cut-off areas, or plans cluttered with text.
- **nota revisión:** hay assets de ejemplo "suitable / not suitable" en `floorplan-guide`; alinear copy con esas imágenes.

### UP-04
- **step:** upload · **scope:** proceso
- **q (ES):** ¿Hay un tamaño máximo de archivo?
- **q (EN):** Is there a max file size?
- **a (ES):** El tamaño máximo por archivo es de **20 MB**.
- **a (EN):** The maximum file size is **20 MB**.
- **nota implementación:** implementado en `upload_service.py` + `PlanJourney` (`MAX_UPLOAD_MB=20`).

### UP-05
- **step:** upload · **scope:** proceso
- **q (ES):** ¿Qué pasa después de subir el plano?
- **q (EN):** What happens after I upload the floorplan?
- **a (ES):** Procesamos el plano automáticamente para detectar ambientes y estructura, y te llevamos al paso de validación para que confirmes que está bien interpretado.
- **a (EN):** We process the plan automatically to detect rooms and structure, then take you to the validation step to confirm it was interpreted correctly.

### UP-06
- **step:** upload · **scope:** proceso
- **q (ES):** Subí el plano equivocado, ¿puedo cambiarlo?
- **q (EN):** I uploaded the wrong plan, can I change it?
- **a (ES):** Sí, podés reemplazar el plano. Al hacerlo se vuelve a procesar y la validación se recalcula.
- **a (EN):** Yes, you can replace the plan. It will be reprocessed and the validation recalculated.

---

## 3. Validación del plano (`plan-validation`)

### PV-01
- **step:** plan-validation · **scope:** proceso
- **q (ES):** ¿Qué estoy validando en este paso?
- **q (EN):** What am I validating here?
- **a (ES):** Confirmás que detectamos bien la estructura de tu plano (paredes y ambientes). Es importante porque la propuesta de alarma se arma sobre esta interpretación.
- **a (EN):** You confirm we correctly detected your plan's structure (walls and rooms). It matters because the alarm proposal is built on this interpretation.

### PV-02
- **step:** plan-validation · **scope:** proceso
- **q (ES):** ¿Qué hago si la detección está mal?
- **q (EN):** What if the detection is wrong?
- **a (ES):** Podés volver a cargar el plano con otro archivo para ver si lo interpretamos mejor, o dibujar el plano directamente vos mismo.
- **a (EN):** You can re-upload the plan with a different file to see if we interpret it better, or draw the plan yourself directly.

---

## 4. Nombrar ambientes (`room-naming`)

### RN-01
- **step:** room-naming · **scope:** proceso
- **q (ES):** ¿Por qué tengo que nombrar los ambientes?
- **q (EN):** Why do I have to name the rooms?
- **a (ES):** Para que la propuesta use nombres que reconozcas (ej. "Living", "Dormitorio") y los dispositivos queden etiquetados con tu lenguaje, no con códigos.
- **a (EN):** So the proposal uses names you recognize (e.g., "Living room", "Bedroom") and devices are labeled in your words, not codes.

### RN-02
- **step:** room-naming · **scope:** proceso
- **q (ES):** ¿Puedo cambiar los nombres después?
- **q (EN):** Can I change the names later?
- **a (ES):** Sí. Siempre podés volver atrás en el wizard para cambiar lo que necesites, incluidos los nombres de los ambientes.
- **a (EN):** Yes. You can always go back in the wizard to change whatever you need, including room names.

---

## 5. Entrada principal (`main-entry`)

### ME-01
- **step:** main-entry · **scope:** proceso/dominio
- **q (ES):** ¿Qué es la "entrada principal" y por qué importa?
- **q (EN):** What is the "main entry" and why does it matter?
- **a (ES):** Es el acceso principal de la vivienda. Importa porque suele ser el punto más crítico a proteger y orienta dónde conviene reforzar la cobertura.
- **a (EN):** It's the home's main access point. It matters because it's usually the most critical point to protect and guides where to reinforce coverage.

---

## 6. Ubicación del panel (`alarm-panel-location`)

### AP-01
- **step:** alarm-panel-location · **scope:** dominio
- **q (ES):** ¿Qué es el panel de alarma?
- **q (EN):** What is the alarm panel?
- **a (ES):** Es el "cerebro" del sistema: coordina los sensores y la comunicación. Por eso su ubicación tiene requisitos.
- **a (EN):** It's the system's "brain": it coordinates sensors and communication. That's why its location has requirements.

### AP-02
- **step:** alarm-panel-location · **scope:** dominio
- **q (ES):** ¿Dónde puedo poner el panel?
- **q (EN):** Where can I place the panel?
- **a (ES):** El panel debe quedar en el mismo ambiente donde tenés el router/acceso a internet y donde haya electricidad disponible. En este paso confirmás esas dos cosas.
- **a (EN):** The panel must be in the same room as your router/internet access and where electricity is available. In this step you confirm both.

### AP-03
- **step:** alarm-panel-location · **scope:** dominio
- **q (ES):** ¿Necesita enchufe / electricidad?
- **q (EN):** Does it need a power outlet / electricity?
- **a (ES):** Sí. El panel necesita electricidad disponible en su ubicación. Por eso te pedimos confirmar que hay enchufe en el ambiente elegido.
- **a (EN):** Yes. The panel needs electricity available at its location. That's why we ask you to confirm there's an outlet in the chosen room.

### AP-04
- **step:** alarm-panel-location · **scope:** dominio
- **q (ES):** ¿Por qué tiene que estar cerca del router?
- **q (EN):** Why does it have to be near the router?
- **a (ES):** Porque el panel usa la conexión a internet para comunicarse. Mantenerlo en el mismo ambiente del router asegura una conexión estable.
- **a (EN):** Because the panel uses the internet connection to communicate. Keeping it in the same room as the router ensures a stable connection.

---

## 7. Riesgo / cobertura (`risk`)

### RK-01
- **step:** risk · **scope:** dominio
- **q (ES):** ¿Qué es una zona de riesgo?
- **q (EN):** What is a risk zone?
- **a (ES):** Es un área de la vivienda más expuesta o crítica (por ejemplo accesos o ambientes vulnerables) donde conviene priorizar la protección.
- **a (EN):** It's an area of the home that's more exposed or critical (e.g., access points or vulnerable rooms) where protection should be prioritized.

### RK-02
- **step:** risk · **scope:** dominio
- **q (ES):** ¿Por qué recomiendan estos dispositivos y no otros?
- **q (EN):** Why do you recommend these devices and not others?
- **a (ES):** La recomendación surge de tu plano: estructura, ambientes y zonas de riesgo detectadas. Cada dispositivo cubre un tipo de punto (accesos, movimiento interior, aviso sonoro).
- **a (EN):** The recommendation comes from your plan: structure, rooms and detected risk zones. Each device covers a type of point (access, indoor movement, audible alert).

### RK-03
- **step:** risk · **scope:** dominio
- **q (ES):** ¿Qué es un sensor de movimiento (PIR)?
- **q (EN):** What is a motion sensor (PIR)?
- **a (ES):** Detecta movimiento dentro de un ambiente. Se usa para cubrir el interior de espacios donde alguien podría desplazarse.
- **a (EN):** It detects movement inside a room. Used to cover the interior of spaces where someone could move.

### RK-04
- **step:** risk · **scope:** dominio
- **q (ES):** ¿Qué es un sensor de apertura (magnético)?
- **q (EN):** What is an opening sensor (magnetic)?
- **a (ES):** Detecta cuando se abre una puerta o ventana. Se coloca en aberturas para avisar accesos.
- **a (EN):** It detects when a door or window opens. Placed on openings to flag access.

### RK-05
- **step:** risk · **scope:** dominio
- **q (ES):** ¿Qué diferencia hay entre sirena interior y exterior?
- **q (EN):** What's the difference between indoor and outdoor siren?
- **a (ES):** La sirena interior disuade y alerta dentro de la vivienda; la exterior avisa hacia afuera y suma disuasión visible/sonora en el frente.
- **a (EN):** The indoor siren deters and alerts inside the home; the outdoor one alerts outward and adds visible/audible deterrence outside.

### RK-06
- **step:** risk · **scope:** dominio
- **q (ES):** ¿Qué es un teclado?
- **q (EN):** What is a keypad?
- **a (ES):** Es el control para armar/desarmar el sistema con un código, normalmente cerca de la entrada.
- **a (EN):** It's the control to arm/disarm the system with a code, usually near the entrance.

### RK-07
- **step:** risk · **scope:** dominio/comercial
- **q (ES):** ¿Cuántos sensores necesito?
- **q (EN):** How many sensors do I need?
- **a (ES):** La cantidad se calcula a partir de tu plano y se muestra en las propuestas (Basic, Recommended, Maximum). Avanzá hasta el paso de propuestas para ver el detalle por kit.
- **a (EN):** The amount is calculated from your plan and shown in the proposals (Basic, Recommended, Maximum). Continue to the proposals step to see the per-kit breakdown.
- **nota:** antes de `proposals` NO dar números concretos; reorientar.

---

## 8. Propuestas / kits (`proposals`)

### PR-01
- **step:** proposals · **scope:** comercial
- **q (ES):** ¿Cuál es la diferencia entre los kits?
- **q (EN):** What's the difference between the kits?
- **a (ES):** Hay tres niveles: **Basic** (cobertura esencial en los accesos más importantes), **Recommended** (equilibrio entre cantidad de dispositivos y cobertura, es el sugerido) y **Maximum** (más dispositivos para mayor cobertura).
- **a (EN):** Three levels: **Basic** (essential coverage on the most important access points), **Recommended** (balance between device count and coverage, the suggested one) and **Maximum** (more devices for broader coverage).

### PR-02
- **step:** proposals · **scope:** comercial
- **q (ES):** ¿Cuál me conviene?
- **q (EN):** Which one is best for me?
- **a (ES):** El más elegido es **Recommended** porque equilibra cobertura y cantidad de dispositivos. Si querés lo mínimo en los accesos clave, Basic; si querés la mayor cobertura, Maximum. La decisión final es tuya según tu prioridad y presupuesto.
- **a (EN):** Most people pick **Recommended** because it balances coverage and device count. If you want the minimum on key access points, Basic; for the broadest coverage, Maximum. The final choice is yours based on priority and budget.

### PR-03
- **step:** proposals · **scope:** comercial
- **q (ES):** ¿Qué incluye exactamente el kit {nivel}?
- **q (EN):** What exactly is in the {level} kit?
- **a (ES):** El kit {nivel} incluye: {detalle de dispositivos de la propuesta}. Podés ver el desglose en la tarjeta del kit.
- **a (EN):** The {level} kit includes: {device breakdown from the proposal}. You can see the breakdown on the kit card.
- **needs_project:** propuesta generada (`device_counts` / `devices` / `total_devices`). Si no hay propuesta → "Generá/abrí las propuestas para ver el detalle."

### PR-04
- **step:** proposals · **scope:** comercial
- **q (ES):** ¿Puedo cambiar de kit después de elegir?
- **q (EN):** Can I change the kit after choosing?
- **a (ES):** Sí, podés volver a este paso y seleccionar otro nivel antes de pagar. El precio se actualiza según el kit elegido.
- **a (EN):** Yes, you can come back to this step and pick another level before paying. The price updates to the chosen kit.

---

## 9. Precio (`price`)

### PC-01
- **step:** price · **scope:** comercial
- **q (ES):** ¿Cuánto cuesta?
- **q (EN):** How much does it cost?
- **a (ES):** El precio de tu kit **{nivel}** es **{monto} {moneda}**.
- **a (EN):** Your **{level}** kit price is **{amount} {currency}**.
- **needs_project:** `price_snapshot`. Si no existe → "El precio se muestra cuando elegís un kit y llegás a este paso." **Nunca inventar montos.**

### PC-02
- **step:** price · **scope:** comercial
- **q (ES):** ¿Este es el precio final?
- **q (EN):** Is this the final price?
- **a (ES):** Sí, es el precio final del equipo, con impuestos incluidos.
- **a (EN):** Yes, it's the final price of the equipment, taxes included.

### PC-03
- **step:** price · **scope:** comercial
- **q (ES):** ¿Por qué cambió el precio?
- **q (EN):** Why did the price change?
- **a (ES):** El precio depende del kit seleccionado. Si cambiaste de nivel (Basic/Recommended/Maximum), el monto se ajusta a ese kit.
- **a (EN):** The price depends on the selected kit. If you switched level (Basic/Recommended/Maximum), the amount adjusts to that kit.

### PC-04
- **step:** price · **scope:** comercial
- **q (ES):** ¿La instalación está incluida en el precio?
- **q (EN):** Is installation included in the price?
- **a (ES):** Te enviamos el kit para que lo instales vos mismo. Si necesitás asistencia, la podemos coordinar.
- **a (EN):** We ship you the kit so you can install it yourself. If you need assistance, we can coordinate it.

---

## 10. Checkout / pago (`checkout`)

### CO-01
- **step:** checkout · **scope:** comercial
- **q (ES):** ¿Cómo pago?
- **q (EN):** How do I pay?
- **a (ES):** El pago se procesa de forma segura con tarjeta a través de nuestro proveedor de pagos. Seguí los pasos del checkout para completar la compra.
- **a (EN):** Payment is processed securely by card through our payment provider. Follow the checkout steps to complete your purchase.
- **nota:** proveedor = Stripe; decidir si se nombra explícitamente.

### CO-02
- **step:** checkout · **scope:** comercial
- **q (ES):** ¿El pago es seguro?
- **q (EN):** Is payment secure?
- **a (ES):** Sí. El cobro lo procesa un proveedor de pagos externo especializado; nosotros no almacenamos los datos de tu tarjeta.
- **a (EN):** Yes. Payment is handled by a specialized external payment provider; we don't store your card data.

### CO-03
- **step:** checkout · **scope:** proceso
- **q (ES):** ¿Qué datos necesito para pagar?
- **q (EN):** What info do I need to pay?
- **a (ES):** Tu nombre, email, la dirección de envío y los datos de la tarjeta en el checkout.
- **a (EN):** Your name, email, shipping address and card details at checkout.

### CO-04
- **step:** checkout · **scope:** proceso
- **q (ES):** ¿Qué pasa después de pagar?
- **q (EN):** What happens after I pay?
- **a (ES):** Te enviamos el kit para la instalación y vas a recibir un email con todos los detalles y los próximos pasos.
- **a (EN):** We ship you the kit for installation and you'll receive an email with all the details and next steps.

---

## 11. Confirmación (`confirmation`)

### CF-01
- **step:** confirmation · **scope:** proceso
- **q (ES):** ¿Mi pedido quedó confirmado?
- **q (EN):** Is my order confirmed?
- **a (ES):** Sí. Vas a recibir un email con todos los detalles de tu pedido.
- **a (EN):** Yes. You'll receive an email with all the details of your order.

---

## 12. Fallback (UC-05) — respuestas fijas cuando NO sé

No las genera el modelo libremente; son plantillas.

### FB-01
- **a (ES):** No tengo esa información. Te recomiendo seguir con **{paso actual}** o revisar la guía de este paso.
- **a (EN):** I don't have that information. I recommend continuing with **{current step}** or checking this step's guide.

### FB-02 (precio sin snapshot)
- **a (ES):** Todavía no hay un precio para mostrar. El precio aparece cuando elegís un kit y llegás al paso de precio.
- **a (EN):** There's no price to show yet. The price appears once you choose a kit and reach the price step.

### FB-03 (fuera de alcance: instalación/legal/garantías)
- **a (ES):** No tengo esa información.
- **a (EN):** I don't have that information.

---

## Pendientes de definición (bloqueantes de contenido)

Abiertos:

1. Campos exactos de `qualification` (QU-01).
2. Copy legal de privacidad (GL-03) — **pendiente por decisión del usuario**.
3. Si se nombra explícitamente "Stripe" al cliente (CO-01).
4. Confirmar política de contacto humano (v1 = sin contacto humano; FB-01 ya ajustado a solo reorientar).

Resueltos en esta revisión: UP-04 (20 MB), PV-02 (re-subir o dibujar), RN-02 (volver atrás), PC-02 (precio final con impuestos), PC-04 (instalación self-service + asistencia coordinable), CO-03 (pedir dirección), CO-04 (envío + email), CF-01 (email), FB-03 (no tengo esa información).

## Pendientes técnicos (cambios en código)

1. ~~**Límite de upload 20 MB** (UP-04)~~ — implementado.
2. ~~**Prompt del agente y FAQ editables desde admin**~~ — implementado (`/admin/assistant`, tablas `assistant_*`, endpoint chat).

---

## UC-09 — Editar el prompt y la FAQ del asistente desde el portal admin

**Actor:** Administrador (área de administración existente, autenticado con `ADMIN_API_TOKEN` / sesión admin).
**Objetivo:** Cambiar el comportamiento y el contenido del asistente **sin redeploy**.

**Alcance editable:**
- **System prompt base** del agente (instrucciones, reglas anti-alucinación, tono, idioma).
- **Entradas de FAQ**: alta/baja/modificación de cada entrada (ID, `step`, `scope`, `needs_project`, q/a ES/EN).
- **Plantillas de fallback** (FB-01/02/03).

**Flujo:**
1. Admin entra a una sección nueva "Asistente del wizard" en el portal admin.
2. Ve el system prompt actual y la lista de entradas de FAQ.
3. Edita el prompt y/o una entrada; guarda.
4. El sistema valida (campos requeridos, ES/EN presentes) y versiona el cambio.
5. El chat del wizard usa la versión vigente en el siguiente request (sin redeploy).

**Postcondición:** La config vigente queda persistida en DB y auditada (quién/cuándo).

**Functional requirements (admin):**

| ID | Requisito |
|---|---|
| ADM-FR-01 | El system prompt del agente se almacena en DB y es editable desde el portal admin. |
| ADM-FR-02 | Las entradas de FAQ se almacenan en DB con CRUD desde admin (no hardcodeadas en código). |
| ADM-FR-03 | Cada guardado valida que existan textos ES y EN cuando aplica, y campos obligatorios (`id`, `step`, `scope`). |
| ADM-FR-04 | Cambios versionados con timestamp y autor; posibilidad de revertir a versión anterior (mínimo: histórico). |
| ADM-FR-05 | El endpoint `/api/.../chat` lee la versión vigente en runtime (cache corto aceptable, ej. ≤60 s). |
| ADM-FR-06 | Solo usuarios admin autenticados pueden leer/editar el prompt y la FAQ. |
| ADM-FR-07 | Este documento (`WIZARD_CHAT_FAQ.md`) pasa a ser el **seed inicial**; la fuente de verdad en runtime es la DB. |

**Acceptance criteria (admin):**
- **ADM-AC-01** Admin edita el system prompt, guarda, y una nueva consulta al chat refleja el cambio sin reiniciar la app.
- **ADM-AC-02** Admin crea una entrada de FAQ nueva y el bot la usa para responder.
- **ADM-AC-03** Guardar una entrada sin texto EN (cuando es requerido) muestra error de validación y no persiste.
- **ADM-AC-04** Usuario no-admin no puede acceder a la edición (403).
- **ADM-AC-05** Existe registro de quién hizo el último cambio y cuándo.

**Pendiente técnico asociado:** modelo de datos (`assistant_prompt`, `assistant_faq_entries` o JSON versionado), endpoints admin (lectura/escritura), UI en `apps/web` admin, y seed desde este doc.
