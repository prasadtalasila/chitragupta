import { defineStore } from "pinia";

import { getStatus } from "@/api/client";

export type Link = "connecting" | "connected" | "offline";

export const useConnectionStore = defineStore("connection", {
  // The agent store sets the link from its stream; the Agent pane says why it is offline.
  state: () => ({
    project: "",
    version: "",
    // The Paper pane's display floor from config.toml; null until the status answers, and nothing is hidden.
    minPassageChars: null as number | null,
    link: "connecting" as Link,
  }),
  actions: {
    async loadStatus(): Promise<void> {
      try {
        const status = await getStatus();
        this.project = status.project;
        this.version = status.version;
        this.minPassageChars = status.min_passage_chars;
      } catch {
        return;
      }
    },
  },
});
