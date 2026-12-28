// Pages forwards the browser Origin while the upstream Host belongs to the API.
// Keep legacy domains under deployment control so they can be retired safely.
export function allowedAuthOrigin(origin: string | undefined) {
  if (!origin || origin === "null") return false;
  return [
    "https://eahost.co.za",
    "https://www.eahost.co.za",
    process.env.PUBLIC_WEBSITE_ORIGIN,
    ...(process.env.AUTH_ALLOWED_ORIGINS || "").split(","),
  ].some((value) => {
    if (!value) return false;
    try {
      const url = new URL(value);
      return (
        ["https:", "http:"].includes(url.protocol) && url.origin === origin
      );
    } catch {
      return false;
    }
  });
}

export function corsOrigin(
  origin: string | undefined,
  done: (error: Error | null, allowed: boolean) => void,
) {
  done(null, allowedAuthOrigin(origin));
}
