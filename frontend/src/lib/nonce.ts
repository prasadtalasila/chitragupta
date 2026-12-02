const SLOT = "__CSP_NONCE__";

// The server fills the page's meta per load, and its style-src admits a <style> carrying this nonce.
export function cspNonce(doc: Document): string | undefined {
  const content = doc.querySelector<HTMLMetaElement>('meta[name="csp-nonce"]')?.content;
  return content && content !== SLOT ? content : undefined;
}
