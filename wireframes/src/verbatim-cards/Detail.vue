<script setup lang="ts">
import { Button } from "@/components/ui/button";
defineProps<{ row: any }>();
</script>
<template>
  <div class="flex flex-col gap-1.5">
    <template v-if="row.f.source_html">
      <p class="text-muted-foreground font-medium">Draft</p>
      <blockquote class="border-foreground/30 border-s-2 ps-2" v-html="row.f.draft_html" />
      <p class="text-muted-foreground font-medium">Source</p>
      <blockquote class="border-primary border-s-2 ps-2" v-html="row.f.source_html" />
    </template>
    <template v-else>
      <p class="text-muted-foreground font-medium">Draft and source: the same {{ row.f.matched_words }} words</p>
      <blockquote class="border-primary border-s-2 ps-2">{{ row.f.draft_text }}</blockquote>
    </template>
    <p class="text-muted-foreground">p. {{ row.f.page }} · {{ row.f.cites_source ? "this paragraph cites the paper" : "this paragraph does not cite the paper" }}<template v-if="row.also"> · {{ row.also }}</template></p>
    <div class="flex flex-wrap gap-1.5">
      <template v-if="row.state === 'accepted'"><Button size="xs">See source</Button><Button size="xs" variant="outline">Unaccept</Button></template>
      <template v-else>
        <Button v-if="row.quote" size="xs">Quote it</Button>
        <Button size="xs" :variant="row.quote ? 'outline' : 'default'">See source</Button>
        <Button size="xs" variant="outline">Accept</Button>
        <Button size="xs" variant="outline">Rephrase</Button>
      </template>
    </div>
  </div>
</template>
