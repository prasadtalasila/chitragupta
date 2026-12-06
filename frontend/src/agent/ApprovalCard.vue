<script setup lang="ts">
import DraftName from "@/drafts/DraftName.vue";
import { computed } from "vue";

import type { ApprovalEvent } from "@/api/generated/webapp/agent-event";
import { Button } from "@/components/ui/button";
import { useAgentStore } from "@/stores/agent";

import { answersOf, headingOf, LABELS, nameOf } from "./card";
import type { Answer } from "./reduce";

const props = defineProps<{ card: ApprovalEvent }>();

const agent = useAgentStore();
const signOff = computed(() => props.card.reason === "sign_off");
const busy = computed(() => props.card.request in agent.answering);
const refused = computed(() => (agent.cardNotice?.request === props.card.request ? agent.cardNotice.text : null));
const described = computed(() => `${signOff.value ? "approval-card " : ""}approval-subject approval-why`);

function choose(answer: Answer): void {
  if (!busy.value) void agent.answer(props.card.request, answer);
}

function wrapTo(event: KeyboardEvent, card: HTMLElement): HTMLButtonElement | undefined {
  const buttons = [...card.querySelectorAll("button")];
  const active = document.activeElement;
  if (event.shiftKey) return active === buttons[0] || active === card ? buttons.at(-1) : undefined;
  return active === buttons.at(-1) ? buttons[0] : undefined;
}

// Tab and Shift+Tab cycle within the card; nothing traps focus, so a click or a pane shortcut leaves it.
function cycle(event: KeyboardEvent): void {
  const to = event.key === "Tab" ? wrapTo(event, event.currentTarget as HTMLElement) : undefined;
  if (!to) return;
  event.preventDefault();
  to.focus();
}
</script>

<template>
  <div
    role="alertdialog"
    tabindex="-1"
    data-pane-focus
    aria-labelledby="approval-title"
    :aria-describedby="described"
    class="border-foreground mx-3 mb-1 flex max-h-[60dvh] flex-col gap-2 overflow-y-auto rounded-md border-2 p-3 text-sm"
    @keydown="cycle"
  >
    <div class="flex items-baseline gap-2">
      <h3 id="approval-title" class="font-semibold">{{ headingOf(card) }}</h3>
      <p v-if="agent.pending.length > 1" class="text-muted-foreground ms-auto text-xs">1 of {{ agent.pending.length }}</p>
    </div>
    <p v-if="signOff" id="approval-card" class="whitespace-pre-wrap">{{ card.card }}</p>
    <pre id="approval-subject" class="bg-muted rounded-md p-2 font-mono text-xs whitespace-pre-wrap break-all">{{ card.subject }}</pre>
    <dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
      <dt class="font-medium">Draft</dt>
      <dd><DraftName v-if="card.draft" :draft="card.draft" /><template v-else>none: reading only</template></dd>
      <dt class="font-medium">Why</dt>
      <dd id="approval-why">{{ card.why }}</dd>
    </dl>
    <template v-if="card.last_lines.length">
      <p class="font-medium">The agent's last lines</p>
      <pre class="text-muted-foreground text-xs whitespace-pre-wrap">{{ card.last_lines.join("\n") }}</pre>
    </template>
    <div class="flex flex-wrap items-center gap-2">
      <Button
        v-for="answer in answersOf(card)"
        :key="answer"
        type="button"
        variant="outline"
        size="sm"
        :aria-label="nameOf(card, answer)"
        :aria-disabled="busy ? 'true' : undefined"
        @click="choose(answer)"
      >{{ LABELS[answer] }}</Button>
    </div>
    <p v-if="refused" role="alert">{{ refused }}</p>
  </div>
</template>
