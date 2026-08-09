import {
  ensureUpstreamReady,
  forwardedHeaders,
  upstreamOrigin,
  upstreamPath,
} from "@/lib/previewProxy";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 90;

type RouteContext = { params: Promise<{ path: string[] }> };

async function proxy(request: Request, context: RouteContext): Promise<Response> {
  const origin = upstreamOrigin();
  if (!origin) {
    return Response.json({ detail: "API upstream is not configured" }, { status: 503 });
  }

  try {
    const ready = await ensureUpstreamReady(origin);
    if (!ready.response.ok) {
      return Response.json(
        { detail: "API upstream is starting", upstream_status: ready.response.status },
        { status: 503, headers: { "Retry-After": "5" } },
      );
    }

    const { path } = await context.params;
    const incomingUrl = new URL(request.url);
    const target = new URL(upstreamPath(path), origin);
    target.search = incomingUrl.search;
    const method = request.method.toUpperCase();
    const body = method === "GET" || method === "HEAD" ? undefined : await request.arrayBuffer();
    const response = await fetch(target, {
      body,
      cache: "no-store",
      headers: forwardedHeaders(request.headers),
      method,
      redirect: "manual",
    });
    return new Response(method === "HEAD" ? null : response.body, {
      headers: forwardedHeaders(response.headers),
      status: response.status,
      statusText: response.statusText,
    });
  } catch {
    return Response.json(
      { detail: "API upstream did not become ready within the bounded wait" },
      { status: 503, headers: { "Retry-After": "5" } },
    );
  }
}

export const GET = proxy;
export const HEAD = proxy;
export const OPTIONS = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
