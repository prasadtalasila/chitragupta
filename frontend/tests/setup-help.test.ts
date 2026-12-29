import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";
import { RouterView } from "vue-router";

import * as client from "@/api/client";
import SetupHelp from "@/setup/SetupHelp.vue";
import { helpRouter } from "@/setup/router";

afterEach(() => {
  document.body.innerHTML = "";
});

describe("the setup page's help", () => {
  it("opens the configuration reference on the right and closes again", async () => {
    const read = vi.spyOn(client, "getAssetText").mockResolvedValue('<h1 id="help-configuration">Configuration</h1>');
    const router = helpRouter();
    const wrapper = mount(SetupHelp, { attachTo: document.body, global: { plugins: [router] } });
    await router.isReady();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    await wrapper.find("button").trigger("click");
    await flushPromises();
    await nextTick();
    await flushPromises();
    expect(read).toHaveBeenCalledWith("help/config.html");
    expect(document.querySelector('[role="dialog"]')!.textContent).toContain("Configuration");
    await router.replace({ path: "/", query: { help: "other" } });
    await flushPromises();
    expect(read).toHaveBeenLastCalledWith("help/other.html");
    const close = [...document.querySelectorAll('[role="dialog"] button')].find((found) => found.textContent?.includes("Close"))!;
    close.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    await flushPromises();
    expect(router.currentRoute.value.query.help).toBeUndefined();
    wrapper.unmount();
  });
});

describe("the setup page's route", () => {
  it("renders nothing of its own", async () => {
    const router = helpRouter();
    const wrapper = mount(RouterView, { global: { plugins: [router] } });
    await router.isReady();
    await flushPromises();
    expect(wrapper.text()).toBe("");
  });
});
