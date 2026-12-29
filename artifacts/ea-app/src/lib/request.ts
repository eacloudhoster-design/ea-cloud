import type { FailureCategory } from "./startup-diagnostics";
export class ApiRequestError extends Error {
  code: string;
  category: FailureCategory;
  retryable: boolean;
  status?: number;
  retryAfterMs: number;
  requestId?: string;
  upstreamStatus?: number;
  reason?: string;
  constructor(
    message: string,
    code: string,
    category: FailureCategory,
    retryable: boolean,
    status?: number,
    retryAfterMs = 0,
    requestId?: string,
    upstreamStatus?: number,
    reason?: string,
  ) {
    super(message);
    this.name = "ApiRequestError";
    Object.assign(this, {
      code,
      category,
      retryable,
      status,
      retryAfterMs,
      requestId,
      upstreamStatus,
      reason,
    });
    this.code = code;
    this.category = category;
    this.retryable = retryable;
    this.retryAfterMs = retryAfterMs;
  }
}
const botReasons:Record<string,string>={
 BOT_STATE_CHANGED:"A previous command or settings change is still being reconciled. Check status before starting again.",
 DEPLOYMENT_EXECUTION_DISABLED:"Trading is disabled in this deployment. Account connection does not authorize execution; an approved execution deployment is required.",
 ACCOUNT_NOT_CONNECTED:"No verified MT5 account is linked. Connect your own account first.",
 WORKER_ASSIGNMENT_REQUIRED:"This account has no assigned authoritative worker. Request provisioning from the MT5 account screen.",
 ACCOUNT_DISCONNECTED:"Your MT5 account is disconnected. Reconnect and verify it on the MT5 screen.",
 PROVISIONING_PENDING:"Worker assignment is pending or requires review. Check provisioning status; do not submit a duplicate request.",
 ACCOUNT_VERIFICATION_UNAVAILABLE:"Your MT5 account could not be verified. Refresh its connection status.",
 GATEWAY_UNAVAILABLE:"The MT5 gateway is unavailable. Check service status before retrying; your broker password is not the diagnosed cause.",
 GATEWAY_NOT_CONFIGURED:"The private gateway routing or service authentication is not configured. The application operator must correct it.",
 GATEWAY_AUTHORIZATION_FAILED:"The gateway rejected EA Host's service credentials. The application operator must review gateway authentication.",
 MENTOR_AUTHORIZATION_REQUIRED:"Your mentor has not approved an effective copy allocation. Ask your mentor to review your account policy.",
 READ_ONLY_ACCOUNT:"Your account connection is read-only. Trading activation is not authorized.",
 EMERGENCY_STOP_ACTIVE:"An emergency stop is active. Execution remains blocked pending authorized safety review.",
 RECOVERY_HOLD:"The worker requires reconciliation review. Do not retry uncertain orders or clear safety holds.",
 WORKER_EXECUTION_DISABLED:"The assigned worker has not authorized execution. Account connection alone cannot enable trading.",
 STATUS_UNAVAILABLE:"Bot status could not be verified. Refresh status before submitting another command.",
};
export function botActivationMessage(reason:unknown){return typeof reason==="string"&&Object.hasOwn(botReasons,reason)?botReasons[reason]:null;}
const known: Record<string, [FailureCategory, string]> = {
  EXECUTION_NOT_APPROVED:["authorization","Bot activation was rejected. Check MT5 verification, worker assignment, mentor authorization and deployment restrictions; refresh status."],
  PROVISIONING_NOT_CONFIGURED: ["configuration", "New account provisioning is not enabled on this service. Your existing account is unchanged."],
  MT5_REVIEW_UNAVAILABLE: ["backend", "Verification could not be saved. Please try again later."],
  PROVISIONING_STORAGE_UNAVAILABLE: ["backend", "The assignment request could not be confirmed. Refresh provisioning status before submitting again."],
  PROVISIONING_ALREADY_PENDING: ["configuration", "An account request is already pending. Check its status below."],
  OWNERSHIP_CONFIRMATION_REQUIRED: ["authorization", "Confirm that you own or are authorized to connect this account."],
  ACCOUNT_NOT_ASSIGNED: ["configuration", "This account has no assigned MT5 worker. Request your own MT5 connection below, then connect after provisioning is verified."],
  ACCOUNT_PROOF_REJECTED: ["authorization", "The account details do not match its assigned worker. Check the account number, password and exact broker server."],
  MT5_SESSION_UNAVAILABLE: ["backend", "The assigned MT5 terminal could not verify this account. It may be offline or its session authorization may be unavailable."],
  MT5_GATEWAY_NOT_CONFIGURED: ["configuration", "EA Host's private MT5 gateway routing or authentication is not configured. Your account has not been connected."],
  MT5_GATEWAY_AUTH_REJECTED: ["configuration", "The MT5 gateway rejected EA Host's service authentication. This is not a broker-password error."],
  MT5_GATEWAY_TIMEOUT: ["backend", "The MT5 gateway timed out. Check assignment status before submitting again."],
  UNSUPPORTED_ACCOUNT_CONFIGURATION: ["configuration", "This broker or account mode needs an approved compatible terminal profile. No account was connected or assigned."],
  MT5_GATEWAY_UNAVAILABLE: ["backend", "The MT5 gateway could not be reached. Check connection status before trying again."],
  MT5_BINDING_UNVERIFIED: ["backend", "The terminal did not provide valid account identity evidence. Connection remains unverified."],
  BROKER_BINDING_MISMATCH: ["authorization", "The verified account belongs to a different broker. Check your broker selection."],
  DATABASE_NOT_READY: [
    "database",
    "The service is temporarily unavailable. EA Host will retry automatically.",
  ],
  API_BACKEND_NOT_CONFIGURED: [
    "configuration",
    "The API backend is not configured correctly. Please contact support.",
  ],
  API_UPSTREAM_UNREACHABLE: [
    "backend",
    "The API backend cannot be reached. EA Host will retry automatically.",
  ],
  API_UPSTREAM_UNAVAILABLE: [
    "backend",
    "The API backend is temporarily unavailable. EA Host will retry automatically.",
  ],
  API_UPSTREAM_HTML: [
    "configuration",
    "The API returned a webpage instead of app data. Please check the API deployment.",
  ],
  SESSION_STORAGE_SCHEMA_UNAVAILABLE: [
    "configuration",
    "The session database schema is unavailable. Please contact support; your login has not been erased.",
  ],
  SESSION_STORAGE_UNAVAILABLE: [
    "database",
    "Session verification is temporarily unavailable. EA Host will retry automatically.",
  ],
  SESSION_CHECK_UNAVAILABLE: [
    "database",
    "Session verification is temporarily unavailable. EA Host will retry automatically.",
  ],
  SESSION_BACKEND_FAILURE: [
    "backend",
    "The service could not complete this startup request. EA Host will retry automatically.",
  ],
};
export function protocolError(message: string) {
  return new ApiRequestError(
    message,
    "API_INVALID_RESPONSE",
    "protocol",
    true,
    200,
    30000,
  );
}
// One bounded request, including response body. Only the startup recovery controller retries GETs.
export async function requestJson(
  url: string,
  init: RequestInit = {},
  timeoutMs = 20000,
): Promise<any> {
  const controller = new AbortController();
  let timer: ReturnType<typeof setTimeout> | undefined;
  const abort = () => controller.abort();
  const cancelled = () => new DOMException("Request cancelled", "AbortError");
  if (init.signal?.aborted) throw cancelled();
  init.signal?.addEventListener("abort", abort, { once: true });
  let rejectAbort: (() => void) | undefined;
  try {
    return await Promise.race([
      (async () => {
        let response: Response;
        try {
          response = await fetch(url, {
            ...init,
            credentials: init.credentials || "same-origin",
            signal: controller.signal,
            cache: "no-store",
          });
        } catch {
          if (controller.signal.aborted) throw cancelled();
          throw new ApiRequestError(
            "The network connection failed. Reconnect to resume EA Host.",
            "API_NETWORK_FAILED",
            "network",
            true,
          );
        }
        if (!response.ok) {
          let payload: any;
          try {
            payload = await response.json();
          } catch {
            /* Status remains authoritative. */
          }
          const state = response.status;
          if (state === 403 && payload?.code === "APP_ACCESS_DEACTIVATED") {
            window.dispatchEvent(new Event("ea:access-deactivated"));
            throw new ApiRequestError(payload.error, payload.code, "authorization", false, state);
          }
          const reason=typeof payload?.reason==="string"&&botActivationMessage(payload.reason)?payload.reason:undefined;
          const definition: [FailureCategory,string]|undefined = reason ? ["authorization",botActivationMessage(reason)!] : typeof payload?.code === "string" ? known[payload.code] : undefined;
          const requestId =
            response.headers?.get("cf-ray") ||
            response.headers?.get("x-request-id");
          const retry = response.headers?.get("retry-after");
          const seconds = retry ? Number(retry) : NaN;
          const retryAfterMs =
            Math.min(
              60000,
              Math.max(
                0,
                Number.isFinite(seconds)
                  ? seconds * 1000
                  : retry
                    ? Date.parse(retry) - Date.now()
                    : 0,
              ),
            ) || 0;
          const auth = state === 401,
            forbidden = state === 403;
          throw new ApiRequestError(
            auth
              ? "Your session has expired. Please sign in again."
              : forbidden
                ? "Access was denied. Please check your account permissions."
                : definition?.[1] ||
                  (state === 404
                    ? "The app and API versions do not match. Please contact support."
                    : state === 429
                      ? "The service is receiving too many requests. EA Host will retry shortly."
                      : "The service is temporarily unavailable. EA Host will retry automatically."),
            auth
              ? "AUTH_REQUIRED"
              : forbidden
                ? "ACCESS_DENIED"
                : definition
                  ? payload.code
                  : `HTTP_${state}`,
            auth
              ? "authentication"
              : forbidden
                ? "authorization"
                : definition?.[0] || (state === 429 ? "rate_limit" : "backend"),
            definition?.[0] !== "configuration" &&
              ([408, 425, 429].includes(state) ||
                (state >= 500 && state <= 599)),
            state,
            Math.max(
              retryAfterMs,
              definition?.[0] === "configuration" ? 30000 : 0,
            ),
            requestId && /^[a-zA-Z0-9_-]{1,80}$/.test(requestId)
              ? requestId
              : undefined,
            Number.isInteger(payload?.upstreamStatus) &&
              payload.upstreamStatus >= 400 &&
              payload.upstreamStatus <= 599
              ? payload.upstreamStatus
              : undefined,
            reason,
          );
        }
        try {
          return await response.json();
        } catch {
          if (controller.signal.aborted) throw cancelled();
          throw protocolError(
            "The service returned an invalid response. Please retry.",
          );
        }
      })(),
      new Promise<never>((_, reject) => {
        timer = setTimeout(() => {
          reject(
            new ApiRequestError(
              "The connection took too long. EA Host will retry automatically.",
              "API_TIMEOUT",
              "timeout",
              true,
            ),
          );
          controller.abort();
        }, timeoutMs);
        // Also settle callers even if a browser/fetch fixture ignores cancellation.
        rejectAbort = () => reject(cancelled());
        init.signal?.addEventListener("abort", rejectAbort, { once: true });
      }),
    ]);
  } finally {
    clearTimeout(timer);
    init.signal?.removeEventListener("abort", abort);
    if (rejectAbort) init.signal?.removeEventListener("abort", rejectAbort);
  }
}
