import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import ToggleButton from "@/components/ToggleButton.vue";

const SRC = join(__dirname, "../src");
const PRESSED_BUTTON = /<Button\b(?:[^>"]|"[^"]*")*aria-pressed/;
const OWN_MARK: Readonly<Record<string, string>> = {
  "components/ToggleButton.vue": "the shared toggle itself",
  "citations/PresetButtons.vue": "a preset has a tint and weight of its own",
  "topics/TopicCard.vue": "the label says the state: Pin or Unpin, Open or Close",
  "workspace/AuthorToggles.vue": "the author swatches fill and outline their own square",
};

describe("the shared toggle button", () => {
  it.each([
    [true, "default"],
    [false, "outline"],
  ])("draws and announces pressed %s from the one prop", (pressed, variant) => {
    const { element } = mount(ToggleButton, { props: { pressed }, slots: { default: "Read" } });
    expect(element.getAttribute("aria-pressed")).toBe(String(pressed));
    expect(element.getAttribute("data-variant")).toBe(variant);
    expect(element.classList.contains("font-semibold")).toBe(pressed);
    expect(element.classList.contains("bg-primary")).toBe(pressed);
  });

  it("lets no caller set the look or the state apart from the prop, and passes the rest on", () => {
    const { element } = mount(ToggleButton, {
      props: { pressed: true },
      attrs: { "aria-pressed": "false", variant: "outline", "data-mode": "read", class: "min-h-11" },
    });
    expect(element.getAttribute("aria-pressed")).toBe("true");
    expect(element.getAttribute("data-variant")).toBe("default");
    expect(element.getAttribute("data-mode")).toBe("read");
    expect(element.classList.contains("min-h-11")).toBe(true);
    expect(element.getAttribute("data-size")).toBe("sm");
  });

  it("is what every pressed Button in the webapp is made of", () => {
    const files = (readdirSync(SRC, { recursive: true }) as string[]).map((file) => file.replaceAll("\\", "/")).filter((file) => file.endsWith(".vue"));
    const byHand = files.filter((file) => PRESSED_BUTTON.test(readFileSync(join(SRC, file), "utf-8")));
    expect(byHand.sort()).toEqual(Object.keys(OWN_MARK).sort());
  });
});
