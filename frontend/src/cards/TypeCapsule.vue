<script setup lang="ts">
import type { CardRows } from "./rows";
import type { CardType } from "./types";

// `said`: the id of the element that says why the type is off in this view.
defineProps<{ type: CardType; rows: CardRows; said: string }>();
</script>

<template>
  <button
    type="button"
    :data-type-chip="type.name"
    :aria-pressed="rows.on(type)"
    :disabled="!rows.available(type)"
    :title="rows.available(type) ? (type.none?.() ? `${type.name}: none for this draft` : undefined) : rows.only(type)"
    :aria-describedby="rows.available(type) ? undefined : said"
    :class="[
      'rounded-full border px-2 py-0.5 font-semibold',
      !rows.on(type) && 'text-muted-foreground line-through',
      type.none?.() && 'border-dashed',
      !rows.available(type) && 'opacity-60',
    ]"
    :style="rows.on(type) ? { background: type.tone, borderColor: type.tone, color: 'var(--background)' } : undefined"
    @click="rows.toggleType(type)"
  >
    {{ type.name }}
  </button>
</template>
