import type { EntryContext } from "@/lib/api";
import type { JourneyStep } from "@/lib/flow";

export type VisualGuidanceLocale = "en" | "es";
export type VisualGuidanceAssetKind =
  | "in_product_animation"
  | "gif_loop"
  | "static_fallback"
  | "svg_motion";
export type VisualGuidanceOpenedFrom =
  | "inline_card"
  | "drawer"
  | "error_callout"
  | "auto_modal"
  | "manual_modal";
export type VisualGuidanceAnimationId = "upload_quality_compare";

type VisualGuidanceBaseAsset = {
  kind: VisualGuidanceAssetKind;
  posterSrc: string;
  posterFileSizeBytes: number;
};

export type VisualGuidanceAnimationAsset = VisualGuidanceBaseAsset & {
  kind: "in_product_animation";
  animationId: VisualGuidanceAnimationId;
  estimatedChunkBytesGzip: number;
};

export type VisualGuidanceGifAsset = VisualGuidanceBaseAsset & {
  kind: "gif_loop";
  gifSrc: string;
  gifFileSizeBytes: number;
};

export type VisualGuidanceStaticAsset = VisualGuidanceBaseAsset & {
  kind: "static_fallback";
};

export type VisualGuidanceSvgAsset = VisualGuidanceBaseAsset & {
  kind: "svg_motion";
  svgSrc: string;
  svgFileSizeBytes: number;
};

export type VisualGuidanceAsset =
  | VisualGuidanceAnimationAsset
  | VisualGuidanceGifAsset
  | VisualGuidanceStaticAsset
  | VisualGuidanceSvgAsset;

export type VisualGuidanceCopy = {
  title: string;
  purpose: string;
  caption: string;
  summary: string;
  posterAlt: string;
  openLabel: string;
  closeLabel: string;
  playLabel: string;
  pauseLabel: string;
  replayLabel: string;
  loadingLabel: string;
  loadFailedLabel: string;
  reducedMotionLabel: string;
  drawerLabel: string;
};

export type VisualGuidanceItem = {
  assetId: string;
  step: JourneyStep;
  entryContext: EntryContext;
  locale: VisualGuidanceLocale;
  placement: "inline_card" | "drawer" | "modal";
  asset: VisualGuidanceAsset;
  copy: VisualGuidanceCopy;
};

type MotionCopy = Pick<
  VisualGuidanceCopy,
  "title" | "purpose" | "caption" | "summary" | "posterAlt"
>;

type MotionGuidanceDefinition = {
  assetId: string;
  step: JourneyStep;
  fileName: string;
  fileSizeBytes: number;
  copy: Record<VisualGuidanceLocale, MotionCopy>;
};

const motionControlCopy: Record<
  VisualGuidanceLocale,
  Pick<
    VisualGuidanceCopy,
    | "openLabel"
    | "closeLabel"
    | "playLabel"
    | "pauseLabel"
    | "replayLabel"
    | "loadingLabel"
    | "loadFailedLabel"
    | "reducedMotionLabel"
    | "drawerLabel"
  >
> = {
  en: {
    openLabel: "View example",
    closeLabel: "Close example",
    playLabel: "Play example",
    pauseLabel: "Pause example",
    replayLabel: "Replay example",
    loadingLabel: "Loading visual example...",
    loadFailedLabel: "The animated example could not load. The written guidance remains available.",
    reducedMotionLabel: "Static example shown because reduced motion is enabled.",
    drawerLabel: "Open visual help",
  },
  es: {
    openLabel: "Ver ejemplo",
    closeLabel: "Cerrar ejemplo",
    playLabel: "Reproducir ejemplo",
    pauseLabel: "Pausar ejemplo",
    replayLabel: "Repetir ejemplo",
    loadingLabel: "Cargando ejemplo visual...",
    loadFailedLabel: "No se pudo cargar el ejemplo animado. La guia escrita sigue disponible.",
    reducedMotionLabel: "Se muestra el ejemplo estatico porque esta activada la reduccion de movimiento.",
    drawerLabel: "Abrir ayuda visual",
  },
};

