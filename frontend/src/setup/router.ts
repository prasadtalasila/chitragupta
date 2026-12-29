import { createMemoryHistory, createRouter, type Router } from "vue-router";

// One route in memory: the Help sheet keeps its page in the query, and the address bar holds nothing.
export function helpRouter(): Router {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: "/", component: { render: () => null } }] });
  void router.push("/");
  return router;
}
