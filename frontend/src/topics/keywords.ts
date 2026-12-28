import type { GraphTopic } from "@/api/generated/api/topic-graph";

const SHOWN = 6;

// The words the topic model found an emergent topic by; any other topic has a name a person or the extractor chose.
export function keywordsOf(topic: GraphTopic): string {
  return topic.origin === "emergent" ? topic.terms.slice(0, SHOWN).join(", ") : "";
}
