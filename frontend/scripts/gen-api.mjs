import { fileURLToPath } from "node:url";

import { generate } from "./api-codegen.ts";

// The second seam (#1274): only the committed schemas, never chitragupta/.
const schemas = fileURLToPath(new URL("../../assets/schemas/", import.meta.url));
const out = fileURLToPath(new URL("../src/api/generated/", import.meta.url));

await generate(schemas, out);
