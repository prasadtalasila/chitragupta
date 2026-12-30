import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useAgentStore } from "@/stores/agent";
import { useProfileStore } from "@/stores/profile";

import { type stubResizeObserver, unmountAll } from "./helpers";
import { button, stubLanding } from "./landing-dom";
import { all, cardServer, find, LIST, press, profilesAt, sampleText, shown, submit, turnEnds, type, words } from "./profiles-dom";

let observer: ReturnType<typeof stubResizeObserver>;
let cards: ReturnType<typeof cardServer>;

beforeEach(() => {
  observer = stubLanding();
  cards = cardServer();
});

afterEach(unmountAll);

const rowOf = (name: string) => find(`[data-card-row="${name}"]`);
const inRow = (name: string) => [...rowOf(name).querySelectorAll<HTMLElement>("button, a")].map((found) => found.getAttribute("aria-label") ?? found.textContent!.trim());
const name = () => find<HTMLInputElement>("#copy-card-name");

describe("the list of reader cards", () => {
  it("is what Profiles opens, in the bar's own place, under Readers, Cards alone", async () => {
    const { router } = await profilesAt(observer, "/profiles");
    expect(router.currentRoute.value.path).toBe(LIST);
    expect(words("[data-screen-heading]")).toEqual(["Reader cards"]);
    expect(find('[data-places] [aria-current="page"]').textContent!.trim()).toBe("Profiles");
    expect(words('nav[aria-label="Breadcrumb"] li')).toEqual(["Readers", "▸Cards"]);
    expect(words('nav[aria-label="Profiles"] h3')).toEqual(["Readers"]);
    expect(words('nav[aria-label="Profiles"] a')).toEqual(["CardsWhat a draft is read with"]);
  });

  it("says whose each card is, offers Edit on the author's and Copy to edit on a sample", async () => {
    await profilesAt(observer, LIST);
    expect(words("thead th")).toEqual(["Card", "Reader", "Whose"]);
    expect(words("[data-whose]")).toEqual(["sample", "yours"]);
    expect(inRow("mine")).toEqual(["Civil engineers", "Edit Civil engineers"]);
    expect(inRow("ece")).toEqual(["ECE", "Copy to edit ECE"]);
    expect(rowOf("mine").textContent).toContain("Builds bridges.");
    await press(rowOf("mine").querySelectorAll<HTMLElement>("a")[1]!);
    expect(words("[data-screen-heading]")).toEqual(["Civil engineers"]);
    expect(words('nav[aria-label="Breadcrumb"] li')).toEqual(["Readers", "▸Cards", "▸Civil engineers"]);
  });

  it("counts a card's problems, says that one hides a sample, and shows what the core notes", async () => {
    cards.files.mine!.text = "# Mine\nstray\n";
    cards.files.other = { text: "# Other\n## Reader\nx\nstray\n", sample: false };
    await profilesAt(observer, LIST);
    expect(words("[data-card-problems]")).toEqual(["2 problems", "1 problem"]);
    const { cards: rows } = useProfileStore();
    useProfileStore().$patch({ cards: rows!.map((row) => ({ ...row, hides_sample: row.name === "mine" })), notes: ["odd: it is a symlink"] });
    await shown();
    expect(rowOf("mine").textContent).toContain("hides the sample of the same name");
    expect(rowOf("other").textContent).not.toContain("hides");
    expect(find("[data-card-list]").textContent).toContain("odd: it is a symlink");
  });

  it("says why it could not be read, and keeps the cards it had", async () => {
    const failing = () => cards.refusal("The folder cannot be read.", 422, "refused");
    cards.fail["/api/profile/card/list"] = failing;
    await profilesAt(observer, LIST);
    expect(words('[data-card-list] [role="alert"]')).toEqual(["The folder cannot be read."]);
    expect(all("[data-card-row]")).toHaveLength(0);
    await turnEnds();
    expect(words('[data-card-list] [role="alert"]')).toEqual([]);
    cards.fail["/api/profile/card/list"] = failing;
    await turnEnds();
    expect(all("[data-card-row]")).toHaveLength(2);
  });

  it("shows a card an agent wrote, once its turn ends", async () => {
    await profilesAt(observer, LIST);
    cards.files.physics = { text: sampleText("cs"), sample: false };
    await turnEnds();
    expect(all("[data-card-row]").map((row) => row.dataset.cardRow)).toEqual(["ece", "mine", "physics"]);
  });

  it("is cards, not a table, in the tabs of a phone", async () => {
    await profilesAt(observer, LIST, 375);
    expect(words('[aria-label="Screens"] [role="tab"]')).toEqual(["Profiles", "View", "Agent"]);
    expect(find('[aria-label="Screens"] [aria-selected="true"]').textContent!.trim()).toBe("View");
    expect(find("[data-card-list] table")).toBeNull();
    expect(inRow("mine")).toEqual(["Civil engineers", "Edit Civil engineers"]);
    expect(rowOf("ece").closest('[data-tier="narrow"]')).not.toBeNull();
    await press(rowOf("ece").querySelector("button")!);
    expect(find("[data-copy-card]")).not.toBeNull();
  });

  it("folds its menu to an icon that opens it again", async () => {
    await profilesAt(observer, LIST, 1024);
    expect(find('nav[aria-label="Profiles"]')).toBeNull();
    await press(find('[data-group-icon="readers"]'));
    const drawer = find('[role="dialog"]');
    expect(drawer.textContent).toContain("Readers");
    await press(drawer.querySelector<HTMLElement>('[data-view-id="cards"]')!);
    expect(find('nav[aria-label="Profiles"]')).toBeNull();
  });
});

