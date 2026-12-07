import { Suspense, lazy, useEffect, useMemo, useRef, useState } from "react";
import PublicChrome from "../components/PublicChrome";
import { type Camera, type Palette, readPalette } from "../twin/map3d/palette";
import { demoBoard } from "../twin/board3d/model";
import { hasWebGL, reducedMotion } from "../twin/board3d/StepVisual";
import "../twin/board3d/board3d.css";
import * as C from "../landingCopy";
import { openFeedback } from "../components/Beta";

const Board3DView = lazy(() => import("../twin/board3d/Board3DView"));

const CAM: Camera = { azimuth: 0.7, elevation: 0.58, distance: 1.95 };

function HeroScene() {
  const [webgl] = useState(hasWebGL);
  const [motion] = useState(() => !reducedMotion());
  const [visible, setVisible] = useState(true);
  const [pal] = useState<Palette>(readPalette);
  const board = useMemo(demoBoard, []);
  const none = useMemo(() => new Set<string>(), []);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!box.current || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting));
    io.observe(box.current);
    return () => io.disconnect();
  }, []);
  const words = "Illustration: a circuit board with a fan-cooled chip and a floating heat map above it, hottest over the chip.";
  return (
    <div className="gl-canvas" ref={box} role="img" aria-label={words}>
      {webgl ? (
        <Suspense fallback={<div className="gl-fallback">Loading the 3D view…</div>}>
          <Board3DView boards={[board]} temps={[board.tempC]} scaleMaxC={board.throttleC + 8} cam={CAM} pal={pal} animate={motion && visible} explode={0} showHeat showCircuit
            showFlow showLabels={false} limit={false} activeIds={none} glowKinds={none} spin />
        </Suspense>
      ) : (
        <div className="gl-fallback">{words}</div>
      )}
    </div>
  );
}

export default function LandingPage({ signedIn = false }: { signedIn?: boolean }) {
  return (
    <PublicChrome signedIn={signedIn} className="pub-glass">
      <section className="gl-hero" aria-labelledby="hero-title">
        <div>
          <p className="gl-kicker">{C.KICKER}</p>
          <h1 id="hero-title">{C.HEADLINE} <em>{C.HEADLINE_EM}</em></h1>
          <p className="gl-lead">{C.LEAD}</p>
          <div className="pub-cta">
            <a className="btn-link primary" href="#/try">{C.CTA_TRY}</a>
            <a className="btn-link" href={signedIn ? "#/" : "#/signup"}>{signedIn ? "Open your workspace" : C.CTA_SIGNUP}</a>
          </div>
          <p className="gl-hint">{C.HERO_HINT}</p>
        </div>
        <figure className="gl-glass gl-stage" style={{ margin: 0 }}>
          <HeroScene />
          <figcaption className="gl-cap">Illustration, not a real board or a real result. The same view in the app uses the engine's numbers for your setup.</figcaption>
        </figure>
      </section>

      <section className="gl-section" aria-labelledby="how-title">
        <h2 id="how-title">{C.HOW_TITLE}</h2>
        <ol className="gl-steps">
          {C.STEPS.map(([t, d]) => <li key={t} className="gl-glass"><strong>{t}</strong> {d}</li>)}
        </ol>
      </section>

      <section className="gl-section" aria-labelledby="out-title">
        <h2 id="out-title">{C.OUTPUTS_TITLE}</h2>
        <ul className="gl-grid">
          {C.OUTPUTS.map(([t, d]) => <li key={t} className="gl-glass gl-card"><h3>{t}</h3><p>{d}</p></li>)}
        </ul>
      </section>

      <section className="gl-section" aria-labelledby="honest-title">
        <div className="gl-glass gl-honest">
          <h2 id="honest-title" style={{ marginTop: 0 }}>{C.HONEST_TITLE}</h2>
          <p>{C.runs(C.HONEST_TEXT).map(([t, b], k) => (b ? <strong key={k}>{t}</strong> : t))}</p>
          <p><a href="#/how">{C.HONEST_LINK}</a></p>
        </div>
      </section>

      <section className="gl-section" aria-labelledby="hw-title">
        <h2 id="hw-title">{C.HARDWARE_TITLE}</h2>
        <ul className="gl-grid">
          {C.HARDWARE.map(([t, d]) => <li key={t} className="gl-glass gl-card"><h3>{t}</h3><p>{d}</p></li>)}
        </ul>
        <p className="gl-hint">{C.HARDWARE_HINT}</p>
      </section>

      <section className="gl-section" aria-labelledby="beta-title">
        <div className="gl-glass gl-honest beta-about">
          <h2 id="beta-title" style={{ marginTop: 0 }}>{C.BETA_TITLE}</h2>
          {C.BETA_TEXT.map((t) => <p key={t}>{t}</p>)}
          <p className="gl-hint">{C.DISCLAIMER}</p>
          <div className="pub-cta"><button type="button" onClick={openFeedback}>{C.BETA_FEEDBACK}</button></div>
        </div>
      </section>

      <section className="gl-section" aria-labelledby="final-title">
        <div className="gl-glass gl-final">
          <h2 id="final-title">{C.FINAL_TITLE}</h2>
          <p>{C.FINAL_TEXT}</p>
          <div className="pub-cta">
            <a className="btn-link primary" href="#/try">{C.FINAL_TRY}</a>
            {!signedIn && <a className="btn-link" href="#/signup">{C.CTA_SIGNUP}</a>}
          </div>
        </div>
      </section>
    </PublicChrome>
  );
}
