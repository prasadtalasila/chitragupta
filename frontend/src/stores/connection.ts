import { defineStore } from "pinia";

import { getStatus } from "@/api/client";

export type Link = "connecting" | "connected" | "offline";

export const useConnectionStore = defineStore("connection", {
  // The agent store sets the link from its stream; the Agent pane says why it is offline.
  state: () => ({
    project: "",
    version: "",
    link: "connecting" as Link,
  }),
  actions: {
    async loadStatus(): Promise<void> {
      try {
        const status = await getStatus();
        this.project = status.project;
        this.version = status.version;
      } catch {
        return;
      }
    },
  },
});
