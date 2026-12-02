import { defineStore } from "pinia";

import { getStatus, Refusal } from "@/api/client";

export type Link = "connecting" | "connected" | "offline";

const HINT = "Open the URL printed in the terminal where you ran chitragupta webapp.";

function describe(error: unknown): string {
  const code = error instanceof Refusal ? error.code : "no answer";
  if (code === "no token") return `This page has no token. ${HINT}`;
  return `The server refused this page (${code}). ${HINT}`;
}

export const useConnectionStore = defineStore("connection", {
  state: () => ({
    project: "",
    version: "",
    link: "connecting" as Link,
    problem: null as string | null,
  }),
  actions: {
    async loadStatus(): Promise<void> {
      try {
        const status = await getStatus();
        this.project = status.project;
        this.version = status.version;
        this.link = "connected";
        this.problem = null;
      } catch (error) {
        this.link = "offline";
        this.problem = describe(error);
      }
    },
  },
});
