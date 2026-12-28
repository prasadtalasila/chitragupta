<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { useTopicsStore } from "@/stores/topics";

const topics = useTopicsStore();
</script>

<template>
  <section aria-labelledby="topics-start" data-topics-start class="flex flex-col items-center gap-3 pt-6 text-center @2xl:pt-16">
    <h3 id="topics-start" class="text-base font-semibold">Choose a topic to draw what surrounds it</h3>
    <p class="text-muted-foreground max-w-md text-sm">Type a topic above. The graph shows the topics that share its papers or are close to it in meaning. Add more topics to compare them.</p>
    <p class="text-muted-foreground max-w-md text-sm">Or start from the groups your topics fall into.</p>
    <Button variant="outline" @click="topics.settings.grouped = true">Show groups</Button>
  </section>
</template>