const motionGuidanceDefinitions: MotionGuidanceDefinition[] = [
  {
    assetId: "qualification-home-basic",
    step: "qualification",
    fileName: "home-basic-v4.svg",
    fileSizeBytes: 9658,
    copy: {
      en: {
        title: "Start with the home basics",
        purpose: "Shows how the first answers frame the plan analysis.",
        caption: "A few home details become the context for the floorplan and kit recommendation.",
        summary:
          "The example connects home type, occupancy, objective, and area to the next steps in the wizard.",
        posterAlt: "Animated overview of home basics feeding into a floorplan and alarm plan.",
      },
      es: {
        title: "Empeza con los datos de la casa",
        purpose: "Muestra como las primeras respuestas ordenan el analisis del plano.",
        caption: "Unos datos simples dan contexto al plano y a la recomendacion del kit.",
        summary:
          "El ejemplo conecta tipo de vivienda, uso, objetivo y zona con los siguientes pasos del wizard.",
        posterAlt: "Resumen animado de datos de vivienda conectados con un plano y un plan de alarma.",
      },
    },
  },
  {
    assetId: "upload-floor-plan",
    step: "upload",
    fileName: "floor-plan-v1.svg",
    fileSizeBytes: 9667,
    copy: {
      en: {
        title: "Add a clear floorplan",
        purpose: "Shows what the system needs before automatic detection starts.",
        caption: "Use a complete top-down plan, whether you upload a file or draw from scratch.",
        summary:
          "The example focuses on readable walls, rooms, doors, and windows so the detection step has enough structure.",
        posterAlt: "Animated floorplan example with walls, rooms, doors, and windows highlighted.",
      },
      es: {
        title: "Agrega un plano claro",
        purpose: "Muestra que necesita el sistema antes de iniciar la deteccion automatica.",
        caption: "Usa un plano completo visto desde arriba, subas un archivo o dibujes desde cero.",
        summary:
          "El ejemplo marca paredes, ambientes, puertas y ventanas legibles para que la deteccion tenga estructura.",
        posterAlt: "Ejemplo animado de plano con paredes, ambientes, puertas y ventanas destacadas.",
      },
    },
  },
  {
    assetId: "plan-validation-check",
    step: "plan-validation",
    fileName: "plan-check-v1.svg",
    fileSizeBytes: 11908,
    copy: {
      en: {
        title: "Check the detected plan",
        purpose: "Shows the kind of corrections to review before continuing.",
        caption: "Confirm walls, openings, and indoor areas while the plan is still easy to fix.",
        summary:
          "The example highlights that this step is for validating the detected structure, not choosing devices yet.",
        posterAlt: "Animated plan validation example with detected structure checks.",
      },
      es: {
        title: "Revisa el plano detectado",
        purpose: "Muestra que correcciones conviene revisar antes de continuar.",
        caption: "Confirma paredes, aberturas y zonas interiores mientras el plano aun es facil de ajustar.",
        summary:
          "El ejemplo muestra que este paso valida la estructura detectada, antes de elegir dispositivos.",
        posterAlt: "Ejemplo animado de validacion de plano con chequeos de estructura detectada.",
      },
    },
  },
  {
    assetId: "room-naming-basics",
    step: "room-naming",
    fileName: "room-names-v1.svg",
    fileSizeBytes: 11497,
    copy: {
      en: {
        title: "Name the rooms",
        purpose: "Shows why room names make the recommendation easier to read.",
        caption: "Use simple, unique names for the spaces that matter in the protection plan.",
        summary:
          "The example turns detected areas into recognizable rooms so the final kit can be reviewed room by room.",
        posterAlt: "Animated room naming example with detected areas labeled as rooms.",
      },
      es: {
        title: "Nombra los ambientes",
        purpose: "Muestra por que los nombres hacen mas facil leer la recomendacion.",
        caption: "Usa nombres simples y unicos para los espacios importantes del plan de proteccion.",
        summary:
          "El ejemplo convierte areas detectadas en ambientes reconocibles para revisar el kit por ambiente.",
        posterAlt: "Ejemplo animado de nombres de ambientes sobre areas detectadas.",
      },
    },
  },
  {
    assetId: "main-entry-door",
    step: "main-entry",
    fileName: "main-door-v1.svg",
    fileSizeBytes: 10778,
    copy: {
      en: {
        title: "Mark the main door",
        purpose: "Shows how the usual entrance anchors the alarm plan.",
        caption: "Choose the door people normally use to enter the home.",
        summary:
          "The example points to the main entry so keypad and access recommendations can be placed in context.",
        posterAlt: "Animated main door example showing the primary entrance on a floorplan.",
      },
      es: {
        title: "Marca la puerta principal",
        purpose: "Muestra como la entrada habitual ordena el plan de alarma.",
        caption: "Elegi la puerta que normalmente se usa para entrar a la casa.",
        summary:
          "El ejemplo ubica la entrada principal para contextualizar teclado y proteccion de accesos.",
        posterAlt: "Ejemplo animado de puerta principal marcada sobre un plano.",
      },
    },
  },
  {
    assetId: "alarm-panel-location",
    step: "alarm-panel-location",
    fileName: "control-panel-v1.svg",
    fileSizeBytes: 10524,
    copy: {
      en: {
        title: "Place the alarm panel",
        purpose: "Shows the installation constraints for the control panel.",
        caption: "Prefer an interior spot near power and connectivity.",
        summary:
          "The example frames the panel as a practical installation point, not just a visual marker on the plan.",
        posterAlt: "Animated alarm control panel example placed inside a floorplan.",
      },
      es: {
        title: "Ubica el panel de alarma",
        purpose: "Muestra las condiciones de instalacion del panel de control.",
        caption: "Prioriza un punto interior con energia y conectividad cerca.",
        summary:
          "El ejemplo presenta el panel como un punto practico de instalacion, no solo como una marca visual.",
        posterAlt: "Ejemplo animado de panel de alarma ubicado dentro de un plano.",
      },
    },
  },
  {
    assetId: "risk-diagnosis",
    step: "risk",
    fileName: "diagnosis-v1.svg",
    fileSizeBytes: 10473,
    copy: {
      en: {
        title: "Read the diagnosis",
        purpose: "Shows how the plan turns into protection priorities.",
        caption: "Review the zones that need attention before choosing a kit.",
        summary:
          "The example groups the plan into risk areas so the following recommendation has a clear reason.",
        posterAlt: "Animated diagnosis example with risk areas highlighted on a floorplan.",
      },
      es: {
        title: "Lee el diagnostico",
        purpose: "Muestra como el plano se convierte en prioridades de proteccion.",
        caption: "Revisa las zonas que necesitan atencion antes de elegir un kit.",
        summary:
          "El ejemplo agrupa el plano en areas de riesgo para que la recomendacion siguiente tenga motivo claro.",
        posterAlt: "Ejemplo animado de diagnostico con areas de riesgo destacadas en un plano.",
      },
    },
  },
  {
    assetId: "recommended-kit",
    step: "proposals",
    fileName: "recommended-kit-v1.svg",
    fileSizeBytes: 11728,
    copy: {
      en: {
        title: "Review the recommended kit",
        purpose: "Shows how devices map back to the approved plan.",
        caption: "Compare coverage levels and inspect where the recommended devices sit.",
        summary:
          "The example connects the recommended kit to rooms and access points so the proposal is easier to evaluate.",
        posterAlt: "Animated recommended kit example with devices placed on a floorplan.",
      },
      es: {
        title: "Revisa el kit recomendado",
        purpose: "Muestra como los dispositivos vuelven al plano aprobado.",
        caption: "Compara niveles de cobertura y mira donde quedan los dispositivos recomendados.",
        summary:
          "El ejemplo conecta el kit recomendado con ambientes y accesos para evaluar mejor la propuesta.",
        posterAlt: "Ejemplo animado de kit recomendado con dispositivos ubicados en un plano.",
      },
    },
  },
];

