const RETRYABLE_STATUS = new Set([502, 503, 504]);
const DEFAULT_READY_WINDOW_MS = 85_000;
const DEFAULT_ATTEMPT_TIMEOUT_MS = 30_000;
const RETRY_DELAYS_MS = [1_000, 2_000, 4_000, 6_000, 8_000, 10_000, 12_000];

type FetchLike = typeof fetch;
type Sleep = (milliseconds: number) => Promise<void>;

export type ReadyResult = {
  attempts: number;
  response: Response;
};

const sleep: Sleep = (milliseconds) =>
  new Promise((resolve) => {
    setTimeout(resolve, milliseconds);
  });

function positiveInteger(value: string | undefined, fallback: number): number {
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : fallback;
}

export function upstreamOrigin(): string | null {
  const host = process.env.API_UPSTREAM_HOST?.trim();
  if (!host) return null;
  const protocol = process.env.API_UPSTREAM_PROTOCOL === "http" ? "http" : "https";
  return `${protocol}://${host}`;
}

export async function waitForUpstreamReady(options: {
  attemptTimeoutMs?: number;
  fetcher?: FetchLike;
  now?: () => number;
  origin: string;
  readyWindowMs?: number;
  sleeper?: Sleep;
}): Promise<ReadyResult> {
  const fetcher = options.fetcher ?? fetch;
  const now = options.now ?? Date.now;
  const sleeper = options.sleeper ?? sleep;
  const readyWindowMs = options.readyWindowMs ?? DEFAULT_READY_WINDOW_MS;
  const attemptTimeoutMs = options.attemptTimeoutMs ?? DEFAULT_ATTEMPT_TIMEOUT_MS;
  const deadline = now() + readyWindowMs;
  let attempts = 0;
  let lastResponse: Response | null = null;
  let lastError: unknown;

  while (now() < deadline) {
    attempts += 1;
    const remaining = Math.max(1, deadline - now());
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), Math.min(attemptTimeoutMs, remaining));
    try {
      const response = await fetcher(`${options.origin}/health`, {
        cache: "no-store",
        headers: { Accept: "application/json" },
        signal: controller.signal,
      });
      if (response.ok) return { attempts, response };
      lastResponse = response;
      if (!RETRYABLE_STATUS.has(response.status)) return { attempts, response };
      await response.body?.cancel();
    } catch (error) {
      lastError = error;
    } finally {
      clearTimeout(timeout);
    }

    const delay = RETRY_DELAYS_MS[Math.min(attempts - 1, RETRY_DELAYS_MS.length - 1)];
    const remainingAfterAttempt = deadline - now();
    if (remainingAfterAttempt <= delay) break;
    await sleeper(delay);
  }

  if (lastResponse) return { attempts, response: lastResponse };
  throw lastError instanceof Error ? lastError : new Error("API upstream did not become ready");
}

let readiness: { expiresAt: number | null; promise: Promise<ReadyResult> } | null = null;

export async function ensureUpstreamReady(origin: string): Promise<ReadyResult> {
  const now = Date.now();
  if (readiness && (readiness.expiresAt === null || readiness.expiresAt > now)) return readiness.promise;

  const promise = waitForUpstreamReady({
    attemptTimeoutMs: positiveInteger(process.env.API_READY_ATTEMPT_TIMEOUT_MS, DEFAULT_ATTEMPT_TIMEOUT_MS),
    origin,
    readyWindowMs: positiveInteger(process.env.API_READY_WINDOW_MS, DEFAULT_READY_WINDOW_MS),
  });
  readiness = { expiresAt: null, promise };
  try {
    const result = await promise;
    if (result.response.ok) {
      if (readiness?.promise === promise) readiness.expiresAt = Date.now() + 30_000;
    } else if (readiness?.promise === promise) {
      readiness = null;
    }
    return result;
  } catch (error) {
    if (readiness?.promise === promise) readiness = null;
    throw error;
  }
}

const HOP_BY_HOP_HEADERS = new Set([
  "connection",
  "content-length",
  "host",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
]);

export function forwardedHeaders(input: Headers): Headers {
  const output = new Headers();
  input.forEach((value, key) => {
    if (!HOP_BY_HOP_HEADERS.has(key.toLowerCase())) output.set(key, value);
  });
  return output;
}

export function upstreamPath(parts: string[]): string {
  const encoded = parts.map(encodeURIComponent).join("/");
  return encoded === "health" ? "/health" : `/api/${encoded}`;
}
