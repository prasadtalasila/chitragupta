<script setup lang="ts">
import { Moon, Sun } from "lucide-vue-next";

import { useThemeStore } from "@/stores/theme";

import IconButton from "./IconButton.vue";

const theme = useThemeStore();
</script>

<template>
  <IconButton :label="`Use the ${theme.dark ? 'light' : 'dark'} theme`" @click="theme.toggle()">
    <component :is="theme.dark ? Sun : Moon" aria-hidden="true" />
  </IconButton>
</template>
