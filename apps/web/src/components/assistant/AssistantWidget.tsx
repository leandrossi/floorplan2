"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { api } from "@/lib/api";
import type { EntryContext } from "@/lib/api";
import type { JourneyStep } from "@/lib/flow";
import type { UUID } from "@/lib/types";
import { resolveVisualGuidanceLocale } from "@/components/journey/visual-guidance/useVisualGuidanceLocale";
import { AssistantAvatar, type AssistantAvatarState } from "./AssistantAvatar";
import styles from "./Assistant.module.css";

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
};

type AssistantWidgetProps = {
  projectId: UUID;
  stepId: JourneyStep;
  entryContext: EntryContext;
};

const chipSuggestions: Record<JourneyStep, { es: string[]; en: string[] }> = {
  qualification: {
    es: ["¿Qué datos piden?", "¿Necesito cuenta?"],
    en: ["What info do you ask for?", "Do I need an account?"],
  },
  upload: {
    es: ["¿Qué formatos?", "¿Puedo usar una foto?", "¿Tamaño máximo?"],
    en: ["What formats?", "Can I use a photo?", "Max file size?"],
  },
  "plan-validation": {
    es: ["¿Qué valido acá?", "¿Y si está mal?"],
    en: ["What am I validating?", "What if it's wrong?"],
  },
  "room-naming": {
    es: ["¿Por qué nombrar habitaciones?", "¿Puedo cambiar después?"],
    en: ["Why name rooms?", "Can I change them later?"],
  },
  "main-entry": {
    es: ["¿Qué es la entrada principal?"],
    en: ["What is the main entry?"],
  },
  "alarm-panel-location": {
    es: ["¿Dónde va el panel?", "¿Necesita enchufe?"],
    en: ["Where does the panel go?", "Does it need power?"],
  },
  "electric-board": {
    es: ["¿Dónde va el panel?"],
    en: ["Where does the panel go?"],
  },
  risk: {
    es: ["¿Qué es una zona de riesgo?", "¿Cuántos sensores necesito?"],
    en: ["What is a risk zone?", "How many sensors do I need?"],
  },
  proposals: {
    es: ["¿Diferencia entre kits?", "¿Cuál me conviene?"],
    en: ["Difference between kits?", "Which one is best?"],
  },
  price: {
    es: ["¿Es el precio final?", "¿Incluye instalación?"],
    en: ["Is this the final price?", "Is installation included?"],
  },
  checkout: {
    es: ["¿Cómo pago?", "¿Qué pasa después de pagar?"],
    en: ["How do I pay?", "What happens after I pay?"],
  },
  confirmation: {
    es: ["¿Mi pedido quedó confirmado?"],
    en: ["Is my order confirmed?"],
  },
};

function storageKey(projectId: UUID): string {
  return `assistant_chat_${projectId}`;
}

function welcomeMessage(lang: "es" | "en", stepId: JourneyStep): string {
  if (lang === "es") {
    return `Hola, soy Alma. Estás en "${stepId}". ¿En qué te ayudo?`;
  }
  return `Hi, I'm Alma. You're on "${stepId}". How can I help?`;
}

export function AssistantWidget({ projectId, stepId, entryContext }: AssistantWidgetProps) {
  const lang = resolveVisualGuidanceLocale();
  const [mounted, setMounted] = useState(false);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [avatarState, setAvatarState] = useState<AssistantAvatarState>("idle");
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  const chips = useMemo(() => chipSuggestions[stepId][lang], [lang, stepId]);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const raw = window.sessionStorage.getItem(storageKey(projectId));
    if (!raw) {
      setMessages([{ role: "assistant", content: welcomeMessage(lang, stepId) }]);
      return;
    }
    try {
      const parsed = JSON.parse(raw) as ChatMessage[];
      setMessages(parsed.length ? parsed : [{ role: "assistant", content: welcomeMessage(lang, stepId) }]);
    } catch {
      setMessages([{ role: "assistant", content: welcomeMessage(lang, stepId) }]);
    }
  }, [lang, projectId, stepId]);

  useEffect(() => {
    if (typeof window === "undefined" || !messages.length) return;
    window.sessionStorage.setItem(storageKey(projectId), JSON.stringify(messages));
  }, [messages, projectId]);

  if (entryContext !== "self_serve") {
    return null;
  }

  async function sendMessage(content: string) {
    const trimmed = content.trim();
    if (!trimmed || busy) return;

    const nextMessages: ChatMessage[] = [...messages, { role: "user", content: trimmed }];
    setMessages(nextMessages);
    setDraft("");
    setBusy(true);
    setAvatarState("thinking");

    try {
      const response = await api.sendAssistantMessage(
        projectId,
        {
          step_id: stepId,
          lang,
          messages: nextMessages,
        },
        { entryContext },
      );
      setMessages((current) => [...current, { role: "assistant", content: response.answer }]);
      setAvatarState(response.used_fallback ? "help" : "ok");
    } catch {
      const fallback =
        lang === "es"
          ? "El asistente no está disponible ahora. Usá la guía de este paso para continuar."
          : "The assistant is unavailable right now. Use this step's guide to continue.";
      setMessages((current) => [...current, { role: "assistant", content: fallback }]);
      setAvatarState("help");
    } finally {
      setBusy(false);
      window.setTimeout(() => setAvatarState("idle"), 1200);
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void sendMessage(draft);
  }

  if (!mounted) {
    return null;
  }

  return createPortal(
    <div className={styles.root}>
      {open ? (
        <section className={styles.panel} aria-label={lang === "es" ? "Asistente del wizard" : "Wizard assistant"}>
          <header className={styles.header}>
            <div className={styles.headerIdentity}>
              <AssistantAvatar state={avatarState} size={32} />
              <div className={styles.headerTitle}>
                <strong>Alma</strong>
                <span>{lang === "es" ? "Asistente del wizard" : "Wizard assistant"}</span>
              </div>
            </div>
            <button
              type="button"
              className={styles.closeButton}
              aria-label={lang === "es" ? "Cerrar asistente" : "Close assistant"}
              onClick={() => setOpen(false)}
            >
              ×
            </button>
          </header>
          <div className={styles.messages}>
            {messages.map((message, index) => (
              <div
                key={`${message.role}-${index}`}
                className={`${styles.message} ${message.role === "user" ? styles.user : styles.assistant}`}
              >
                {message.content}
              </div>
            ))}
          </div>
          <div className={styles.chips}>
            {chips.map((chip) => (
              <button key={chip} type="button" className={styles.chip} onClick={() => void sendMessage(chip)}>
                {chip}
              </button>
            ))}
          </div>
          <form className={styles.composer} onSubmit={handleSubmit}>
            <input
              className={styles.input}
              value={draft}
              onChange={(event) => setDraft(event.currentTarget.value)}
              placeholder={lang === "es" ? "Escribí tu pregunta..." : "Type your question..."}
              disabled={busy}
            />
            <button className={styles.sendButton} type="submit" disabled={busy || !draft.trim()}>
              →
            </button>
          </form>
        </section>
      ) : null}
      <button
        type="button"
        className={styles.fab}
        aria-label={lang === "es" ? "Abrir asistente Alma" : "Open Alma assistant"}
        onClick={() => setOpen((value) => !value)}
      >
        <AssistantAvatar state={avatarState} />
        <span className={styles.fabLabel}>Alma</span>
      </button>
    </div>,
    document.body,
  );
}
