import { describe, expect, it } from "vitest";

import { ageOf } from "@/landing/age";
import { GENRES, genreLabel } from "@/landing/genres";
import { slugOf, suggestedFile } from "@/landing/slug";

const NOW = Date.parse("2026-12-03T12:00:00Z");

describe("slugOf", () => {
  it.each([
    ["Digital twins for engineers", "digital-twins-for-engineers"],
    ["  Spaces   between  ", "spaces-between"],
    ["Café résumé naïve", "cafe-resume-naive"],
    ["C++ & Rust: a 2026 view!", "c-rust-a-2026-view"],
    ["", ""],
    ["!!!", ""],
    ["日本語", ""],
  ])("turns %j into %j", (topic, slug) => {
    expect(slugOf(topic)).toBe(slug);
  });

  it("cuts a long topic at sixty characters without a trailing hyphen", () => {
    const slug = slugOf("word ".repeat(30));
    expect(slug.length).toBeLessThanOrEqual(60);
    expect(slug.endsWith("-")).toBe(false);
  });

  it("suggests a file under content/drafts with the genre's suffix, and none for an empty topic", () => {
    expect(suggestedFile("Twin state", ".tex")).toBe("content/drafts/twin-state.tex");
    expect(suggestedFile("   ", ".md")).toBe("");
  });
});

describe("ageOf", () => {
  it.each([
    [null, "never"],
    ["not a time", "at an unknown time"],
    ["2026-12-03T12:00:30Z", "just now"],
    ["2026-12-03T11:59:30Z", "just now"],
    ["2026-12-03T11:55:00Z", "5 min ago"],
    ["2026-12-03T09:00:00Z", "3h ago"],
    ["2026-12-01T12:00:00Z", "2d ago"],
    ["2026-10-01T12:00:00Z", "2 mo ago"],
    ["2024-11-01T12:00:00Z", "2 y ago"],
  ])("says %j was %s", (iso, said) => {
    expect(ageOf(iso, NOW)).toBe(said);
  });

  it("reads the clock when not given a time", () => {
    expect(ageOf(new Date().toISOString())).toBe("just now");
  });
});

describe("the genres", () => {
  it("lists six cards, a thesis chapter in LaTeX and the rest in Markdown", () => {
    expect(GENRES.map((genre) => genre.id)).toEqual(["survey", "thesis-chapter", "textbook-chapter", "tutorial", "deep-research", "digest"]);
    expect(GENRES.filter((genre) => genre.suffix === ".tex").map((genre) => genre.id)).toEqual(["thesis-chapter"]);
  });

  it("names a genre by its label, an unknown one by its id, and none as such", () => {
    expect(genreLabel("deep-research")).toBe("Deep research");
    expect(genreLabel("research-paper")).toBe("research-paper");
    expect(genreLabel(null)).toBe("No genre recorded");
  });
});
