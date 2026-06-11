# Marketing B2B Agent Team Plan

## Estado de esta iteracion

Objetivo: empezar a delinear un equipo de marketing para generar contenido B2B para floorplan2/ACALA, usando como base el video de HubSpot, la guia de agentes de IA y el estado real del producto.

Fuentes revisadas:

- Video de HubSpot Espanol: "Convierte la IA en tu agencia de marketing para crear contenido (6 pasos + guia de agentes de IA)".
- Transcripcion/sintesis del video publicada por LilysAI.
- PDF local: `C:\Users\leand\Downloads\Guia Agentes de IA - HubSpot .pdf`.
- Repo: `README.md`, `docs/overview.md`, `docs/professional_product_rebuild_01d92c9f.plan.md`, `docs/PILOT_LAUNCH_CHECKLIST.md`, `apps/web/src/components/journey/LandingPage.tsx`.

## Lectura del producto

El producto actual convierte un plano en un flujo de diagnostico y propuesta:

1. El usuario carga un floorplan.
2. El sistema detecta estructura, rooms, puertas/ventanas y zonas de riesgo.
3. El usuario revisa/corrige puntos clave.
4. El sistema genera propuestas de proteccion y device placement.
5. El flujo profesional apunta a kit, precio final, checkout, confirmacion y handoff operativo.

Aunque la documentacion actual tiene una narrativa self-serve para homeowners, el enfoque B2B pedido cambia el marco comercial: no vender "proteccion para tu casa", sino una herramienta para que empresas de seguridad, instaladores, distribuidores o equipos comerciales coticen y expliquen propuestas mas rapido, con mayor consistencia y mejor conversion.

## Principios extraidos del video

El proceso de contenido recomendado no empieza pidiendole a la IA que invente posts. Empieza por capturar ideas reales de fundadores, lideres y expertos del negocio.

Workflow base:

1. Obtener ideas autenticas de fundadores, ventas, operaciones e instaladores.
2. Extraer aprendizajes e insights reutilizables.
3. Revisar exactitud y agregar contexto tecnico/comercial.
4. Generar piezas una idea por vez, eligiendo el canal correcto.
5. Editar con criterio humano: claridad, click, relevancia, no frases genericas.
6. Verificar tono, estilo y consistencia de marca.

Practica clave: construir una biblioteca de prompts y de contexto, separada por tipo de pieza, audiencia y objetivo.

## Principios extraidos del PDF de HubSpot

Un agente de IA no debe ser solo un asistente que responde prompts. Debe tener:

- Rol y objetivo claros.
- Alcance definido: que hace y que no hace.
- Base de conocimiento: producto, ICP, casos, objeciones, tono, referencias.
- Herramientas o inputs concretos: docs, CRM, entrevistas, metricas, repositorio.
- Memoria/proceso: aprender de piezas aprobadas y rechazadas.
- Control humano: revision, criterios de escalamiento y limites.
- Medicion simple: tiempo ahorrado, calidad, conversion, engagement o reuniones generadas.

El PDF recomienda empezar pequeno: un agente que hace una cosa bien antes que muchos agentes mediocres.

## Equipo de marketing propuesto

### 1. Estratega de posicionamiento B2B

Responsabilidad: definir ICP, promesa, categoria, mensajes y objeciones.

Primer foco: decidir si el primer ICP es empresa instaladora de alarmas, distribuidor, monitoreo, integrador de seguridad o fabricante/canal.

### 2. Investigador de mercado y voz del cliente

Responsabilidad: convertir entrevistas, demos, feedback de ventas y problemas reales en insights.

Output: banco de dolores, frases reales, objeciones, comparativas y temas de autoridad.

### 3. Editor tecnico-comercial

Responsabilidad: asegurar que cada pieza prometa solo lo que el producto puede cumplir.

Output: claims permitidos, claims prohibidos, glosario y respuestas a objeciones.

### 4. Content strategist

Responsabilidad: transformar insights en pilares, series y calendario editorial.

Canales iniciales sugeridos: LinkedIn, YouTube Shorts/Reels, newsletter B2B, blog SEO, piezas para ventas.

### 5. Copywriter social B2B

Responsabilidad: crear posts, carousels, guiones cortos y hooks orientados a decisores.

Regla: una pieza = una idea fuerte, no una lista de features.

### 6. Demand generation / paid media

Responsabilidad: convertir mejores piezas organicas en campanas de lead gen y retargeting.

No iniciar paid hasta tener 5-10 mensajes organicos validados o feedback directo de ventas.

### 7. Analista de performance

Responsabilidad: medir aprendizaje, no solo likes.

KPIs iniciales: reuniones pedidas, comentarios de decisores, saves, clicks a demo, respuestas a outreach, temas que generan conversacion.

## Pilares editoriales iniciales

1. Velocidad comercial: de plano a propuesta en minutos, no dias.
2. Consistencia de cotizacion: menos dependencia del criterio manual de cada vendedor.
3. Explicacion visual del riesgo: vender con evidencia sobre el plano, no con una lista de sensores.
4. Productividad del equipo tecnico/comercial: liberar tiempo de instaladores y preventa.
5. Profesionalizacion del canal de seguridad: propuestas mas claras, seguimiento y checkout.
6. IA aplicada con control humano: automatizacion revisable, no caja negra.

## Riesgos de comunicacion

- No posicionarlo como "IA magica que reemplaza expertos".
- No prometer CRM integration si el piloto explicitamente dice que no hay CRM integration.
- No prometer instalacion incluida si el checkout actual se define como hardware kit only.
- No hablar de matriz, Roboflow o pipeline en piezas comerciales.
- No mezclar audiencia homeowner con audiencia B2B en el mismo mensaje.

## Primer sprint sugerido

Meta: definir el mensaje base y producir el primer lote pequeno de contenido.

Entregables:

1. ICP v1 y buying committee.
2. Propuesta de valor en una frase.
3. 4 pilares editoriales priorizados.
4. 10 ideas autenticas extraidas de fundador/producto/ventas.
5. 6 posts LinkedIn.
6. 2 guiones de video corto.
7. 1 pieza tipo carousel.
8. Scorecard de revision.

## Decisiones pendientes para la siguiente iteracion

1. ICP principal: instaladores, empresas de monitoreo, distribuidores, fabricantes/canal, o integradores?
2. Mercado/idioma: Argentina/LatAm en espanol, mercado US en ingles, o ambos?
3. CTA principal: pedir demo, agendar llamada, unirse a piloto, descargar ejemplo, o probar el producto?
4. Voz de marca: consultiva y sobria, challenger/provocadora, o tecnica-premium?
5. Nivel de madurez del producto a comunicar: piloto cerrado, beta comercial, o listo para ventas?
