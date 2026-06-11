import { readFile } from "node:fs/promises";
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";

const DEVICE_ASSETS: Record<string, string> = {
  "panel.png": "panel.png",
  "keyboard.png": "keyboard.png",
  "magnetic.png": "magnetic.png",
  "pir.png": "pir.png",
  "siren-indoor.png": "siren-indoor.png",
  "siren-outdoor.png": "siren-outdoor.png",
};

export async function GET(_request: Request, { params }: { params: Promise<{ name: string }> }) {
  const { name } = await params;
  const fileName = DEVICE_ASSETS[name];
  if (!fileName) {
    return new Response("Device asset not found.", { status: 404 });
  }

  try {
    const data = await readFile(join(resolveAssetRoot(), fileName));
    return new Response(data, {
      headers: {
        "Cache-Control": "public, max-age=31536000, immutable",
        "Content-Type": "image/png",
      },
    });
  } catch {
    return new Response("Device asset not found.", { status: 404 });
  }
}

function resolveAssetRoot(): string {
  const cwd = process.cwd();
  const candidates = [
    resolve(cwd, "assets", "icons"),
    resolve(cwd, "..", "..", "assets", "icons"),
    resolve(cwd, "..", "assets", "icons"),
  ];

  return candidates.find((candidate) => existsSync(join(candidate, "pir.png"))) ?? candidates[0];
}
