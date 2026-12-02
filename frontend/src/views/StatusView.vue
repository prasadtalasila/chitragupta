<script setup lang="ts">
import { onMounted, ref } from "vue";

import { getStatus, Refusal } from "@/api/client";
import type { StatusPayload } from "@/api/generated/api/status";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";

const HINT = "Open the URL printed in the terminal where you ran chitragupta webapp.";

const status = ref<StatusPayload | null>(null);
const problem = ref<string | null>(null);

function describe(error: unknown): string {
  const code = error instanceof Refusal ? error.code : "no answer";
  if (code === "no token") return `This page has no token. ${HINT}`;
  return `The server refused this page (${code}). ${HINT}`;
}

async function load(): Promise<void> {
  try {
    status.value = await getStatus();
    problem.value = null;
  } catch (error) {
    status.value = null;
    problem.value = describe(error);
  }
}

onMounted(load);
</script>

<template>
  <Card>
    <CardHeader>
      <CardTitle>chitragupta webapp</CardTitle>
    </CardHeader>
    <CardContent>
      <template v-if="status">
        <p>Project: {{ status.project }}</p>
        <p>Version: {{ status.version }}</p>
        <p>Connected. The corpus, paper and agent panes arrive with WA-1.</p>
      </template>
      <p v-else-if="problem">{{ problem }}</p>
      <p v-else>Connecting…</p>
    </CardContent>
    <CardFooter>
      <Button variant="outline" @click="load">Refresh</Button>
    </CardFooter>
  </Card>
</template>
