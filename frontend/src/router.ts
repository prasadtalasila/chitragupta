import { createRouter, createWebHashHistory } from "vue-router";

import AppShell from "@/shell/AppShell.vue";

// One workspace for both: moving between them patches the shell, never remounts it.
export function createAppRouter() {
  return createRouter({
    history: createWebHashHistory(),
    routes: [
      { path: "/", component: AppShell },
      // Any text after /paper/ reaches the core, whose citekey check is the one that refuses.
      { path: "/paper/:citekey(.*)", name: "paper", component: AppShell },
    ],
  });
}
