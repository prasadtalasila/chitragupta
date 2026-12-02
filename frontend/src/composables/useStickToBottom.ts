import { onBeforeUnmount, onMounted, type Ref, ref, watch } from "vue";

function reducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

// Follows the conversation while its end is in view, and leaves a reader who scrolled up alone.
export function useStickToBottom(sentinel: Ref<HTMLElement | null>, changed: () => unknown) {
  const atBottom = ref(true);
  let observer: IntersectionObserver | null = null;

  function scroll(behavior: ScrollBehavior): void {
    const box = sentinel.value?.closest<HTMLElement>("[data-pane-body]");
    box?.scrollTo({ top: box.scrollHeight, behavior });
  }

  onMounted(() => {
    observer = new IntersectionObserver((entries) => {
      atBottom.value = entries.at(-1)?.isIntersecting ?? atBottom.value;
    });
    observer.observe(sentinel.value as HTMLElement);
  });
  onBeforeUnmount(() => observer?.disconnect());
  // After the DOM update, before the observer can see the end move out of view.
  watch(changed, () => atBottom.value && scroll("auto"), { flush: "post" });

  return { atBottom, jump: () => scroll(reducedMotion() ? "auto" : "smooth") };
}
