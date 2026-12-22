<script setup lang="ts">
import { bus } from "./bus";
</script>
<template><p v-if="bus.toast" role="status" class="bg-accent rounded px-2 py-1">Accepted the passage at line {{ bus.toast.line }} · <button type="button" class="underline underline-offset-2">Undo</button></p></template>
