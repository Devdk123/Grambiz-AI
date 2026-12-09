import { copyFileSync, existsSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const webRoot = dirname(__dirname);
const distDir = join(webRoot, "node_modules", "maplibre-gl", "dist");
const targetDir = join(webRoot, "public", "maplibre");

const WORKER_FILES = ["maplibre-gl-worker.mjs", "maplibre-gl-shared.mjs"];

mkdirSync(targetDir, { recursive: true });

for (const filename of WORKER_FILES) {
  const src = join(distDir, filename);
  const dest = join(targetDir, filename);
  if (!existsSync(src)) {
    throw new Error(`Missing MapLibre worker asset: ${src}`);
  }
  copyFileSync(src, dest);
}
