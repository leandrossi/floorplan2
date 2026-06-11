"use client";

import styles from "./Assistant.module.css";

export type AssistantAvatarState = "idle" | "thinking" | "ok" | "help";

type AssistantAvatarProps = {
  state: AssistantAvatarState;
  size?: number;
};

export function AssistantAvatar({ state, size = 40 }: AssistantAvatarProps) {
  return (
    <span className={styles.avatar} style={{ width: size, height: size }} aria-hidden="true">
      <svg viewBox="0 0 64 64" width={size} height={size} role="img">
        <defs>
          <linearGradient id="almaFace" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#6366f1" />
            <stop offset="100%" stopColor="#0ea5e9" />
          </linearGradient>
        </defs>
        <circle cx="32" cy="32" r="30" fill="url(#almaFace)" />
        <circle cx="32" cy="32" r="30" fill="none" stroke="rgba(255,255,255,0.35)" strokeWidth="1.5" />
        {renderFace(state)}
      </svg>
    </span>
  );
}

function renderFace(state: AssistantAvatarState) {
  const eyeFill = "#ffffff";
  if (state === "thinking") {
    return (
      <g>
        <circle cx="23" cy="29" r="3.4" fill={eyeFill} />
        <circle cx="41" cy="29" r="3.4" fill={eyeFill} />
        <g className={styles.thinkingDots} fill={eyeFill}>
          <circle cx="26" cy="44" r="2.2" />
          <circle cx="32" cy="44" r="2.2" />
          <circle cx="38" cy="44" r="2.2" />
        </g>
      </g>
    );
  }
  if (state === "ok") {
    return (
      <g fill="none" stroke={eyeFill} strokeWidth="3" strokeLinecap="round">
        <path d="M19 30c2-2.6 6-2.6 8 0" />
        <path d="M37 30c2-2.6 6-2.6 8 0" />
        <path d="M22 40c4 5 16 5 20 0" />
      </g>
    );
  }
  if (state === "help") {
    return (
      <g>
        <circle cx="23" cy="30" r="3.4" fill={eyeFill} />
        <circle cx="41" cy="30" r="3.4" fill={eyeFill} />
        <path d="M24 43c3-3 13-3 16 0" fill="none" stroke={eyeFill} strokeWidth="3" strokeLinecap="round" />
        <text x="46" y="22" fill={eyeFill} fontSize="16" fontWeight="700">?</text>
      </g>
    );
  }
  return (
    <g>
      <circle className={styles.blink} cx="23" cy="29" r="3.6" fill={eyeFill} />
      <circle className={styles.blink} cx="41" cy="29" r="3.6" fill={eyeFill} />
      <path d="M23 41c3.5 4 14.5 4 18 0" fill="none" stroke={eyeFill} strokeWidth="3" strokeLinecap="round" />
    </g>
  );
}
