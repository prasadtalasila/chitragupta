import "@/styles/base.css";

import { createPinia } from "pinia";
import { createApp } from "vue";

import { adoptToken } from "@/api/client";
import { statusValidator } from "@/api/steps";
import App from "@/App.vue";
import { createAppRouter } from "@/router";
import { applyMode, savedMode } from "@/stores/theme";

// Before mounting, so the first paint has the chosen theme.
applyMode(document, savedMode(window));
// Before the router: both read the URL fragment, and the token must leave it first.
adoptToken(window);
const mount = () => createApp(App).use(createPinia()).use(createAppRouter()).mount("#app");
void statusValidator().then(mount, mount);