const entryContexts: EntryContext[] = ["self_serve", "assisted_sales"];
const locales: VisualGuidanceLocale[] = ["en", "es"];

const motionGuidanceItems: VisualGuidanceItem[] = motionGuidanceDefinitions.flatMap((definition) =>
  entryContexts.flatMap((entryContext) =>
    locales.map((locale): VisualGuidanceItem => {
      const svgSrc = `/visual-guidance/motion/${definition.fileName}`;
      return {
        assetId: definition.assetId,
        step: definition.step,
        entryContext,
        locale,
        placement: entryContext === "assisted_sales" ? "drawer" : "modal",
        asset: {
          kind: "svg_motion",
          posterSrc: svgSrc,
          posterFileSizeBytes: definition.fileSizeBytes,
          svgSrc,
          svgFileSizeBytes: definition.fileSizeBytes,
        },
        copy: {
          ...definition.copy[locale],
          ...motionControlCopy[locale],
        },
      };
    }),
  ),
);

const uploadQualityAsset: VisualGuidanceAnimationAsset = {
  kind: "in_product_animation",
  animationId: "upload_quality_compare",
  posterSrc: "/visual-guidance/upload-quality-poster.svg",
  posterFileSizeBytes: 2251,
  estimatedChunkBytesGzip: 4096,
};

