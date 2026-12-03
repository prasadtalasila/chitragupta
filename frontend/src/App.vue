<script setup lang="ts">
import { ConfigProvider } from "reka-ui";

import { TooltipProvider } from "@/components/ui/tooltip";
import { cspNonce } from "@/lib/nonce";
import AppShell from "@/shell/AppShell.vue";

// Reka's splitter sets its drag cursor with a <style> element, which the policy admits by this nonce.
const nonce = cspNonce(document);
</script>

<template>
  <ConfigProvider :nonce="nonce">
    <TooltipProvider>
      <AppShell />
    </TooltipProvider>
  </ConfigProvider>
</template>
