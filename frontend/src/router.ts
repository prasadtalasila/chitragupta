import { createRouter, createWebHashHistory } from "vue-router";

import AppShell from "@/shell/AppShell.vue";

export function createAppRouter() {
  return createRouter({
    history: createWebHashHistory(),
    routes: [{ path: "/", component: AppShell }],
  });
}
