import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

describe("cn", () => {
  it("joins classes and lets a later utility win over an earlier one", () => {
    expect(cn("px-2", false, "px-4", ["font-bold"])).toBe("px-4 font-bold");
  });
});

describe("Button", () => {
  it("renders a button with the default variant and its slot", () => {
    const button = mount(Button, { slots: { default: "Go" } });
    expect(button.element.tagName).toBe("BUTTON");
    expect(button.text()).toBe("Go");
    expect(button.classes()).toContain("bg-primary");
    expect(button.attributes("data-slot")).toBe("button");
  });

  it.each(["default", "destructive", "outline", "secondary", "ghost", "link"] as const)(
    "applies the %s variant",
    (variant) => {
      const button = mount(Button, { props: { variant } });
      expect(button.attributes("data-variant")).toBe(variant);
      expect(button.attributes("class")).toBe(cn(buttonVariants({ variant })));
    },
  );

  it.each(["default", "xs", "sm", "lg", "icon", "icon-xs", "icon-sm", "icon-lg"] as const)(
    "applies the %s size",
    (size) => {
      const button = mount(Button, { props: { size } });
      expect(button.attributes("data-size")).toBe(size);
      expect(button.attributes("class")).toBe(cn(buttonVariants({ size })));
    },
  );

  it("renders as another element and merges a caller's class", () => {
    const link = mount(Button, { props: { as: "a", class: "px-9" } });
    expect(link.element.tagName).toBe("A");
    expect(link.classes()).toContain("px-9");
    expect(link.classes()).not.toContain("px-4");
  });
});

describe("Card", () => {
  it.each([
    [Card, "card", "DIV"],
    [CardHeader, "card-header", "DIV"],
    [CardTitle, "card-title", "H3"],
    [CardContent, "card-content", "DIV"],
    [CardFooter, "card-footer", "DIV"],
  ] as const)("renders its slot, data-slot %#, and a caller's class", (part, slot, tag) => {
    const wrapper = mount(part, { props: { class: "mt-9" }, slots: { default: "inside" } });
    expect(wrapper.element.tagName).toBe(tag);
    expect(wrapper.attributes("data-slot")).toBe(slot);
    expect(wrapper.classes()).toContain("mt-9");
    expect(wrapper.text()).toBe("inside");
  });
});