const legacyUploadGuidanceItems: VisualGuidanceItem[] = [
  {
    assetId: "upload-quality-basics",
    step: "upload",
    entryContext: "self_serve",
    locale: "en",
    placement: "inline_card",
    asset: uploadQualityAsset,
    copy: {
      title: "Start with a readable plan",
      purpose: "Shows what makes a floorplan clear enough for automatic detection.",
      caption: "Use a top-down plan with strong lines, full borders, and visible openings.",
      summary:
        "The example compares a clear plan with a cropped or low-contrast one before upload, so you can choose the file that will be easiest to analyze.",
      posterAlt: "Annotated floorplan quality example with clear and unclear plan states.",
      openLabel: "View example",
      closeLabel: "Close example",
      playLabel: "Play example",
      pauseLabel: "Pause example",
      replayLabel: "Replay example",
      loadingLabel: "Loading visual example...",
      loadFailedLabel: "The animated example could not load. The static checklist remains available.",
      reducedMotionLabel: "Static example shown because reduced motion is enabled.",
      drawerLabel: "Floorplan help",
    },
  },
  {
    assetId: "upload-quality-basics",
    step: "upload",
    entryContext: "assisted_sales",
    locale: "en",
    placement: "drawer",
    asset: uploadQualityAsset,
    copy: {
      title: "Floorplan quality checklist",
      purpose: "Quick reference for choosing a file that avoids planner retries.",
      caption: "Prefer a complete, top-down, high-contrast plan before starting analysis.",
      summary:
        "Open this when a customer-provided file is unclear. It highlights the same quality signals used by the self-serve guide.",
      posterAlt: "Compact floorplan quality example showing accepted and risky upload traits.",
      openLabel: "View example",
      closeLabel: "Close example",
      playLabel: "Play example",
      pauseLabel: "Pause example",
      replayLabel: "Replay example",
      loadingLabel: "Loading visual example...",
      loadFailedLabel: "The animated example could not load. Use the static checklist.",
      reducedMotionLabel: "Static example shown because reduced motion is enabled.",
      drawerLabel: "Open floorplan help",
    },
  },
  {
    assetId: "upload-quality-basics",
    step: "upload",
    entryContext: "self_serve",
    locale: "es",
    placement: "inline_card",
    asset: uploadQualityAsset,
    copy: {
      title: "Empeza con un plano legible",
      purpose: "Muestra que necesita tener un plano para que la deteccion automatica sea confiable.",
      caption: "Usa un plano visto desde arriba, con lineas claras, bordes completos y aberturas visibles.",
      summary:
        "El ejemplo compara un plano claro con uno recortado o de bajo contraste antes de subirlo, para elegir el archivo mas facil de analizar.",
      posterAlt: "Ejemplo anotado de calidad de plano con estados claros y poco claros.",
      openLabel: "Ver ejemplo",
      closeLabel: "Cerrar ejemplo",
      playLabel: "Reproducir ejemplo",
      pauseLabel: "Pausar ejemplo",
      replayLabel: "Repetir ejemplo",
      loadingLabel: "Cargando ejemplo visual...",
      loadFailedLabel: "No se pudo cargar el ejemplo animado. La guia estatica sigue disponible.",
      reducedMotionLabel: "Se muestra el ejemplo estatico porque esta activada la reduccion de movimiento.",
      drawerLabel: "Ayuda del plano",
    },
  },
  {
    assetId: "upload-quality-basics",
    step: "upload",
    entryContext: "assisted_sales",
    locale: "es",
    placement: "drawer",
    asset: uploadQualityAsset,
    copy: {
      title: "Checklist de calidad del plano",
      purpose: "Referencia rapida para elegir un archivo que evite reprocesos.",
      caption: "Prioriza un plano completo, visto desde arriba y con buen contraste antes del analisis.",
      summary:
        "Abri esta ayuda cuando el archivo del cliente sea dudoso. Marca las mismas senales de calidad que usa la guia self-serve.",
      posterAlt: "Ejemplo compacto de calidad de plano con rasgos aceptados y riesgosos.",
      openLabel: "Ver ejemplo",
      closeLabel: "Cerrar ejemplo",
      playLabel: "Reproducir ejemplo",
      pauseLabel: "Pausar ejemplo",
      replayLabel: "Repetir ejemplo",
      loadingLabel: "Cargando ejemplo visual...",
      loadFailedLabel: "No se pudo cargar el ejemplo animado. Usa el checklist estatico.",
      reducedMotionLabel: "Se muestra el ejemplo estatico porque esta activada la reduccion de movimiento.",
      drawerLabel: "Abrir ayuda del plano",
    },
  },
];

