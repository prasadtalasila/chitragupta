import { mount } from "@vue/test-utils";
import { injectConfigProviderContext } from "reka-ui";
import { afterEach, describe, expect, it } from "vitest";
import { defineComponent, h } from "vue";
import { createMemoryHistory, createRouter } from "vue-router";

import App from "@/App.vue";
import { cspNonce } from "@/lib/nonce";

function meta(content: string | null): void {
  document.head.innerHTML = content === null ? "" : `<meta name="csp-nonce" content="${content}">`;
}

afterEach(() => void (document.head.innerHTML = ""));

describe("cspNonce", () => {
  it("reads this page load's nonce from the page's meta", () => {
    meta("Ab3_-x9");
    expect(cspNonce(document)).toBe("Ab3_-x9");
  });

  it.each([null, "", "__CSP_NONCE__"])("has none when the meta is %j", (content) => {
    meta(content);
    expect(cspNonce(document)).toBeUndefined();
  });
});

it("hands the page's nonce to reka-ui, which labels the styles it injects with it", async () => {
  meta("n0nce");
  const Probe = defineComponent({
    setup() {
      const context = injectConfigProviderContext();
      return () => h("p", String(context.nonce?.value));
    },
  });
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: "/", component: Probe }] });
  await router.push("/");
  await router.isReady();
  const wrapper = mount(App, { global: { plugins: [router], stubs: { AppShell: Probe } } });
  expect(wrapper.text()).toBe("n0nce");
  wrapper.unmount();
});
