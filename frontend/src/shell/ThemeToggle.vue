<script setup lang="ts">
import { Monitor, Moon, Sun } from "lucide-vue-next";

import { type Mode, useThemeStore } from "@/stores/theme";

import IconButton from "./IconButton.vue";

const theme = useThemeStore();

const ICONS: Readonly<Record<Mode, typeof Sun>> = { light: Sun, dark: Moon, system: Monitor };
</script>

<template>
  <IconButton :label="`Theme: ${theme.mode}`" @click="theme.cycle()">
    <component :is="ICONS[theme.mode]" aria-hidden="true" />
  </IconButton>
</template>
