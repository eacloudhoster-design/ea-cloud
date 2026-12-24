import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import "./StartupSplash.css";

import { eaLogo } from "@/lib/branding";

// Halved total: 1s entrance + 3.3s trace + unchanged 100ms glow/300ms crossfade.
export const STARTUP_DURATION_MS = 4700;
const ENTRANCE_MS = 1000;
const TRACE_MS = 3300;
const FINAL_GLOW_MS = 100;
const CROSSFADE_MS = 300;
type Phase = "entrance" | "tracing" | "glowing" | "fading" | "done";

/** A presentation layer: initialization and the existing app stay mounted below. */
export default function StartupSplash({ ready, children, onComplete, connectionStatus }: { ready: boolean; children: ReactNode; onComplete?: () => void; connectionStatus?: ReactNode }) {
  const imageRef = useRef<HTMLImageElement>(null);
  const [started, setStarted] = useState(false);
  const [phase, setPhase] = useState<Phase>("entrance");
  const [traceComplete, setTraceComplete] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const fallback = window.setTimeout(() => { if (!cancelled) setStarted(true); }, 5000);
    // A cold image must not consume the entrance. A failed image must not trap
    // a usable app; still retain the readiness gate and presentation timeline.
    imageRef.current!.decode().catch(() => {}).then(() => {
      window.clearTimeout(fallback);
      if (!cancelled) setStarted(true);
    });
    return () => { cancelled = true; window.clearTimeout(fallback); };
  }, []);

  // Keep the existing splash duration while the app initializes.
  useEffect(() => {
    if (!started || phase !== "tracing" || traceComplete) return;
    const timer = window.setTimeout(() => setTraceComplete(true), TRACE_MS);
    return () => window.clearTimeout(timer);
  }, [started, phase, traceComplete]);

  useEffect(() => {
    if (traceComplete && ready && phase === "tracing") setPhase("glowing");
  }, [traceComplete, ready, phase]);

  // Readiness changes must not restart the entrance clock (or its CSS timeline).
  const canAdvance = phase !== "glowing" || ready;
  useEffect(() => {
    if (!canAdvance) return;
    if (!started || phase === "tracing" || phase === "done") return;
    const next: Record<"entrance" | "glowing" | "fading", [Phase, number]> = {
      entrance: ["tracing", ENTRANCE_MS],
      glowing: ["fading", FINAL_GLOW_MS],
      // Transitionend owns removal; this fallback handles cancelled transitions.
      fading: ["done", CROSSFADE_MS + 100],
    };
    const [nextPhase, delay] = next[phase];
    const timer = window.setTimeout(() => setPhase(nextPhase), delay);
    return () => window.clearTimeout(timer);
  }, [started, phase, canAdvance]);

  // Report completion only after the latest transition has removed the splash.
  useEffect(() => { if (phase === "done") onComplete?.(); }, [phase, onComplete]);

  const revealing = phase === "fading" || phase === "done";
  const timing = {
    "--ea-entrance-duration": `${ENTRANCE_MS}ms`,
    "--ea-trace-duration": `${TRACE_MS}ms`,
    "--ea-final-glow-duration": `${FINAL_GLOW_MS}ms`,
    "--ea-crossfade-duration": `${CROSSFADE_MS}ms`,
  } as CSSProperties;
  return <>
    <div className="ea-startup-home" style={timing} data-visible={revealing} inert={!revealing} aria-hidden={!revealing}>
      {children}
    </div>
    {phase !== "done" && <div className="ea-startup" data-ready={ready} data-started={started} data-phase={phase}
      style={timing} role="status" aria-label="Starting EA Host"
      onTransitionEnd={event => {
        if (phase === "fading" && event.target === event.currentTarget && event.propertyName === "opacity") setPhase("done");
      }}>
      <div className="ea-startup-mark" aria-hidden="true">
        <div className="ea-startup-artwork">
          <img ref={imageRef} src={eaLogo} alt="" decoding="sync" fetchPriority="high" />
        </div>
      </div>
      {traceComplete && !ready && connectionStatus && <div style={{position:"absolute", left:0, right:0, bottom:"max(32px, env(safe-area-inset-bottom))", margin:"0 auto", maxWidth:430}}>{connectionStatus}</div>}
    </div>}
  </>;
}
