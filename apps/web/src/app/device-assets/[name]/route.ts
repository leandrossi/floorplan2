import { readFile } from "node:fs/promises";
import { join } from "node:path";

const DEVICE_ASSETS: Record<string, string> = {
  "panel.png": "panel.png",
  "keyboard.png": "keyboard.png",
  "magnetic.png": "magnetic.png",
  "pir.png": "pir.png",
  "siren-indoor.png": "siren-indoor.png",
  "siren-outdoor.png": "siren-outdoor.png",
};

const ASSET_ROOT = join(process.cwd(), "..", "..", "assets", "icons");

export async function GET(_request: Request, { params }: { params: Promise<{ name: string }> }) {
  const { name } = await params;
  const fileName = DEVICE_ASSETS[name];
  if (!fileName) {
    return new Response("Device asset not found.", { status: 404 });
  }

  const data = await readFile(join(ASSET_ROOT, fileName));
  return new Response(data, {
    headers: {
      "Cache-Control": "public, max-age=31536000, immutable",
      "Content-Type": "image/png",
    },
  });
}
