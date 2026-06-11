"use client";

import styles from "../VisualGuidance.module.css";

export default function UploadQualityAnimation({ isPlaying, replayKey }: { isPlaying: boolean; replayKey: number }) {
  return (
    <svg
      aria-hidden="true"
      className={styles.uploadQualityAnimation}
      data-playing={isPlaying}
      key={replayKey}
      viewBox="0 0 640 360"
    >
      <rect className={styles.animationBlueprint} height="312" rx="2" width="280" x="36" y="24" />
      <rect className={styles.animationBlueprintMuted} height="312" rx="2" width="280" x="324" y="24" />

      <g className={styles.animationGoodPlan}>
        <rect height="174" width="168" x="78" y="70" />
        <path d="M78 132h168M142 70v174M78 192h64M190 132v112" />
        <path className={styles.animationWindow} d="M102 70h58M246 98v62" />
        <path className={styles.animationDoor} d="M142 214q28 0 28 30" />
      </g>

      <g className={styles.animationBadPlan}>
        <rect height="174" width="168" x="366" y="70" />
        <path d="M366 132h122M428 70v132M366 192h64" />
        <path className={styles.animationCrop} d="M510 70h24v174h-82" />
        <path className={styles.animationBlur} d="M382 260h150M392 280h112M410 300h142" />
      </g>

      <g className={styles.animationScan}>
        <rect height="220" width="2" x="74" y="52" />
        <rect height="220" width="2" x="362" y="52" />
      </g>

      <g className={styles.animationCalloutGood}>
        <path d="M198 84l34-42" />
        <rect height="38" rx="2" width="98" x="214" y="30" />
        <path d="M232 48l12 11 28-25" />
      </g>

      <g className={styles.animationCalloutBad}>
        <path d="M506 88l38-48" />
        <rect height="38" rx="2" width="72" x="526" y="30" />
        <path d="M546 42l18 18M564 42l-18 18" />
      </g>

      <g className={styles.animationLegend}>
        <circle cx="88" cy="310" r="7" />
        <path d="M106 310h88" />
        <circle cx="376" cy="310" r="7" />
        <path d="M394 310h96" />
      </g>
    </svg>
  );
}
