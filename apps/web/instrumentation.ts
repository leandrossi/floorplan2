import * as Sentry from "@sentry/nextjs";

export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    await import("./sentry.server.config");

    if (process.env.SENTRY_CONTROLLED_PROBE === "step-7-3") {
      Sentry.withScope((scope) => {
        scope.setTag("codex_probe", "step-7-3");
        scope.setTag("probe_safe", "true");
        Sentry.captureException(
          new Error("Step 7.3 controlled preview observability probe"),
        );
      });
      await Sentry.flush(2_000);
    }
  }

  if (process.env.NEXT_RUNTIME === "edge") {
    await import("./sentry.edge.config");
  }
}

export const onRequestError = Sentry.captureRequestError;