describe("Copy to edit", () => {
  async function asking() {
    const mounted = await profilesAt(observer, LIST);
    await press(rowOf("ece").querySelector("button")!);
    return mounted;
  }

  it.each(["", "Mine", "-a", "a--b", "a b", "a".repeat(41)])("keeps Create off for the name %j, and says what a name is", async (typed) => {
    await asking();
    if (typed) await type(name(), typed);
    expect(button("Create").disabled).toBe(true);
    expect(find("[data-copy-card]").textContent).toContain("The copy keeps that title until you change it in its Title box.");
    expect(name().getAttribute("aria-invalid")).toBe(String(typed !== ""));
    expect(document.getElementById(button("Create").getAttribute("aria-describedby")!)!.textContent).toContain("Lower-case letters");
    await submit(name());
    expect(cards.bodies("/api/profile/card/copy")).toEqual([]);
  });

  it("says in the server's words that a name is in use, until it is changed", async () => {
    await asking();
    await type(name(), "mine");
    await submit(name());
    expect(words('[data-copy-card] [role="alert"]')).toEqual(["`mine` is already the name of a card. Choose another name."]);
    expect(cards.bodies("/api/profile/card/copy")).toEqual([]);
    await type(name(), "mine-2");
    expect(find('[data-copy-card] [role="alert"]')).toBeNull();
  });

  it("makes the copy and opens it", async () => {
    const { router } = await asking();
    await type(name(), "my-ece");
    await submit(name());
    expect(cards.bodies("/api/profile/card/copy")).toEqual([{ name: "ece", new_name: "my-ece", expect: "0".repeat(64) }]);
    expect(router.currentRoute.value.path).toBe(`${LIST}/my-ece`);
    expect(find("[data-copy-card]")).toBeNull();
    expect(find("[data-card-save]")).not.toBeNull();
    expect(words('nav[aria-label="Breadcrumb"] li').at(-1)).toBe("▸ECE");
  });

  it("says why the server refused it, and starts afresh when it is opened again", async () => {
    await asking();
    cards.fail["/api/profile/card/copy"] = () => cards.refusal("The disk is full.", 422, "refused");
    await type(name(), "my-ece");
    await submit(name());
    expect(words('[data-copy-card] [role="alert"]')).toEqual(["The disk is full."]);
    await press(button("Cancel"));
    await press(rowOf("ece").querySelector("button")!);
    expect(name().value).toBe("");
    expect(find('[data-copy-card] [role="alert"]')).toBeNull();
  });
});

describe("New card…", () => {
  const reader = () => find<HTMLTextAreaElement>('[data-new-card] [name="reader"]');

  it("fills the agent's box with the reader and the skill, and sends nothing", async () => {
    await profilesAt(observer, LIST);
    await press(button("New card…"));
    expect(document.activeElement).toBe(reader());
    expect(button("Ask agent to write it").disabled).toBe(true);
    await type(reader(), "A second-year physics student.\nNever programmed. ");
    await submit(reader());
    const agent = useAgentStore();
    expect(agent.draftText).toBe("Write a new reader card with the reader-card-writer skill.\nThe reader: A second-year physics student.\nNever programmed.");
    expect([agent.history, agent.sending]).toEqual([[], false]);
    expect(find("[data-new-card]")).toBeNull();
  });

  it("closes on Cancel and on its own button", async () => {
    await profilesAt(observer, LIST);
    await press(button("New card…"));
    await press(button("Cancel"));
    expect(find("[data-new-card]")).toBeNull();
    await press(button("New card…"));
    expect(button("New card…").getAttribute("aria-expanded")).toBe("true");
    await press(button("New card…"));
    expect(find("[data-new-card]")).toBeNull();
    expect(vi.mocked(fetch).mock.calls.map(([at]) => String(at))).not.toContain("/api/agent/prompt");
  });
});
