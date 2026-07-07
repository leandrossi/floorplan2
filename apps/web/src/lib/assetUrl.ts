export function assetUrl(path: string): string {
  if (/^(https?:|blob:|data:)/.test(path)) return path;

  const base = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api").replace(/\/$/, "");
  const origin = base.endsWith("/api") ? base.slice(0, -4) : base;
  return `${origin}${path.startsWith("/") ? path : `/${path}`}`;
}
