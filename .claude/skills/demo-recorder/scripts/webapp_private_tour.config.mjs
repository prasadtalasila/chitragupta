import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const FRONTEND = resolve(HERE, "../../../../frontend");

export default {
  root: FRONTEND,
  resolve: { alias: { "puppeteer-core": resolve(FRONTEND, "node_modules/puppeteer-core"), "@": resolve(FRONTEND, "src") } },
  test: { environment: "node", dir: HERE, include: ["webapp_private_tour.test.ts"], testTimeout: 600_000, hookTimeout: 240_000 },
};
