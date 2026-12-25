// Customer origins only. Execution profiles pin PUBLIC_WEBSITE_ORIGIN separately.
export const customerOrigins = ["https://eahost.co.za", "https://eacloudhoster.online"];

export function browserOrigins(kind: "auth" | "privacy" = "auth") {
  const extra = kind === "auth" ? process.env.AUTH_ALLOWED_ORIGINS : process.env.PRIVACY_ALLOWED_ORIGINS;
  const configured = process.env.PUBLIC_WEBSITE_ORIGIN ||
    (kind === "privacy" ? "https://ea-cloud-website.pages.dev" : "");
  return [...customerOrigins, configured, ...(extra || "").split(",")]
    .map(value => value.trim()).filter(Boolean);
}

export function websiteUrl(path: "/admin/login" | "/ea-app/") {
  // Switch email links only after the custom hostname and certificate are ready.
  const selected = process.env.CUSTOMER_WEBSITE_ORIGIN?.trim();
  const base = selected && customerOrigins.includes(selected)
    ? selected : process.env.PUBLIC_WEBSITE_ORIGIN || "https://ea-cloud-website.pages.dev";
  return new URL(path, base).href;
}

export function allowCorsOrigin(origin: string | undefined, done: (err: Error | null, allowed: boolean) => void) {
  done(null, !!origin && (browserOrigins().includes(origin) || browserOrigins("privacy").includes(origin)));
}
