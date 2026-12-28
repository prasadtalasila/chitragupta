<script setup lang="ts">
defineProps<{ said: string; reasons?: readonly string[] }>();
</script>

<!-- What comes next, in the core's own words. The slot is its one button. -->
<template>
  <section aria-label="Next" class="flex shrink-0 flex-wrap items-center gap-3 rounded-md border px-3 py-1.5 text-sm" data-next>
    <div class="min-w-0 flex-1">
      <p><strong>Next:</strong> {{ said }}</p>
      <p v-for="reason in reasons" :key="reason" class="text-muted-foreground text-xs" data-next-reason>{{ reason }}</p>
    </div>
    <slot />
  </section>
</template>
