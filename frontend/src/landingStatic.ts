import * as C from "./landingCopy";

/** The landing page as plain HTML, written into index.html's root element at build time (see the
 * `static-landing` plugin in vite.config.ts). Crawlers, link previews and outreach tools that do not
 * run JavaScript read it. People with JavaScript never see it: it stays hidden (`.gc-static`) until
 * React replaces the root's contents on start-up; with JavaScript off, a <noscript> style shows it.
 * Same words as LandingPage.tsx, from landingCopy.ts. */

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const rich = (s: string) => C.runs(s).map(([t, b]) => (b ? `<strong>${esc(t)}</strong>` : esc(t))).join("");
const cards = (items: [string, string][]) =>
  items.map(([t, d]) => `<li class="gl-glass gl-card"><h3>${esc(t)}</h3><p>${esc(d)}</p></li>`).join("");

export function landingHtml(): string {
  return `<div class="gc-static pub pub-glass">
<header class="pub-head"><a class="pub-brand" href="/"><strong>${esc(C.SITE_NAME)}</strong></a>
<nav class="pub-nav" aria-label="Site"><a href="#/try">Try an example</a> <a href="#/impact">Global impact</a> <a href="#/llm">Language models</a> <a href="#/connect">Use with AI</a> <a href="#/signin">Sign in</a> <a class="btn-link primary" href="#/signup">${esc(C.CTA_SIGNUP)}</a></nav></header>
<main class="pub-main">
<section class="gl-hero" aria-labelledby="s-hero-title"><div>
<p class="gl-kicker">${esc(C.KICKER)}</p>
<h1 id="s-hero-title">${esc(C.HEADLINE)} <em>${esc(C.HEADLINE_EM)}</em></h1>
<p class="gl-lead">${esc(C.LEAD)}</p>
<div class="pub-cta"><a class="btn-link primary" href="#/try">${esc(C.CTA_TRY)}</a> <a class="btn-link" href="#/signup">${esc(C.CTA_SIGNUP)}</a></div>
<p class="gl-hint">${esc(C.HERO_HINT)}</p>
</div></section>
<section class="gl-section" aria-labelledby="s-how-title"><h2 id="s-how-title">${esc(C.HOW_TITLE)}</h2>
<ol class="gl-steps">${C.STEPS.map(([t, d]) => `<li class="gl-glass"><strong>${esc(t)}</strong> ${esc(d)}</li>`).join("")}</ol></section>
<section class="gl-section" aria-labelledby="s-out-title"><h2 id="s-out-title">${esc(C.OUTPUTS_TITLE)}</h2>
<ul class="gl-grid">${cards(C.OUTPUTS)}</ul></section>
<section class="gl-section" aria-labelledby="s-honest-title"><div class="gl-glass gl-honest">
<h2 id="s-honest-title" style="margin-top:0">${esc(C.HONEST_TITLE)}</h2>
<p>${rich(C.HONEST_TEXT)}</p></div></section>
<section class="gl-section" aria-labelledby="s-hw-title"><h2 id="s-hw-title">${esc(C.HARDWARE_TITLE)}</h2>
<ul class="gl-grid">${cards(C.HARDWARE)}</ul>
<p class="gl-hint">${esc(C.HARDWARE_HINT)}</p></section>
<section class="gl-section" aria-labelledby="s-beta-title"><div class="gl-glass gl-honest beta-about">
<h2 id="s-beta-title" style="margin-top:0">${esc(C.BETA_TITLE)}</h2>
${C.BETA_TEXT.map((t) => `<p>${esc(t)}</p>`).join("")}
<p class="gl-hint">${esc(C.DISCLAIMER)}</p></div></section>
<section class="gl-section" aria-labelledby="s-final-title"><div class="gl-glass gl-final">
<h2 id="s-final-title">${esc(C.FINAL_TITLE)}</h2>
<p>${esc(C.FINAL_TEXT)}</p>
<div class="pub-cta"><a class="btn-link primary" href="#/try">${esc(C.FINAL_TRY)}</a> <a class="btn-link" href="#/signup">${esc(C.CTA_SIGNUP)}</a></div></div></section>
</main>
<footer class="pub-foot"><p>${esc(C.OPERATED_BY)}</p><nav class="legal-links" aria-label="Legal"><a href="#/about">About and contact</a> <a href="#/legal/terms">Terms</a> <a href="#/legal/privacy">Privacy</a> <a href="#/legal/acceptable-use">Acceptable use</a> <a href="#/legal/data">Your data</a></nav></footer>
</div>`;
}
