import { type FormEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { type CoffeeConfig, type FeedbackKind, supportApi } from "../api";

/* Public beta pieces shared by the public site and the signed-in app: the badge, the banner, the
 * feedback form and the optional ₹90 "buy me a coffee" through Razorpay Checkout. The dialogs are
 * mounted once (main.tsx) and opened from anywhere with openFeedback() / openCoffee(). */

const FEEDBACK_EVENT = "gc:open-feedback";
const COFFEE_EVENT = "gc:open-coffee";
export const openFeedback = () => window.dispatchEvent(new Event(FEEDBACK_EVENT));
export const openCoffee = () => window.dispatchEvent(new Event(COFFEE_EVENT));

let coffeeCfg: Promise<CoffeeConfig | null> | null = null;

/** The contribution settings, fetched once per page load; null when contributions are off. */
export function useCoffee(): CoffeeConfig | null {
  const [cfg, setCfg] = useState<CoffeeConfig | null>(null);
  useEffect(() => {
    coffeeCfg ??= supportApi.coffee().then((c) => (c.enabled ? c : null)).catch(() => null);
    let live = true;
    coffeeCfg.then((c) => live && setCfg(c));
    return () => {
      live = false;
    };
  }, []);
  return cfg;
}

export function BetaBadge() {
  return <span className="beta-badge" title="Green Computer is in public beta">Public beta</span>;
}

const BANNER_KEY = "gc-beta-banner-hidden";

export function BetaBanner() {
  const [hidden, setHidden] = useState(() => {
    try {
      return localStorage.getItem(BANNER_KEY) === "1";
    } catch {
      return false;
    }
  });
  if (hidden) return null;
  return (
    <div className="beta-banner" role="region" aria-label="Public beta">
      <p>Green Computer is currently in Public Beta. We're continuously improving the platform and would love your feedback.</p>
      <button type="button" className="beta-banner-cta" onClick={openFeedback}>Share Feedback</button>
      <button type="button" className="beta-banner-close" aria-label="Hide this notice" onClick={() => {
        setHidden(true);
        try {
          localStorage.setItem(BANNER_KEY, "1");
        } catch {
          /* storage unavailable: hidden for this page only */
        }
      }}>×</button>
    </div>
  );
}

/** A small "Buy me a coffee" item for a navigation bar; nothing when contributions are off. */
export function CoffeeNavItem({ className = "" }: { className?: string }) {
  const cfg = useCoffee();
  if (!cfg) return null;
  return (
    <button type="button" className={`coffee-nav ${className}`} onClick={openCoffee}>
      <span aria-hidden>☕</span> Buy me a coffee
    </button>
  );
}

/** The footer's short note with the contribution button; nothing when contributions are off. */
export function CoffeeFooter() {
  const cfg = useCoffee();
  if (!cfg) return null;
  return (
    <div className="coffee-foot">
      <p><strong>Buy me a coffee <span aria-hidden>☕</span></strong> Enjoying Green Computer? Support independent development and help us keep improving the platform.</p>
      <button type="button" className="primary" onClick={openCoffee}>Buy Me a Coffee - ₹90</button>
    </div>
  );
}

/** A native modal dialog: focus moves in and back, Escape closes it, the page behind is inert. */
function Modal({ open, onClose, labelledBy, children }: { open: boolean; onClose: () => void; labelledBy: string; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const wantOpen = useRef(open);
  useEffect(() => {
    wantOpen.current = open;
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  // The browser fires "close" a moment after the dialog shuts. Pass it on only when the person closed it
  // (Escape) while we still wanted it open. A late event from our own close, arriving after the coffee
  // dialog has already reopened to show the payment result, must not shut it again.
  const closedByBrowser = () => {
    if (wantOpen.current && !ref.current?.open) onClose();
  };
  return (
    <dialog ref={ref} className="gc-dialog" aria-labelledby={labelledBy} onClose={closedByBrowser}
      onClick={(e) => e.target === ref.current && onClose()}>
      {/* Contents exist only while open, so a closed dialog adds no second "Email" field to the page. */}
      {open && (
        <div className="gc-dialog-body">
          <button type="button" className="gc-dialog-x" aria-label="Close" onClick={onClose}>×</button>
          {children}
        </div>
      )}
    </dialog>
  );
}

const KINDS: [FeedbackKind, string][] = [
  ["bug", "Bug Report"],
  ["feature", "Feature Request"],
  ["performance", "Performance Issue"],
  ["ui", "UI/UX Suggestion"],
  ["general", "General Feedback"],
];

function FeedbackDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [kind, setKind] = useState<FeedbackKind>("general");
  const [message, setMessage] = useState("");
  const [rating, setRating] = useState<number | null>(null);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [website, setWebsite] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState<{ id: string; message: string } | null>(null);

  const close = () => {
    onClose();
    if (done) {
      setDone(null);
      setMessage("");
      setRating(null);
    }
    setError("");
  };
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (message.trim().length < 10) {
      setError("Please describe your feedback in at least 10 characters.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      setDone(await supportApi.feedback({ kind, message, rating, name, email, website, page: window.location.hash.slice(0, 200) }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Your feedback could not be sent. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={open} onClose={close} labelledBy="fb-title">
      <h2 id="fb-title">Share feedback</h2>
      {done ? (
        <div role="status">
          <p className="ok-note">{done.message}</p>
          <p className="muted">Reference: {done.id}</p>
          <div className="gc-dialog-actions"><button type="button" className="primary" onClick={close}>Close</button></div>
        </div>
      ) : (
        <form onSubmit={submit} noValidate>
          <p className="muted">Bugs, ideas and rough edges all help. Name and email are optional; add an email only if you'd like a reply.</p>
          <label className="gc-field">Type of feedback
            <select value={kind} onChange={(e) => setKind(e.target.value as FeedbackKind)}>
              {KINDS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
          <div className="gc-field">
            <label htmlFor="fb-message">Feedback</label>
            <textarea id="fb-message" required minLength={10} maxLength={4000} rows={5} value={message} onChange={(e) => setMessage(e.target.value)}
              placeholder="What happened, what you expected, or what you'd like to see" aria-describedby="fb-count" />
            <small id="fb-count" className="muted">{message.length} / 4000</small>
          </div>
          <fieldset className="gc-rating">
            <legend>Rating (optional)</legend>
            {[1, 2, 3, 4, 5].map((n) => (
              <label key={n}>
                <input type="radio" name="fb-rating" value={n} checked={rating === n} onChange={() => setRating(n)} /> {n}
              </label>
            ))}
            {rating !== null && <button type="button" className="link" onClick={() => setRating(null)}>Clear</button>}
          </fieldset>
          <div className="gc-two">
            <label className="gc-field">Name (optional)
              <input maxLength={80} value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" />
            </label>
            <label className="gc-field">Email (optional)
              <input type="email" maxLength={254} value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
            </label>
          </div>
          <label className="gc-hp" aria-hidden="true">Website
            <input tabIndex={-1} autoComplete="off" value={website} onChange={(e) => setWebsite(e.target.value)} />
          </label>
          {error && <p className="err-note" role="alert">{error}</p>}
          <div className="gc-dialog-actions">
            <button type="button" onClick={close}>Cancel</button>
            <button type="submit" className="primary" disabled={busy}>{busy ? "Sending…" : "Submit Feedback"}</button>
          </div>
        </form>
      )}
    </Modal>
  );
}

interface RazorpayResponse {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}
interface RazorpayInstance {
  open: () => void;
  on: (event: string, cb: (r: { error?: { description?: string } }) => void) => void;
}
type RazorpayCtor = new (options: Record<string, unknown>) => RazorpayInstance;

let checkoutScript: Promise<RazorpayCtor> | null = null;

/** Razorpay's Checkout script, loaded only when someone chooses to pay. */
function loadCheckout(): Promise<RazorpayCtor> {
  checkoutScript ??= new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.async = true;
    s.onload = () => {
      const ctor = (window as unknown as { Razorpay?: RazorpayCtor }).Razorpay;
      if (ctor) resolve(ctor);
      else reject(new Error("Razorpay Checkout did not load."));
    };
    s.onerror = () => {
      checkoutScript = null;
      reject(new Error("Razorpay Checkout could not be loaded. Check your connection, or turn off a blocker for this site."));
    };
    document.head.appendChild(s);
  });
  return checkoutScript;
}

type CoffeeState = "idle" | "starting" | "paying" | "verifying" | "done" | "error";

function CoffeeDialog({ open, onClose, onReopen }: { open: boolean; onClose: () => void; onReopen: () => void }) {
  const cfg = useCoffee();
  const [state, setState] = useState<CoffeeState>("idle");
  const [error, setError] = useState("");
  const [paymentId, setPaymentId] = useState("");

  const close = () => {
    onClose();
    if (state === "done" || state === "error") setState("idle");
  };
  const fail = (message: string) => {
    setError(message);
    setState("error");
    onReopen();
  };
  const pay = async () => {
    setState("starting");
    setError("");
    try {
      const [Razorpay, order] = await Promise.all([loadCheckout(), supportApi.coffeeOrder()]);
      // Razorpay's payment frame sits under a modal dialog, so ours steps aside while it is open.
      onClose();
      setState("paying");
      const rzp = new Razorpay({
        key: order.key_id,
        order_id: order.order_id,
        amount: order.amount_paise,
        currency: order.currency,
        name: "The Green Computer",
        description: "One coffee for Green Computer",
        notes: { purpose: "coffee" },
        theme: { color: "#4cbb17" },
        handler: async (resp: RazorpayResponse) => {
          setState("verifying");
          onReopen();
          try {
            const ok = await supportApi.coffeeVerify(resp);
            setPaymentId(ok.payment_id);
            setState("done");
          } catch (err) {
            fail(`${err instanceof Error ? err.message : "The payment could not be confirmed."} Payment id: ${resp.razorpay_payment_id}`);
          }
        },
        modal: {
          ondismiss: () => {
            setState((s) => (s === "paying" ? "idle" : s));
            onReopen();
          },
        },
      });
      rzp.on("payment.failed", (r) => fail(r.error?.description || "The payment did not go through. No money was taken."));
      rzp.open();
    } catch (err) {
      fail(err instanceof Error ? err.message : "The payment could not be started.");
    }
  };

  return (
    <Modal open={open} onClose={close} labelledBy="coffee-title">
      <h2 id="coffee-title">Buy me a coffee <span aria-hidden>☕</span></h2>
      {state === "done" ? (
        <CoffeeThanks paymentId={paymentId} onClose={close} onFeedback={() => { close(); openFeedback(); }} />
      ) : state === "verifying" ? (
        <p role="status" aria-busy="true">Confirming your payment with Razorpay…</p>
      ) : (
        <>
          <p>Enjoying Green Computer? Support independent development and help us keep improving the platform.</p>
          <p className="coffee-amount"><strong>₹90</strong> per coffee</p>
          <p className="muted small">A voluntary one-time contribution, paid through Razorpay. It does not unlock features; everything stays free during the beta.
            {cfg?.test_mode && <strong> Test mode: no real money is charged.</strong>}</p>
          {error && <p className="err-note" role="alert">{error}</p>}
          <div className="gc-dialog-actions">
            <button type="button" onClick={close}>Not now</button>
            <button type="button" className="primary" onClick={pay} disabled={!cfg || state === "starting"}>
              {state === "starting" ? "Opening Razorpay…" : "Continue to Payment"}
            </button>
          </div>
        </>
      )}
    </Modal>
  );
}

/** What a supporter sees once Razorpay and our server have both confirmed the payment. */
function CoffeeThanks({ paymentId, onClose, onFeedback }: { paymentId: string; onClose: () => void; onFeedback: () => void }) {
  return (
    <div className="coffee-thanks" role="status">
      <p className="note-ok"><strong>Thank you for supporting Green Computer!</strong></p>
      <p>Your contribution helps us continue building better tools for the developer community.</p>
      <dl className="kv">
        <dt>Contribution</dt><dd>₹90, one coffee</dd>
        <dt>Status</dt><dd><span className="badge badge-measured">Confirmed</span> <span className="muted">by Razorpay</span></dd>
        <dt>Payment id</dt><dd><code>{paymentId}</code></dd>
      </dl>
      <p className="muted small">Keep the payment id if you need to write to us about this payment.</p>
      <div className="gc-dialog-actions">
        <button type="button" onClick={onFeedback}>Send feedback</button>
        <button type="button" className="primary" onClick={onClose}>Close</button>
      </div>
    </div>
  );
}

/** Both dialogs, mounted once for the whole page. */
export function SupportDialogs() {
  const [feedback, setFeedback] = useState(false);
  const [coffee, setCoffee] = useState(false);
  useEffect(() => {
    const f = () => setFeedback(true);
    const c = () => setCoffee(true);
    window.addEventListener(FEEDBACK_EVENT, f);
    window.addEventListener(COFFEE_EVENT, c);
    return () => {
      window.removeEventListener(FEEDBACK_EVENT, f);
      window.removeEventListener(COFFEE_EVENT, c);
    };
  }, []);
  return (
    <>
      <FeedbackDialog open={feedback} onClose={() => setFeedback(false)} />
      <CoffeeDialog open={coffee} onClose={() => setCoffee(false)} onReopen={() => setCoffee(true)} />
    </>
  );
}
