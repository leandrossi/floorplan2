import { resolve } from "node:path";

import { afterEach, describe, expect, it } from "vitest";

import { GET } from "./[name]/route";

const originalCwd = process.cwd();

afterEach(() => {
  process.chdir(originalCwd);
});

function getDeviceAsset(name: string) {
  return GET(new Request(`http://localhost/device-assets/${name}`), {
    params: Promise.resolve({ name }),
  });
}

describe("device asset route", () => {
  it("serves approved device icons from the web app working directory", async () => {
    process.chdir(originalCwd);

    const response = await getDeviceAsset("pir.png");

    expect(response.status).toBe(200);
    expect(response.headers.get("Content-Type")).toBe("image/png");
    expect((await response.arrayBuffer()).byteLength).toBeGreaterThan(0);
  });

  it("serves approved device icons from the repository working directory", async () => {
    process.chdir(resolve(originalCwd, "..", ".."));

    const response = await getDeviceAsset("magnetic.png");

    expect(response.status).toBe(200);
    expect(response.headers.get("Content-Type")).toBe("image/png");
    expect((await response.arrayBuffer()).byteLength).toBeGreaterThan(0);
  });

  it("rejects unknown assets", async () => {
    const response = await getDeviceAsset("missing.png");

    expect(response.status).toBe(404);
  });
});
