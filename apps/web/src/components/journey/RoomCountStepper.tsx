import styles from "./Journey.module.css";

type RoomCountStepperProps = {
  label: string;
  value: number;
  min?: number;
  max: number;
  onChange: (value: number) => void;
};

export function RoomCountStepper({ label, value, min = 0, max, onChange }: RoomCountStepperProps) {
  const clamped = Math.min(max, Math.max(min, value));

  return (
    <div className={styles.roomCountStepper}>
      <span className={styles.toolLabel}>{label}</span>
      <div className={styles.roomCountControls}>
        <button
          type="button"
          className={styles.roomCountButton}
          disabled={clamped <= min}
          aria-label={`Decrease ${label}`}
          onClick={() => onChange(clamped - 1)}
        >
          −
        </button>
        <span className={styles.roomCountValue} aria-live="polite">
          {clamped}
        </span>
        <button
          type="button"
          className={styles.roomCountButton}
          disabled={clamped >= max}
          aria-label={`Increase ${label}`}
          onClick={() => onChange(clamped + 1)}
        >
          +
        </button>
      </div>
    </div>
  );
}