export const visualGuidanceManifest: VisualGuidanceItem[] = [
  ...motionGuidanceItems,
  ...legacyUploadGuidanceItems,
];

export function canonicalVisualGuidanceStep(step: JourneyStep): JourneyStep {
  return step === "electric-board" ? "alarm-panel-location" : step;
}

export function getVisualGuidanceForStep({
  entryContext,
  locale,
  step,
}: {
  entryContext: EntryContext;
  locale: VisualGuidanceLocale;
  step: JourneyStep;
}): VisualGuidanceItem | null {
  const canonicalStep = canonicalVisualGuidanceStep(step);
  return (
    visualGuidanceManifest.find(
      (item) =>
        item.entryContext === entryContext &&
        item.locale === locale &&
        canonicalVisualGuidanceStep(item.step) === canonicalStep,
    ) ??
    visualGuidanceManifest.find(
      (item) =>
        item.entryContext === entryContext &&
        item.locale === "en" &&
        canonicalVisualGuidanceStep(item.step) === canonicalStep,
    ) ??
    null
  );
}

export function getVisualGuidanceItem({
  assetId,
  entryContext,
  locale,
  step,
}: {
  assetId: string;
  entryContext: EntryContext;
  locale: VisualGuidanceLocale;
  step: JourneyStep;
}): VisualGuidanceItem | null {
  const canonicalStep = canonicalVisualGuidanceStep(step);
  return (
    visualGuidanceManifest.find(
      (item) =>
        item.assetId === assetId &&
        item.entryContext === entryContext &&
        item.locale === locale &&
        canonicalVisualGuidanceStep(item.step) === canonicalStep,
    ) ??
    visualGuidanceManifest.find(
      (item) =>
        item.assetId === assetId &&
        item.entryContext === entryContext &&
        item.locale === "en" &&
        canonicalVisualGuidanceStep(item.step) === canonicalStep,
    ) ??
    null
  );
}
