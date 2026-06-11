import { defineConfig, devices } from "@playwright/test";
import { existsSync } from "node:fs";

const port = Number(process.env.PLAYWRIGHT_PORT ?? 3000);
const localNode22Bin = "/home/leandrossi/.nvm/versions/node/v22.22.3/bin";
const nodeBin = process.env.PLAYWRIGHT_NODE_BIN ?? (existsSync(localNode22Bin) ? localNode22Bin : "");
const pathPrefix = nodeBin ? `PATH=${nodeBin}:$PATH ` : "";
const isCi = Boolean(process.env.CI);
const webServerCommand = isCi
  ? `${pathPrefix}npm run build && npx next start --hostname 127.0.0.1 --port ${port}`
  : `${pathPrefix}npm run dev -- --hostname 127.0.0.1 --port ${port}`;

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  expect: {
    timeout: 15_000,
  },
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    trace: "retain-on-failure",
  },
  webServer: {
    command: webServerCommand,
    url: `http://127.0.0.1:${port}/cliente-final`,
    reuseExistingServer: !isCi,
    timeout: isCi ? 180_000 : 120_000,
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
