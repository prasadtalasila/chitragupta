import { fileURLToPath } from "node:url";

import { check } from "./bundle-size.ts";

const { ok, text } = check(fileURLToPath(new URL("../../assets/webapp/app/", import.meta.url)));
console.log(text);
if (!ok) process.exitCode = 1;
