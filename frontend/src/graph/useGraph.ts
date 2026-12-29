import cytoscape, { type Core, type CytoscapeOptions, type EventObject, type Position, type StylesheetJson } from "cytoscape";
import { onBeforeUnmount, onMounted, type Ref, watch } from "vue";

import { reducedMotion } from "@/lib/motion";
import type { Box } from "@/panes/popup";
import { useThemeStore } from "@/stores/theme";

import { findPointerAfresh } from "./pointer";

const GLIDE = 300;

export type Places = ReadonlyMap<string, Position>;

interface Screen {
  host: Readonly<Ref<HTMLElement | null>>;
  // What takes the focus at a press.
  focused: Readonly<Ref<HTMLElement | null>>;
  style(host: HTMLElement): StylesheetJson;
  options: CytoscapeOptions;
  // What a press may choose.
  pressable: string;
  press(event: EventObject): void;
  letGo(): void;
  point(event: EventObject): void;
  leave(): void;
}

// One cytoscape graph for as long as its screen shows. A screen draws in an `onMounted` of its own, after this one's.
export function useGraph(screen: Screen) {
  const { host } = screen;
  const theme = useThemeStore();
  let cy: Core | null = null;
  let arrived = 0;

  const painted = () => screen.style(host.value!);
  const places = (): Places => new Map(cy!.nodes().map((node) => [node.id(), { ...node.position() }]));

  onMounted(() => {
    for (const type of ["pointerenter", "pointerdown"]) host.value!.addEventListener(type, () => findPointerAfresh(cy), { capture: true });
    cy = cytoscape({ container: host.value, style: painted(), autoungrabify: true, ...screen.options });
    cy.on("tap", screen.pressable, (event) => {
      // cytoscape cancels the mouse press that would bring the focus here, where Esc needs it and a closed popup gives it back.
      screen.focused.value!.focus({ preventScroll: true });
      screen.leave();
      screen.press(event);
    });
    cy.on("tap", (event) => {
      if (event.target === cy) screen.letGo();
    });
    cy.on("mouseover", "node", (event) => screen.point(event));
    cy.on("mouseout", "node", () => screen.leave());
  });

  watch(
    () => theme.dark,
    () => cy!.style(painted()),
  );

  onBeforeUnmount(() => {
    window.clearTimeout(arrived);
    // cytoscape tells of a resize 100 ms late, which may be after this.
    cy!.removeAllListeners();
    cy!.destroy();
    cy = null;
  });

  return {
    // Null before the screen is mounted and after it is gone.
    core: () => cy,
    // For `useClearOfPopup`: with its name, then without.
    boxesOf(id: string): Box[] {
      const found = cy!.getElementById(id);
      return found.empty() ? [] : [found.renderedBoundingBox(), found.renderedBoundingBox({ includeLabels: false })];
    },
    // Ends a glide under way and takes everything off; gives where each node was seen last.
    empty(): Places {
      window.clearTimeout(arrived);
      cy!.elements().stop(true);
      const before = places();
      cy!.elements().remove();
      return before;
    },
    // Whether anything moves. `landed` runs once it has, and never where the reader asked for less motion.
    glide(before: Places, landed: () => void): boolean {
      if (reducedMotion()) return false;
      const ends = places();
      const moved = cy!.nodes().filter((node) => {
        const [was, now] = [before.get(node.id()), ends.get(node.id())!];
        return was !== undefined && (was.x !== now.x || was.y !== now.y);
      });
      moved.forEach((node) => {
        node.position({ ...before.get(node.id())! });
        node.animate({ position: { ...ends.get(node.id())! } }, { duration: GLIDE });
      });
      // On a slow machine the glide may not be over.
      arrived = window.setTimeout(() => {
        cy!.nodes().stop(true);
        for (const [id, end] of ends) cy!.getElementById(id).position(end);
        landed();
      }, GLIDE);
      return moved.nonempty();
    },
  };
}
