import "@/styles/base.css";

import { createApp } from "vue";

import { adoptToken } from "@/api/client";
import App from "@/App.vue";
import { createAppRouter } from "@/router";

// Before the router: both read the URL fragment, and the token must leave it first.
adoptToken(window);
createApp(App).use(createAppRouter()).mount("#app");
