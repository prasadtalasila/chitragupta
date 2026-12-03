import { shallowRef } from "vue";

// The host the Agent pane lives in: the last one mounted. Never cleared, since a moment without one would
// remount the conversation; a host left behind is replaced by the next screen's or tier's as it mounts.
export const agentHost = shallowRef<HTMLElement | null>(null);
