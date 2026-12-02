import { onBeforeUnmount, onMounted, type Ref } from "vue";

// The shell's own width, not a media query (#1261, decision 3).
export function useShellWidth(target: Ref<HTMLElement | null>, onWidth: (width: number) => void): void {
  let observer: ResizeObserver | undefined;
  onMounted(() => {
    observer = new ResizeObserver((entries) => {
      for (const entry of entries) onWidth(entry.contentRect.width);
    });
    observer.observe(target.value as HTMLElement);
  });
  onBeforeUnmount(() => observer?.disconnect());
}
