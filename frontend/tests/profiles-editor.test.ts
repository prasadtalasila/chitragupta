import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type stubResizeObserver, unmountAll } from "./helpers";
import { button, choose, stubLanding } from "./landing-dom";
import { add, all, box, CARD, cardServer, field, find, LIST, markdown, MINE, mode, press, pressed, profilesAt, sampleText, save, SAVE, shown, state, submit, terms, type, words } from "./profiles-dom";

let observer: ReturnType<typeof stubResizeObserver>;
let cards: ReturnType<typeof cardServer>;

beforeEach(() => {
  observer = stubLanding();
  cards = cardServer();
});

afterEach(unmountAll);

describe("the card editor", () => {
  it("opens on Sections, with each list's terms and groups, saved", async () => {
    await profilesAt(observer, CARD);
    expect(pressed()).toEqual(["sections"]);
    expect([terms("free"), terms("remind"), terms("explain")]).toEqual([["calculus", "statics"], [], ["broker"]]);
    expect(words('[data-terms="explain"] p')).toEqual(["software"]);
    expect([field("Title").value, field("Reader").value]).toEqual(["Civil engineers", "Builds bridges."]);
    expect(state()).toBe("Saved on disk");
    expect(find("[data-card-editor]").textContent).toContain("content/profiles/readers/cards/mine.md");
    expect(cards.asked.filter((one) => one.path === "/api/profile/card/problems")).toEqual([]);
  });

  it("shows a term added in Sections in Markdown, and one typed there in Sections, neither saved", async () => {
    await profilesAt(observer, CARD);
    await add("free", " surveying ");
    expect([terms("free"), box("free").value]).toEqual([["calculus", "statics", "surveying"], ""]);
    await mode("markdown");
    const typed = MINE.replace("- statics\n", "- statics\n- surveying\n");
    expect(markdown().value).toBe(typed);
    await type(markdown(), typed.replace("- broker\n", "- broker\n- queue\n"));
    await mode("sections");
    expect(terms("explain")).toEqual(["broker", "queue"]);
    await add("remind", "torque");
    await add("explain", "API");
    expect([terms("remind"), terms("explain")]).toEqual([["torque"], ["broker", "queue", "API"]]);
    expect(state()).toBe("Unsaved changes");
    expect([cards.bodies(SAVE), cards.files.mine!.text]).toEqual([[], MINE]);
  });

  it("takes a term out, and gives the focus to the next one, or to the box", async () => {
    await profilesAt(observer, CARD);
    await press(button("Remove calculus from Use freely"));
    expect(terms("free")).toEqual(["statics"]);
    expect(document.activeElement).toBe(button("Remove statics from Use freely"));
    await press(button("Remove statics from Use freely"));
    expect(document.activeElement).toBe(box("free"));
  });

  it("refuses a term a list already holds and says which, and adds one on leaving the box", async () => {
    await profilesAt(observer, CARD);
    await add("free", "BROKER");
    const said = () => document.getElementById(box("free").getAttribute("aria-describedby") ?? "")?.textContent;
    expect(said()).toBe("BROKER is already under Explain at first use. Remove it there first.");
    expect(box("free").value).toBe("BROKER");
    await add("free", "Calculus");
    expect(said()).toBe("Calculus is already here.");
    await type(box("free"), "soil");
    expect(said()).toBeUndefined();
    box("free").dispatchEvent(new Event("change"));
    await shown();
    expect(terms("free")).toEqual(["calculus", "statics", "soil"]);
    await add("free", "  ");
    expect(terms("free")).toHaveLength(3);
  });

  it("takes a bullet's mark off a term, and several pasted lines as several terms", async () => {
    await profilesAt(observer, CARD);
    await add("free", "- soil");
    const paste = async (text: string) => {
      const event = Object.assign(new Event("paste", { bubbles: true, cancelable: true }), { clipboardData: { getData: () => text } });
      box("free").dispatchEvent(event);
      await shown();
      return event.defaultPrevented;
    };
    expect(await paste("one term")).toBe(false);
    await type(box("free"), "clay");
    expect(await paste("- rock\r\n\n* sand\nBroker\n- soil\n")).toBe(true);
    expect(terms("free")).toEqual(["calculus", "statics", "soil", "clay", "rock", "sand"]);
    expect(box("free").value).toBe("");
    expect(words('[data-terms="free"] [role="alert"]')).toEqual(["Broker is already under Explain at first use. Remove it there first. soil is already here."]);
  });

  it("writes each section's own words, and keeps in the box what the card leaves out", async () => {
    await profilesAt(observer, CARD);
    await type(field("Title"), "Bridge builders");
    await type(field("Reader"), "Builds bridges.\n\n");
    expect(field("Reader").value).toBe("Builds bridges.\n\n");
    await type(field("Reader"), "Builds bridges.\n\nAnd roads.");
    await type(field("Wrong beliefs"), "steel never tires\n");
    await type(field("By chapter"), "### One\nNew: tuple.");
    expect(words("[data-screen-heading]")).toEqual(["Bridge builders"]);
    await save();
    expect(cards.files.mine!.text).toBe(`${MINE.replace("# Civil engineers", "# Bridge builders").replace("bridges.\n", "bridges.\n\nAnd roads.\n")}\n## Wrong beliefs\n- steel never tires\n\n## By chapter\n### One\nNew: tuple.\n`);
    expect(words('nav[aria-label="Breadcrumb"] li').at(-1)).toBe("▸Bridge builders");
  });

  it("goes by the file's name while the card has no title", async () => {
    await profilesAt(observer, CARD);
    await type(field("Title"), "");
    expect(words("[data-screen-heading]")).toEqual(["mine"]);
  });

  it.each(["sections", "markdown"] as const)("keeps the file's line ends and its byte-order mark through %s", async (editor) => {
    const own = `\ufeff${MINE.replaceAll("\n", "\r\n")}<!-- mine -->\r\n`;
    cards.files.mine!.text = own;
    await profilesAt(observer, CARD);
    await mode(editor);
    if (editor === "sections") {
      await add("free", "soil");
      await press(button("Remove soil from Use freely"));
      await type(field("Reader"), "Builds roads.");
    } else {
      expect(markdown().value).not.toMatch(/\r|\ufeff/);
      await type(markdown(), markdown().value.replace("bridges", "roads"));
    }
    await save();
    expect(cards.files.mine!.text).toBe(own.replace("bridges", "roads"));
    expect(state()).toBe("Saved on disk");
  });

  it("shows a sample to read alone, with Copy to edit in place of the rest", async () => {
    await profilesAt(observer, `${LIST}/ece`);
    expect(find("[data-card-save]")).toBeNull();
    expect(find("[data-card-delete]")).toBeNull();
    expect(field("Reader").readOnly).toBe(true);
    expect([all("[data-remove-term]"), all("[data-terms] input")]).toEqual([[], []]);
    expect(find('[data-terms="free"]').textContent).not.toContain("No terms");
    await mode("markdown");
    expect(markdown().readOnly).toBe(true);
    expect(markdown().value).toBe(sampleText("ece"));
    await press(button("Copy to edit"));
    await type(find<HTMLInputElement>("#copy-card-name"), "my-ece");
    await submit(find("#copy-card-name"));
    expect(words('nav[aria-label="Breadcrumb"] li').at(-1)).toBe("▸ECE");
    expect(find("[data-card-save]")).not.toBeNull();
  });

  it("says that a sample's list is empty", async () => {
    cards.files.small = { text: MINE, sample: true };
    await profilesAt(observer, `${LIST}/small`);
    expect(find('[data-terms="remind"]').textContent).toContain("No terms.");
  });

  it("keeps the text and the view through a change of width, and a phone's tabs ask nothing", async () => {
    const asks = vi.spyOn(window, "confirm");
    await profilesAt(observer, CARD);
    await mode("markdown");
    await type(markdown(), `${MINE}- unsaved\n`);
    observer.resize(find("body [data-tier]"), 375);
    await shown();
    expect(markdown().value).toBe(`${MINE}- unsaved\n`);
    expect(words('[aria-label="Screens"] [role="tab"]')).toEqual(["Profiles", "View", "Agent"]);
    await choose("Agent");
    await choose("View");
    expect(markdown().value).toBe(`${MINE}- unsaved\n`);
    expect(asks).not.toHaveBeenCalled();
  });
});
