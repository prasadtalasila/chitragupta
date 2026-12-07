<script setup lang="ts">
import { type Link, useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";

const connection = useConnectionStore();
const layout = useLayoutStore();

const LABELS: Readonly<Record<Link, string>> = {
  connecting: "Connecting",
  connected: "Connected",
  offline: "Offline",
};

const DOTS: Readonly<Record<Link, string>> = {
  connecting: "bg-muted-foreground",
  connected: "bg-emerald-600",
  offline: "bg-destructive",
};
</script>

<template>
  <span role="status" class="flex items-center gap-1.5 text-sm whitespace-nowrap">
    <span aria-hidden="true" class="size-2 rounded-full" :class="DOTS[connection.link]" />
    <span :class="{ 'sr-only': layout.tier === 'narrow' }">{{ LABELS[connection.link] }}</span>
  </span>
</template>
