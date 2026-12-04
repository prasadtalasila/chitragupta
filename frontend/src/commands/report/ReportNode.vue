<script setup lang="ts">
import type { Node } from "../report";

import ReportTable from "./ReportTable.vue";

defineProps<{ node: Node }>();
</script>

<template>
  <span v-if="node.kind === 'text'" class="break-words">{{ node.text }}</span>
  <pre v-else-if="node.kind === 'json'" tabindex="0" class="bg-muted overflow-x-auto rounded-md p-2 text-xs">{{ node.text }}</pre>
  <ReportTable v-else-if="node.kind === 'table'" :columns="node.columns" :rows="node.rows" />
  <span v-else-if="node.kind === 'list' && !node.items.length" class="text-muted-foreground">None</span>
  <ul v-else-if="node.kind === 'list'" class="flex list-disc flex-col gap-1 ps-5">
    <li v-for="(item, index) in node.items" :key="index">
      <ReportNode :node="item" />
    </li>
  </ul>
  <dl v-else class="grid grid-cols-[minmax(6rem,max-content)_minmax(0,1fr)] gap-x-4 gap-y-2">
    <template v-for="entry in node.entries" :key="entry.key">
      <dt class="text-muted-foreground font-medium">{{ entry.label }}</dt>
      <dd class="min-w-0">
        <ReportNode :node="entry.node" />
      </dd>
    </template>
  </dl>
</template>
