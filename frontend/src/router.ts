import { createRouter, createWebHashHistory } from "vue-router";

export function createAppRouter() {
  return createRouter({
    history: createWebHashHistory(),
    routes: [{ path: "/", component: () => import("@/views/StatusView.vue") }],
  });
}
