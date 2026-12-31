import type { Review } from "./ManualMt5Review";
import ManualMt5Review from "./ManualMt5Review";
import {retainAccountReadings} from '@/lib/mt5-account-readings';
import {assistantEvent} from "@/lib/assistant-events";
import { createPortal } from "react-dom";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { ArrowRight, ChevronRight, Eye, EyeOff, Fingerprint, LockKeyhole, RotateCcw, Server, Settings, X } from "lucide-react";
import { useApp } from "@/context/AppContext";
import BrokerSelect from "@/components/mt5/BrokerSelect";
import { brokers, detectBroker, validateMt5Preview } from "@/lib/brokers";
import { connectMt5Account,readEngineStatus,disconnectMt5Account,readAccountAssignment,readAccountRequests } from "@/lib/mt5-engine";
import {mt5AccountMessage} from "@/lib/mt5-account-messages";
import BrokerLogo from "@/components/mt5/BrokerLogo";
import ConnectedAccountCard from "@/components/mt5/ConnectedAccountCard";
import FloatingField from "@/components/mt5/FloatingField";
import "./MetaTraderTab.css";

const mt5Logo = new URL("../assets/platform/metatrader5.png", import.meta.url).href;
type ConnectionState = "submitted" | "submissionError" | "idle" | "connecting" | "provisioning" | "unverified" | "verified";
interface SavedAccount { login: string; server: string }

