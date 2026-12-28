import { assistantEvent } from "@/lib/assistant-events";
import {
  ApiRequestError,
  botActivationMessage,
  requestJson,
} from "@/lib/request";
import { useEffect, useRef, useState } from "react";
type View = {
  running: boolean;
  requested: boolean;
  confirmed: boolean;
  error: string | null;
  transitioning?: boolean;
  commandId?: string;
  timedOut?: boolean;
  validUntil?: number;
};
type Session = {
  token: string;
  version: number;
  snapshot: View | null;
  queue: Promise<void>;
  pending: number;
  intent?: boolean;
  reading?: boolean;
  since?: number;
  abort: AbortController;
};
const unknown: View = {
  running: false,
  requested: false,
  confirmed: false,
  error: null,
};
/** Commands are serialized; only read-back/acknowledged backend evidence changes status. */
export function useBotStatus(token: string | null, enabled: boolean) {
  const session = useRef<Session | null>(null);
  const [state, setState] = useState({
    ...unknown,
    token: null as string | null,
    pending: false,
  });
  const read = async (current: Session, value?: boolean): Promise<View> => {
    const sent = Date.now();
    const data = await requestJson(
      "/api/app/trading-controls",
      {
        method: value === undefined ? "GET" : "PATCH",
        headers: {
          ...(value === true && current.snapshot?.commandId
            ? { "X-EA-Expected-Bot-Command": current.snapshot.commandId }
            : {}),
          Authorization: `Bearer ${current.token}`,
          ...(value === undefined
            ? {}
            : { "Content-Type": "application/json" }),
        },
        ...(value === undefined
          ? {}
          : { body: JSON.stringify({ copyingEnabled: value }) }),
        signal: current.abort.signal,
      },
      value === undefined ? 8000 : 12000,
    );
    if (
      typeof data?.copyingEnabled !== "boolean" ||
      (data.botRunning === true && data.copyingEnabled !== true)
    )
      throw Error("Unconfirmed backend state");
    const runtime = data.executionSession;
    const requested = data.copyingRequested ?? data.copyingEnabled;
    if (
      typeof requested !== "boolean" ||
      (runtime &&
        data.botRunning === true &&
        (runtime.state !== "active" || !requested))
    )
      throw Error("Inconsistent execution status");
    const transitioning = [
      "start_requested",
      "starting",
      "stop_requested",
      "stopping",
    ].includes(runtime?.state);
    const age = Number.isFinite(runtime?.ageMs)
      ? Math.max(0, runtime.ageMs)
      : 0;
    if (transitioning) {
      if (
        !current.snapshot?.transitioning ||
        current.snapshot.commandId !== runtime.commandId ||
        current.snapshot.requested !== requested
      )
        current.since = sent;
      current.since = Math.min(current.since ?? sent, sent - age);
    } else current.since = undefined;
    const timedOut =
      transitioning && Date.now() - (current.since ?? sent) >= 90000;
    const validUntil =
      runtime?.state === "active"
        ? sent +
          Math.max(0, Math.min(15000 - age, runtime.remainingMs ?? 15000))
        : undefined;
    const confirmed =
      !transitioning &&
      (validUntil === undefined || validUntil > Date.now()) &&
      (data.botStatusConfirmed ??
        (data.copyingEnabled === false ||
          typeof data.botRunning === "boolean"));
    const error =
      botActivationMessage(data.activation?.reason) ??
      (timedOut
        ? "The controller has not confirmed this command in 90 seconds. It may still complete. Refresh status or contact support."
        : !confirmed && !transitioning
          ? "Execution status is unconfirmed. Checking the worker heartbeat."
          : null);
    return {
      requested,
      transitioning,
      commandId: runtime?.commandId,
      timedOut,
      validUntil,
      running: data.botRunning === true && confirmed,
      confirmed,
      error,
    };
  };
  const refresh = async (current: Session) => {
    if (current.pending || current.reading || session.current !== current)
      return;
    current.reading = true;
    const version = ++current.version;
    try {
      const view = await read(current);
      if (
        session.current === current &&
        current.version === version &&
        !current.pending
      ) {
        const prior = current.snapshot;
        current.snapshot = view;
        setState({ ...view, token: current.token, pending: false });
        if (prior?.transitioning && !view.transitioning && view.confirmed) {
          if (view.error)
            assistantEvent({
              type: "bot-failed",
              enabled: prior.requested,
              message: view.error,
            });
          else if (!view.requested || view.running)
            assistantEvent({ type: "bot-saved", enabled: view.requested });
        }
      }
    } catch {
      if (
        session.current === current &&
        current.version === version &&
        !current.pending
      ) {
        const view = {
          ...(current.snapshot ?? unknown),
          confirmed: false,
          running: false,
          timedOut: true,
          error:
            "Bot status unavailable. Checking again automatically. No command was repeated.",
        };
        current.snapshot = view;
        setState({ ...view, token: current.token, pending: false });
      }
    } finally {
      current.reading = false;
    }
  };
  useEffect(() => {
    if (!enabled || !token) {
      session.current = null;
      return;
    }
    const current: Session = {
      token,
      version: 0,
      snapshot: null,
      queue: Promise.resolve(),
      pending: 0,
      abort: new AbortController(),
    };
    session.current = current;
    setState({ ...unknown, token, pending: false });
    void refresh(current);
    let lastPeriodic = Date.now();
    const tick = (force = false) => {
      const view = current.snapshot,
        now = Date.now();
      if (
        view?.running &&
        view.validUntil !== undefined &&
        now >= view.validUntil &&
        !current.pending
      ) {
        current.snapshot = {
          ...view,
          running: false,
          confirmed: false,
          error: "Worker heartbeat expired. Checking status.",
        };
        setState({ ...current.snapshot, token, pending: false });
      }
      const interval =
        view?.transitioning && !view.timedOut
          ? 1500
          : !view?.confirmed || view.validUntil !== undefined
            ? 5000
            : 30000;
      if (!document.hidden && (force || now - lastPeriodic >= interval)) {
        lastPeriodic = now;
        void refresh(current);
      }
    };
    const visible = () => tick(true);
    const timer = setInterval(tick, 500);
    window.addEventListener("focus", visible);
    document.addEventListener("visibilitychange", visible);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", visible);
      document.removeEventListener("visibilitychange", visible);
      current.abort.abort();
      if (session.current === current) session.current = null;
    };
  }, [token, enabled]);
  const setBotRunning = (requested: boolean) => {
    const current = session.current;
    if (!current || current.token !== token || !enabled) return;
    if (current.pending && (requested || current.intent === requested)) return;
    if (
      !current.pending &&
      requested &&
      (!current.snapshot?.confirmed ||
        current.snapshot.requested ||
        current.snapshot.running)
    ) {
      void refresh(current);
      return;
    }
    if (
      !current.pending &&
      current.snapshot?.transitioning &&
      current.snapshot.requested === requested
    )
      return;
    current.intent = requested;
    const version = ++current.version;
    current.pending++;
    assistantEvent({ type: "bot-request", enabled: requested });
    if (requested) window.dispatchEvent(new Event("ea:open-trading-activity"));
    setState((old) => ({
      ...old,
      pending: true,
      requested,
      transitioning: true,
      timedOut: false,
      confirmed: false,
      running: false,
      error: null,
    }));
    current.queue = current.queue.then(async () => {
      if (session.current !== current) return;
      try {
        const view = await read(current, requested);
        if (session.current !== current) return;
        current.snapshot = view;
        if (version === current.version) {
          if (view.transitioning) {
            setState({
              ...view,
              token: current.token,
              pending: false,
              error:
                view.error ??
                "The execution controller is processing your request. Status will refresh automatically.",
            });
            return;
          }
          const accepted =
            view.confirmed &&
            view.requested === requested &&
            (!requested || view.running);
          const message =
            view.error ??
            (accepted
              ? null
              : "The backend did not confirm the requested bot state. Refresh status.");
          setState({
            ...view,
            token: current.token,
            pending: false,
            error: message,
          });
          assistantEvent(
            accepted
              ? { type: "bot-saved", enabled: requested }
              : { type: "bot-failed", enabled: requested, message: message! },
          );
        }
      } catch (error) {
        if (session.current !== current || version !== current.version) return;
        const rejection =
          error instanceof ApiRequestError &&
          (error.reason ||
            error.category === "authentication" ||
            error.category === "authorization")
            ? error.message
            : null;
        setState((old) => ({
          ...old,
          pending: false,
          timedOut: true,
          error:
            rejection ??
            "Acknowledgement unavailable. Checking status without repeating the command.",
        }));
        // Read only. Never replay a Start/Stop POST/PATCH after rejection or lost acknowledgement.
        let view: View;
        try {
          view = await read(current);
          current.snapshot = view;
        } catch {
          view = {
            ...(current.snapshot ?? unknown),
            requested,
            transitioning: true,
            timedOut: true,
            running: false,
            confirmed: false,
          };
          current.snapshot = view;
        }
        if (
          !rejection &&
          !view.timedOut &&
          view.transitioning &&
          view.requested === requested &&
          session.current === current &&
          version === current.version
        ) {
          setState({ ...view, token: current.token, pending: false });
          return;
        }
        const message =
          rejection === null
            ? view.confirmed
              ? "The command response was unavailable. Current status was refreshed from the backend; no command was retried."
              : "The command outcome is unconfirmed. Refresh status before retrying."
            : rejection;
        if (session.current === current && version === current.version) {
          setState({
            ...view,
            token: current.token,
            pending: false,
            error: message,
          });
          assistantEvent({ type: "bot-failed", enabled: requested, message });
        }
      } finally {
        current.pending--;
        if (!current.pending) current.intent = undefined;
      }
    });
  };
  const current = enabled && state.token === token;
  return {
    botRunning: !!(current && state.confirmed && state.running),
    botRequested: current && state.requested,
    botStatusConfirmed: !!(current && state.confirmed),
    botPending: !!(
      current &&
      !state.timedOut &&
      (state.pending || state.transitioning)
    ),
    botError: current ? state.error : null,
    setBotRunning,
    refreshBotStatus: () => {
      if (session.current) void refresh(session.current);
    },
  };
}
