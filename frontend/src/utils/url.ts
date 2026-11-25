/**
 * Return the URL only when it uses an http(s) scheme with a host.
 *
 * External source URLs come from imported data and user/administrator input.
 * Rendering them without a scheme check would allow `javascript:` and other
 * active schemes to run in the page, so every external link goes through this
 * helper.
 */
export function safeExternalUrl(value: string | null | undefined): string | null {
  if (!value) return null;
  const trimmed = value.trim();
  if (!trimmed) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return null;
    if (!parsed.hostname) return null;
    return parsed.toString();
  } catch {
    return null;
  }
}