export default function MetaTraderTab({ backgroundHost, backgroundImage }: { backgroundHost: HTMLElement | null; backgroundImage: string }) {
  const { eaName, clientToken, activeTab, accentColor } = useApp();
  const [review,setReview]=useState<Review | null>(null);
  useEffect(()=>{setReview(null);},[clientToken]);
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [server, setServer] = useState("");
  const [selectedBroker,setSelectedBroker]=useState("");
  const [assignment,setAssignment]=useState<{id:string;login:string;server:string;broker:string;accountMode:"demo"|"live"|"auto";state?:string}|null>(null);
  const requestKey=useRef<string|null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [state, setState] = useState<ConnectionState>("idle");
  const [error, setError] = useState("");
  const [saved, setSaved] = useState<SavedAccount | null>(null);
  const [savedError, setSavedError] = useState(false);
  const [engine,setEngine]=useState<any>(null);
  const [engineSession, setEngineSession] = useState<string | null>(null);
  const [restoreAttempt, setRestoreAttempt] = useState(0);
  const [backgroundFailed, setBackgroundFailed] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const connectButton = useRef<HTMLButtonElement>(null);
  const accountControls = useRef<HTMLElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const restoreFocus = useRef(false);
  const broker = brokers.find(b=>b.id===selectedBroker) ?? detectBroker(server);
  const [reviews, setReviews] = useState<Review[]>([]);
  useEffect(() => { setReviews([]); }, [clientToken]);
  const matchingReview = reviews.find(row => row.broker === selectedBroker &&
    row.login === String(Number(login.trim())) && row.server.toLowerCase() === server.trim().toLowerCase());
  const reconnect = Boolean(selectedBroker && login && server && (
    (saved && engineSession === clientToken && saved.login === login.trim() && saved.server === server.trim() && engine?.account?.broker === selectedBroker) ||
    (assignment?.state === "awaiting_verification" && assignment.login === login.trim() && assignment.server === server.trim() && assignment.broker === selectedBroker)
  ));
  const [savingReview, setSavingReview] = useState(false);
  const modalOpen = state !== "idle";
  const knownAccount = clientToken && engineSession === clientToken
    && engine?.connection && engine?.account?.storedConnected !== false
    && saved && /^\d+$/.test(saved.login) && String(engine?.account?.login) === saved.login
    && engine?.account?.server === saved.server ? saved : null;
  const verifiedAccount=knownAccount&&engine?.connection?.verified===true&&!savedError?knownAccount:null;

  useEffect(() => { setBackgroundFailed(false); }, [backgroundImage]);
  // Read-only restoration: a saved account is never treated as verified live auth.
  useEffect(() => {
    let cancelled = false;
    if(engineSession!==clientToken){setSaved(null);setEngine(null);}
    setSavedError(false);
    setAssignment(null);
    const statusController=new AbortController();
    if(clientToken && activeTab==="metatrader") void readEngineStatus(clientToken,statusController.signal).then(data=>{if(!cancelled){setEngine((previous:any)=>retainAccountReadings(previous,data,engineSession===clientToken));setEngineSession(clientToken);if(data.account?.login&&data.account?.server)setSaved({login:String(data.account.login),server:data.account.server});}}).catch(()=>{if(!cancelled)setSavedError(true);});
    if(clientToken && activeTab==="metatrader") void readAccountRequests(clientToken,statusController.signal).then(jobs=>{
      if(cancelled)return;
      const pending=jobs.find((job:any)=>["queued","provisioning","awaiting_verification","review_required"].includes(job.state));
      if(pending)setAssignment({id:pending.id,login:pending.login,server:pending.server,broker:pending.broker,accountMode:pending.accountMode,state:pending.state});
    }).catch(()=>{});
    return () => { cancelled = true;statusController.abort(); };
  }, [clientToken, restoreAttempt,activeTab]);

  useEffect(() => {
    if (!verifiedAccount || activeTab !== "metatrader") return;
    const refresh = () => {
      if (!document.hidden) setRestoreAttempt(value => value + 1);
    };
    document.addEventListener("visibilitychange", refresh);
    return () => document.removeEventListener("visibilitychange", refresh);
  }, [verifiedAccount, activeTab]);

  const closeConnection = () => {
    controller.current?.abort();
    setState("idle");
    setPassword("");
    setShowPassword(false);
    restoreFocus.current = true;
  };
  useEffect(() => () => { controller.current?.abort(); }, []);
  useEffect(() => {
    // These tabs stay mounted. Cancel when leaving or losing the client session.
    if (activeTab !== "metatrader" || !clientToken) {
      controller.current?.abort();
      setState("idle");
      setPassword("");
      setShowPassword(false);
    }
  }, [activeTab, clientToken]);
  useEffect(() => {
    if (modalOpen) closeButton.current?.focus({ preventScroll: true });
    else if (restoreFocus.current) {
      if (activeTab === "metatrader") connectButton.current?.focus({ preventScroll: true });
      restoreFocus.current = false;
    }
  }, [modalOpen, activeTab, state]);

  const runAttempt = async () => {
    if (!clientToken || state === "connecting") return;
    controller.current?.abort();
    const attempt = new AbortController();
    controller.current = attempt;
    const secret=password;
    const reviewOnly = !reconnect && !(matchingReview?.status === "verified" && secret);
    setSavingReview(reviewOnly);
    setPassword("");
    setShowPassword(false);
    setState("connecting");
    if (reviewOnly) {
      const details = {broker:selectedBroker, login:String(Number(login.trim())), server:server.trim()};
      const timeout = setTimeout(()=>attempt.abort("timeout"), 15000);
      try {
        const response = await fetch("/api/app/manual-mt5", {
          method:"POST", headers:{"Content-Type":"application/json"},
          body:JSON.stringify(details), signal:attempt.signal, cache:"no-store",
        });
        if (!response.ok) {
          setError(response.status===401 || response.status===403 ? "Check your app access and sign in again." :
            response.status===400 ? "Check your account number and server." :
            "We could not save your account details. Please try again.");
          setState("submissionError");
          return;
        }
        const row: Review = await response.json();
        if (!row?.id || row.login!==details.login || row.broker!==details.broker ||
            row.server.toLowerCase()!==details.server.toLowerCase() ||
            !["pending","provisional","verified"].includes(row.status)) throw Error();
        if (attempt.signal.aborted) return;
        setReview(row);
        setState("submitted");
      } catch {
        if (controller.current===attempt && (!attempt.signal.aborted || attempt.signal.reason==="timeout")) {
          setError("Save unconfirmed. Check your account status before retrying.");
          setState("submissionError");
        }
      } finally { clearTimeout(timeout); }
      return;
    }
    assistantEvent({type:"mt5-start",broker:broker?.name || "your broker",server:server.trim()});
    try {
      requestKey.current??=crypto.randomUUID();
      const data=await connectMt5Account({login:login.trim(),server:server.trim(),password:secret,broker:selectedBroker,requestAssignment:false,requestKey:requestKey.current},clientToken,attempt.signal);
      if(attempt.signal.aborted)return;
      setReview(null);
      if(data.status==="provisioning"){
        setAssignment({id:data.provisioning.id,login:login.trim(),server:server.trim(),broker:data.provisioning.broker,accountMode:data.provisioning.accountMode,state:data.provisioning.state});setState("provisioning");return;
      }
      if(!attempt.signal.aborted){requestKey.current=null;setSaved({login:String(data.login),server:data.server});setState("verified");setRestoreAttempt(v=>v+1);}
    } catch (failure) {
      if (!attempt.signal.aborted) { setError(mt5AccountMessage(failure)); setState("unverified"); assistantEvent({type:"mt5-unverified"}); }
    }
  };
  useEffect(()=>{
    if(!assignment || state!=="provisioning" || !clientToken || activeTab!=="metatrader")return;
    const abort=new AbortController();let timer:ReturnType<typeof setTimeout>|undefined;const deadline=Date.now()+480000;
    async function poll(){
      try{
        const job=await readAccountAssignment(assignment!.id,clientToken!,abort.signal);
        if(abort.signal.aborted)return;
        if(job.login!==assignment!.login || job.server!==assignment!.server || job.broker!==assignment!.broker || (assignment!.accountMode!=='auto'&&job.accountMode!==assignment!.accountMode))throw Error("Assignment identity mismatch");
        if(job.state==="connected"){
          const status=await readEngineStatus(clientToken!,abort.signal);
          if(abort.signal.aborted)return;
          if(status.connection?.verified!==true || String(status.account?.login)!==assignment!.login || status.account?.server!==assignment!.server || status.account?.broker!==assignment!.broker || status.connection?.mode!==job.accountMode)throw Error("Fresh account status unavailable");
          setEngine(status);setEngineSession(clientToken);setSaved({login:assignment!.login,server:assignment!.server});setState("verified");setAssignment(null);requestKey.current=null;return;
        }
        if(!["queued","provisioning"].includes(job.state)){
          if(job.state==="awaiting_verification"){
            setLogin(assignment!.login);setServer(assignment!.server);setSelectedBroker(assignment!.broker);requestKey.current=null;
          }
          setError(job.state==="awaiting_verification"?"Your account is ready for confirmation. Re-enter your MT5 details to finish connecting.":mt5AccountMessage(job.errorCode));setAssignment(current=>current?{...current,state:job.state}:current);setState("unverified");return;
        }
      }catch{if(abort.signal.aborted)return;}
      if(Date.now()>=deadline){setError("Your connection is still pending. Check its status before trying again.");setState("unverified");return;}
      timer=setTimeout(()=>void poll(),5000);
    }
    void poll();return()=>{abort.abort();clearTimeout(timer);};
  },[assignment,state,clientToken,activeTab]);

  const connect = (event: React.FormEvent) => {
    event.preventDefault();
    if(!selectedBroker){document.querySelector<HTMLButtonElement>(".mt5-broker-trigger")?.focus();return;}
    const message = validateMt5Preview(login, password, server, reconnect);
    if (message || !clientToken) { setError(message || "Sign in to manage your MT5 connection."); return; }
    setError("");
    void runAttempt();
  };

  return (
    <>
      {backgroundHost && createPortal(
        <div className="mt5-screen mt5-background-layer" data-state={state} data-connected-card={!!verifiedAccount || undefined}
          style={{ "--mt5-accent": accentColor } as CSSProperties}>
          {!backgroundFailed && <img className="mt5-mentor-background" src={backgroundImage} alt="" onError={() => setBackgroundFailed(true)} />}
          <div className="mt5-background-shade" />
        </div>, backgroundHost)}
    <section className="mt5-screen" aria-label="MT5 Connections" data-state={state}
      style={{ "--mt5-accent": accentColor } as CSSProperties}>
      <div className="mt5-content" inert={modalOpen} data-connected-card={!!verifiedAccount || undefined}>
        <header className="mt5-topline"><span>EA HOST</span><p className="mt5-mentor-name">{eaName}</p></header>
        {knownAccount ? (
          <div className="mt5-connected-presentation">
            <div className="mt5-connected-status">
              <span role="status">{verifiedAccount?"MT5 Connected":"MT5 status unconfirmed"}</span>
              <button type="button" aria-label="Account settings" aria-controls="mt5-account-controls"
                onClick={() => accountControls.current?.focus()}>
                <Settings size={18} aria-hidden="true" />
              </button>
            </div>
            <ConnectedAccountCard
              key={JSON.stringify([knownAccount.login, knownAccount.server])}
              login={knownAccount.login}
              server={knownAccount.server}
              broker={engine.connection.broker ?? engine.account.broker}
              artwork={backgroundImage}
              balance={engine.connection.balance}
              profit={engine.connection.profit}
              leverage={engine.connection.leverage}
              currency={engine.connection.currency}
            />
            <img className="mt5-connected-platform" src={mt5Logo} alt="MetaTrader 5" width="60" height="60" />
            <h2>MT5 Login Details</h2>
          </div>
        ) : <div className="mt5-intro">
          <img className="mt5-platform-logo" src={mt5Logo} alt="MetaTrader 5" width="60" height="60" />
          <h2>Your Trading World</h2>
          <p>Your account. Your broker. One connection.</p>
        </div>}

        <form className="mt5-form" onSubmit={connect}>
          <BrokerSelect value={selectedBroker} onChange={value=>{setSelectedBroker(value);setPassword("");setShowPassword(false);setError("");requestKey.current=null;}} disabled={activeTab!=="metatrader"||modalOpen} />
          <FloatingField id="mt5-login" label="MT5 Account Number" icon={Fingerprint}>
            <input id="mt5-login" inputMode="numeric" type="text" autoComplete="off" maxLength={32}
              value={login} onChange={e => {setLogin(e.target.value);requestKey.current=null;}} placeholder="Enter account number" required />
          </FloatingField>
          <FloatingField id="mt5-password" label="Password" icon={LockKeyhole}>
            <input id="mt5-password" type={showPassword ? "text" : "password"} autoComplete="off"
              value={password} onChange={e => {setPassword(e.target.value);requestKey.current=null;}} placeholder="MT5 account password" required={reconnect} />
            <button type="button" className="mt5-eye" aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword} onClick={() => setShowPassword(v => !v)}>
              {showPassword ? <EyeOff size={19} /> : <Eye size={19} />}
            </button>
          </FloatingField>
          <FloatingField id="mt5-server" label="Server" icon={Server}>
            <input id="mt5-server" type="text" autoCapitalize="none" autoCorrect="off" spellCheck={false} autoComplete="off" maxLength={256}
              value={server} onChange={e => {setServer(e.target.value);requestKey.current=null;}} placeholder="Exact server shown by your broker" required />
          </FloatingField>
          {!reconnect && <p className="mt5-availability-note">Passwords are used only for verified sign-in. New submissions save only your broker, account number and server.</p>}
          {error && <p className="mt5-form-error" role="alert">{error}</p>}
          <button ref={connectButton} type="submit" className="mt5-connect-button"><span>Connect MT5</span><ArrowRight size={18} /></button>
          {clientToken && activeTab==="metatrader" && <ManualMt5Review key={clientToken} submitted={review} onRows={setReviews} connected={verifiedAccount || null}/>}
        </form>
        {(saved || savedError || assignment) && <aside ref={accountControls} id="mt5-account-controls" tabIndex={knownAccount ? -1 : undefined} aria-label={knownAccount ? "MT5 account settings" : undefined} className={`mt5-saved-account ${verifiedAccount?"mt5-status-connected":"mt5-status-disconnected"}`}>
          {assignment&&<><span>{assignment.state==="awaiting_verification"?"Confirm your account":["queued","provisioning"].includes(assignment.state??"")?"Connection pending":"Connection needs attention"}</span><p>#{assignment.login} <ChevronRight size={12} /> {assignment.server}</p><button type="button" onClick={()=>{setError("");setState("provisioning");}}>Check connection</button></>}
          {saved ? <><span>{verifiedAccount ? "Account connected" : knownAccount?"Connection unconfirmed":"Account not connected"}</span><p>#{saved.login} <ChevronRight size={12} /> {saved.server}</p><small>{verifiedAccount ? "Your MT5 account confirmed this connection." : knownAccount?"Last verified values. Refresh to check your connection.":"Refresh to check your connection."}</small><button type="button" onClick={()=>setRestoreAttempt(v=>v+1)}>Refresh status</button><button type="button" onClick={()=>{setLogin(saved.login);setServer(saved.server);setSelectedBroker(engine?.account?.broker||"");requestKey.current=null;setState("idle");}}>Reconnect</button><button type="button" onClick={async()=>{try{if(!clientToken)throw Error("Session required");await disconnectMt5Account(clientToken);setSaved(null);setEngine(null);setRestoreAttempt(v=>v+1);}catch{setError("Disconnect could not be confirmed.");}}}>Disconnect</button></> : !assignment ? <><p>Your account details are currently unavailable.</p><button type="button" onClick={() => setRestoreAttempt(v => v + 1)}>Retry loading details</button></> : null}
        </aside>}
      </div>

      {modalOpen && <div className="mt5-connection-screen" role="dialog" aria-modal="true" aria-labelledby="mt5-dialog-title"
        aria-describedby={state !== "connecting" ? "mt5-dialog-description" : undefined} onKeyDown={event => {
          if (event.key === "Escape") { event.preventDefault(); closeConnection(); }
          if (event.key === "Tab") {
            const buttons = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>("button"));
            const first = buttons[0]; const last = buttons[buttons.length - 1];
            if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
            else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
          }
        }}>
        <button ref={closeButton} className="mt5-modal-close" type="button" aria-label={state === "connecting" ? "Cancel connection" : "Close connection details"} onClick={closeConnection}><X size={20} /></button>
        <div className="mt5-connection-content">
          <div className="mt5-broker-stage">
            <div className="mt5-broker-float"><div className="mt5-broker-reveal"><BrokerLogo key={broker?.id ?? "unknown"} broker={broker} /></div></div>
          </div>
          {(state === "connecting" || state === "provisioning") && <div className="mt5-small-spinner" role="status" aria-label="Connecting" />}
          {state==="submitted" ? <span className="mt5-live-indicator is-connected">Account #{review?.login} saved</span> : state!=="submissionError"&&state!=="connecting"&&state!=="provisioning"&&<span className={`mt5-live-indicator ${state==="verified"?"is-connected":"is-disconnected"}`}>{state==="verified"?"Account connected":"Not connected"}</span>}
          <div aria-live="polite" aria-atomic="true">
            <h3 id="mt5-dialog-title">{state === "submitted" ? (review?.status==="verified" ? "Manually verified" : review?.status==="provisional" ? "Provisionally approved" : "Awaiting mentor verification") : state==="submissionError" ? "Check submission" : state === "connecting" ? (savingReview ? "Saving account details…" : "Connecting to MT5...") : state === "provisioning" ? "Preparing your account connection" : state === "verified" ? "Connected Successfully" : "Unable to connect"}</h3>
            {state === "provisioning" && <p id="mt5-dialog-description">We are connecting your account. You can close this screen and check its status here later. Trading will not start automatically.</p>}
            {state === "verified" && <p id="mt5-dialog-description">Your MT5 account is connected. Copy trading remains paused.</p>}
            {state === "submitted" && <p id="mt5-dialog-description">{review?.status === "verified" ? "Manual verification complete. This does not activate trading." : "Trading has not started."}</p>}
            {(state === "unverified" || state === "submissionError") && <>
              <p id="mt5-dialog-description">{error || "We could not confirm your account connection. Check your details or contact support."}</p>
              <div className="mt5-result-actions">
                <button type="button" onClick={closeConnection}><RotateCcw size={15} /> Review account details</button>
                <button type="button" onClick={closeConnection}>Close</button>
              </div>
            </>}
          </div>
        </div>
      </div>}
    </section>
    </>
  );
}
