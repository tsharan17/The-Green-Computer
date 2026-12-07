import { type ReactNode, useEffect, useState } from "react";
import { auth } from "../api";
import { LegalLinks } from "../pages/LegalPage";
import type { AuthConfig } from "../types";
import { BetaBadge, BetaBanner, CoffeeFooter, CoffeeNavItem } from "./Beta";
import InstallButton from "./Install";
import Logo from "./Logo";

let cached: Promise<AuthConfig | null> | null = null;

/** The public site settings (operator, contact), fetched once per page load. */
export function useSiteInfo(): AuthConfig | null {
  const [cfg, setCfg] = useState<AuthConfig | null>(null);
  useEffect(() => {
    cached ??= auth.config().catch(() => null);
    let live = true;
    cached.then((c) => live && setCfg(c));
    return () => {
      live = false;
    };
  }, []);
  return cfg;
}

/** Jumps to the main content. With hash routing a plain `href="#id"` would change the route, so focus
 * moves without touching the URL. */
export function SkipLink({ target }: { target: string }) {
  return (
    <a className="skip" href={`#${target}`} onClick={(e) => {
      e.preventDefault();
      const el = document.getElementById(target);
      el?.focus();
      el?.scrollIntoView();
    }}>Skip to content</a>
  );
}

/** Header, main and footer for the pages anyone can open without an account. */
export default function PublicChrome({ children, signedIn = false, className = "" }: { children: ReactNode; signedIn?: boolean; className?: string }) {
  const cfg = useSiteInfo();
  return (
    <div className={`pub ${className}`}>
      <SkipLink target="pub-main" />
      <BetaBanner />
      <header className="pub-head">
        <a className="pub-brand" href="#/">
          <Logo size={28} />
          <strong>The Green Computer</strong>
          <BetaBadge />
        </a>
        <nav className="pub-nav" aria-label="Site">
          <a href="#/try">Try an example</a>
          <a href="#/how">How we estimate</a>
          <a href="#/impact">Global impact</a>
          <a href="#/llm">Language models</a>
          <CoffeeNavItem />
          <InstallButton />
          {signedIn ? (
            <a className="btn-link primary" href="#/">Open your workspace</a>
          ) : (
            <>
              <a href="#/signin">Sign in</a>
              <a className="btn-link primary" href="#/signup">Create a free account</a>
            </>
          )}
        </nav>
      </header>
      <main id="pub-main" className="pub-main" tabIndex={-1}>{children}</main>
      <footer className="pub-foot">
        <CoffeeFooter />
        <p>
          The Green Computer is operated by {cfg?.operator ?? "T Sharan"}.
          {cfg?.contact_email && <> Contact: <a href={`mailto:${cfg.contact_email}`}>{cfg.contact_email}</a>.</>}
        </p>
        <LegalLinks />
      </footer>
    </div>
  );
}
