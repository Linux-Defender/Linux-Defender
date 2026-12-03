// Runs Lighthouse CI against the built site in dist/ with the GitHub Pages
// base path, which lhci's staticDistDir cannot serve on its own.
// Usage: bun run lighthouse
import { spawn } from "node:child_process";

import { serveStatic } from "../../scripts/axe-support.mjs";

const SITE_BASE = (process.env.AXE_BASE ?? "/Linux-Defender").replace(/\/+$/, "");
const { origin, close } = await serveStatic(
  new URL("../dist/", import.meta.url).pathname,
  "404.html",
  SITE_BASE,
);
// spawn, not spawnSync: the static server runs in this process, and a
// synchronous child would block the event loop that has to answer it.
const child = spawn("bunx", ["--no-install", "lhci", "autorun", "--config=lighthouserc.cjs"], {
  stdio: "inherit",
  env: { ...process.env, LHCI_ORIGIN: origin },
});
const status = await new Promise((resolve) => {
  child.on("error", (error) => {
    console.error(`could not start lhci: ${error.message}`);
    resolve(1);
  });
  child.on("exit", (code, signal) => resolve(signal ? 1 : (code ?? 1)));
});
close();
process.exit(status);
