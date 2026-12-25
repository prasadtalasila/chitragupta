<script setup lang="ts">
import { Button, type ButtonVariants } from "@/components/ui/button";

defineOptions({ inheritAttrs: false });
withDefaults(defineProps<{ pressed: boolean; size?: ButtonVariants["size"] }>(), { size: "sm" });
</script>

<!-- $attrs comes first, so no caller can set the look apart from the state. The weight marks it without colour. -->
<template>
  <Button
    v-bind="$attrs"
    :size="size"
    :variant="pressed ? 'default' : 'outline'"
    :aria-pressed="pressed"
    :class="pressed && 'border border-primary font-semibold'"
  >
    <slot />
  </Button>
</template>
