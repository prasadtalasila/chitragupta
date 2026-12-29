import "@/styles/base.css";

import { createApp } from "vue";

import { adoptToken } from "@/api/client";
import { applyMode, savedMode } from "@/stores/theme";

import { helpRouter } from "./router";
import SetupApp from "./SetupApp.vue";

applyMode(document, savedMode(window));
// The token must leave the URL fragment before anything else reads the address.
adoptToken(window);
createApp(SetupApp).use(helpRouter()).mount("#app");
