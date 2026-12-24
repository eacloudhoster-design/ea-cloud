const support = "mailto:eacloudhoster@gmail.com";

export default function AppAccessDeactivated({ onLogout }: { onLogout: () => void }) {
  return (
    <main style={{ minHeight: "100dvh", display: "grid", placeItems: "center", background: "#07070b", color: "white", padding: 24 }}>
      <section aria-labelledby="access-title" style={{ maxWidth: 390, textAlign: "center", padding: "36px 20px", borderRadius: 24, background: "#121119", border: "1px solid #ffffff1a" }}>
        <div style={{ color: "#c4b5fd", fontSize: 12, letterSpacing: 3, fontWeight: 700 }}>EA CLOUD</div>
        <h1 id="access-title" style={{ fontSize: 23, fontWeight: 700, margin: "18px 0 12px" }}>App Access Deactivated</h1>
        <p style={{ color: "#d4d4d8", fontSize: 15, lineHeight: 1.65 }}>
          Your app access has been deactivated. Please contact support at{" "}
          <a style={{ color: "#c4b5fd", overflowWrap: "anywhere" }} href={support}>eacloudhoster@gmail.com</a>{" "}
          to reactivate your app access.
        </p>
        <a href={support} style={{ display: "block", color: "white", background: "#6d28d9", borderRadius: 12, padding: 13, fontWeight: 600, marginTop: 24 }}>Contact Support</a>
        <button type="button" onClick={() => location.reload()} style={{ display: "block", margin: "18px auto 0", color: "#c4b5fd" }}>Check access again</button>
        <button type="button" onClick={onLogout} style={{ marginTop: 18, color: "#d4d4d8" }}>Back to sign in</button>
      </section>
    </main>
  );
}
