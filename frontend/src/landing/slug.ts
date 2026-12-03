// A suggestion only: the scope route checks the path the person sends.
export function slugOf(topic: string): string {
  return topic
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60)
    .replace(/-+$/, "");
}

export function suggestedFile(topic: string, suffix: string): string {
  const slug = slugOf(topic);
  return slug ? `content/drafts/${slug}${suffix}` : "";
}
