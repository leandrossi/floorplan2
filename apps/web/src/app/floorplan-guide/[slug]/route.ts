import { readFile } from "node:fs/promises";
import { join } from "node:path";

const FLOORPLAN_GUIDE_ASSETS: Record<string, string> = {
  suitable: "floorplan suitable eng.png",
  "not-suitable-1": "floorplan not suitable I.png",
  "not-suitable-2": "floorplan not suitable II.png",
};

const ASSET_ROOT = join(process.cwd(), "..", "..", "assets", "icons");

export async function GET(_request: Request, { params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const fileName = FLOORPLAN_GUIDE_ASSETS[slug];
  if (!fileName) {
    return new Response("Floorplan guide asset not found.", { status: 404 });
  }

  const data = await readFile(join(ASSET_ROOT, fileName));
  return new Response(data, {
    headers: {
      "Cache-Control": "public, max-age=31536000, immutable",
      "Content-Type": "image/png",
    },
  });
}
