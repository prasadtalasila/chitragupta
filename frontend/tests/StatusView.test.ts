import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import StatusView from "@/views/StatusView.vue";

describe("StatusView", () => {
  beforeEach(() => {
    vi.spyOn(client, "getStatus");
  });

  it("shows 'Connecting' until the server answers, then the project and version", async () => {
    vi.mocked(client.getStatus).mockResolvedValue({ project: "demo", version: "7.0.0" });
    const view = mount(StatusView);
    expect(view.text()).toContain("Connecting");
    await flushPromises();
    expect(view.text()).toContain("Project: demo");
    expect(view.text()).toContain("Version: 7.0.0");
    expect(view.find("h3").text()).toBe("chitragupta webapp");
  });

  it("shows a project name as text, never as markup", async () => {
    vi.mocked(client.getStatus).mockResolvedValue({ project: "<img src=x>", version: "1" });
    const view = mount(StatusView);
    await flushPromises();
    expect(view.find("img").exists()).toBe(false);
    expect(view.text()).toContain("Project: <img src=x>");
  });

  it("says the page has no token", async () => {
    vi.mocked(client.getStatus).mockRejectedValue(new client.Refusal("no token"));
    const view = mount(StatusView);
    await flushPromises();
    expect(view.text()).toContain("This page has no token.");
    expect(view.text()).toContain("chitragupta webapp.");
  });

  it("names the code when the server refuses", async () => {
    vi.mocked(client.getStatus).mockRejectedValue(new client.Refusal("403"));
    const view = mount(StatusView);
    await flushPromises();
    expect(view.text()).toContain("The server refused this page (403).");
  });

  it("treats any other failure as no answer", async () => {
    vi.mocked(client.getStatus).mockRejectedValue(new SyntaxError("not JSON"));
    const view = mount(StatusView);
    await flushPromises();
    expect(view.text()).toContain("The server refused this page (no answer).");
  });

  it("asks again when Refresh is clicked, and replaces a refusal with the status", async () => {
    vi.mocked(client.getStatus).mockRejectedValueOnce(new client.Refusal("503"));
    vi.mocked(client.getStatus).mockResolvedValueOnce({ project: "demo", version: "1" });
    const view = mount(StatusView);
    await flushPromises();
    await view.find("button").trigger("click");
    await flushPromises();
    expect(view.text()).toContain("Project: demo");
    expect(view.text()).not.toContain("refused");
  });

  it("replaces the status with a refusal when a later request fails", async () => {
    vi.mocked(client.getStatus).mockResolvedValueOnce({ project: "demo", version: "1" });
    vi.mocked(client.getStatus).mockRejectedValueOnce(new client.Refusal("401"));
    const view = mount(StatusView);
    await flushPromises();
    await view.find("button").trigger("click");
    await flushPromises();
    expect(view.text()).not.toContain("Project: demo");
    expect(view.text()).toContain("(401)");
  });
});
