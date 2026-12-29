import { flushPromises } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";

describe("the setup page's entry", () => {
  it("takes the token out of the address before it mounts", async () => {
    const adopt = vi.spyOn(client, "adoptToken");
    vi.spyOn(client, "getPayload").mockRejectedValue(new client.Refusal("no token"));
    document.body.innerHTML = '<div id="app"></div>';
    await import("@/setup/main");
    await flushPromises();
    expect(adopt).toHaveBeenCalledWith(window);
    expect(document.querySelector("#app")!.textContent).toContain("Project setup");
  });
});
