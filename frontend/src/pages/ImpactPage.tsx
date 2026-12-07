import { useState } from "react";
import PublicChrome from "../components/PublicChrome";

/** "Estimated impact of the Green Computer on the globe": a what-if, told as a story. Every input is a
 * published figure with its source, or an assumption stated next to it; the arithmetic is shown. Nothing
 * here is measured: the product is in beta and has not been deployed at scale. */

interface Source { id: string; label: string; url: string }

const SOURCES: Source[] = [
  { id: "iea", label: "IEA (2025), Energy and AI", url: "https://www.iea.org/reports/energy-and-ai" },
  { id: "iea4e", label: "IEA 4E (2025), Data Centre Energy Use: Critical Review of Models and Results", url: "https://www.iea-4e.org/wp-content/uploads/2025/05/Data-Centre-Energy-Use-Critical-Review-of-Models-and-Results.pdf" },
  { id: "mit", label: "MIT Technology Review (2025), We did the math on AI's energy footprint", url: "https://www.technologyreview.com/2025/05/20/1116327/ai-energy-usage-climate-footprint-big-tech/" },
  { id: "patterson", label: "Patterson et al. (2022), The Carbon Footprint of Machine Learning Training Will Plateau, Then Shrink", url: "https://arxiv.org/abs/2204.05149" },
  { id: "greenai", label: "Green AI techniques for reducing energy consumption in AI systems (2025), ScienceDirect", url: "https://www.sciencedirect.com/science/article/pii/S2590005625002796" },
  { id: "ember", label: "Ember (2025), Global Electricity Review 2025", url: "https://ember-energy.org/latest-insights/global-electricity-review-2025/" },
  { id: "epa", label: "US EPA, Greenhouse gas emissions from a typical passenger vehicle", url: "https://www.epa.gov/greenvehicles/greenhouse-gas-emissions-typical-passenger-vehicle" },
];

function Cite({ id }: { id: string }) {
  const n = SOURCES.findIndex((s) => s.id === id) + 1;
  return <sup><a href={`#/impact`} onClick={(e) => { e.preventDefault(); document.getElementById(`src-${id}`)?.scrollIntoView({ block: "center" }); }} aria-label={`Source ${n}`}>[{n}]</a></sup>;
}

// Data centre electricity, IEA Base Case (TWh).
const DC = [
  { label: "2024", value: 415, note: "about 1.5% of the world's electricity" },
  { label: "2030", value: 945, note: "just under 3%; slightly more than Japan uses today" },
  { label: "2035", value: 1200, note: "IEA Base Case" },
];

// Electricity for AI in data centres in 2030 (TWh), as collected by the IEA 4E review.
const AI2030 = [
  { label: "IEA", value: 210 },
  { label: "Morgan Stanley", value: 210 },
  { label: "Goldman Sachs", value: 210 },
  { label: "Deloitte", value: 230 },
  { label: "Schneider Electric", value: 670 },
];

// Three cases; each input is taken from the sources above.
const CASES = [
  { id: "cautious", name: "Cautious", ai: 210, inference: 0.6, saving: 0.21, why: "lowest AI forecast, Google's 60% inference share, smallest published INT8 saving" },
  { id: "central", name: "Central", ai: 230, inference: 0.8, saving: 0.4, why: "middle forecast, 80% inference, median published INT8 saving" },
  { id: "high", name: "High", ai: 670, inference: 0.9, saving: 0.54, why: "highest AI forecast, 90% inference, largest published INT8 saving" },
] as const;

const GRID_G_PER_KWH = 473; // world average, 2024 (Ember)
const CAR_T_PER_YEAR = 4.6; // typical passenger vehicle (US EPA)
const ADOPTION = [1, 5, 10, 25, 50];

const n = (v: number, d = 0) => v.toLocaleString("en", { maximumFractionDigits: d, minimumFractionDigits: d });
const sig = (v: number) => (v >= 100 ? n(v) : v >= 10 ? n(v, 1) : n(v, 2));

function outcome(c: (typeof CASES)[number], adoption: number) {
  const inference = c.ai * c.inference;
  const planned = inference * adoption;
  const saved = planned * c.saving;
  const co2Mt = (saved * 1e9 * GRID_G_PER_KWH) / 1e12; // TWh -> kWh, g -> Mt
  return { inference, planned, saved, co2Mt, cars: (co2Mt * 1e6) / CAR_T_PER_YEAR };
}

/** Horizontal bars, one series, labelled directly; the value is in text next to each bar. */
function Bars({ rows, unit, title, max }: { rows: { label: string; value: number; note?: string; strong?: boolean }[]; unit: string; title: string; max?: number }) {
  const W = 640, LABEL = 150, ROW = 34, PAD = 8;
  const top = max ?? Math.max(...rows.map((r) => r.value));
  const scale = (v: number) => (v / top) * (W - LABEL - 120);
  const H = rows.length * ROW + PAD * 2;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart impact-bars" role="img"
      aria-label={`${title}. ${rows.map((r) => `${r.label}: ${sig(r.value)} ${unit}`).join("; ")}`}>
      {rows.map((r, i) => {
        const y = PAD + i * ROW;
        const w = Math.max(2, scale(r.value));
        return (
          <g key={r.label}>
            <title>{`${r.label}: ${sig(r.value)} ${unit}${r.note ? ` (${r.note})` : ""}`}</title>
            <text x={0} y={y + ROW / 2 + 4} className="impact-bar-label">{r.label}</text>
            <rect x={LABEL} y={y + 8} width={w} height={ROW - 16} rx={4} className={r.strong ? "impact-bar strong" : "impact-bar"} />
            <text x={LABEL + w + 8} y={y + ROW / 2 + 4} className="impact-bar-value">{sig(r.value)} {unit}</text>
          </g>
        );
      })}
    </svg>
  );
}

export default function ImpactPage({ signedIn = false }: { signedIn?: boolean }) {
  const [adoptionPct, setAdoptionPct] = useState(10);
  const a = adoptionPct / 100;
  const central = outcome(CASES[1], a);
  const all = CASES.map((c) => ({ c, o: outcome(c, a) }));

  return (
    <PublicChrome signedIn={signedIn}>
      <article className="pub-section pub-prose impact" aria-labelledby="impact-h1">
        <h1 id="impact-h1">Estimated impact of the Green Computer on the globe</h1>
        <p className="pub-lead">
          What could change if the AI systems of the world were planned for energy before they were built? This is our
          estimate, step by step, from published figures to a number you can test yourself.
        </p>
        <p className="note-info">
          <strong>An estimate, not a measurement.</strong> The Green Computer is in public beta and is not deployed
          worldwide. Every figure below is either a published number with its source, or arithmetic on those numbers with
          the assumption written next to it.
        </p>

        <h2><span className="impact-step">1</span> The world's computers already use as much electricity as a country</h2>
        <p>
          In 2024, data centres used about <strong>415 TWh</strong> of electricity, around 1.5% of all the electricity the
          world consumed.<Cite id="iea" /> The International Energy Agency expects that to more than double to about
          <strong> 945 TWh by 2030</strong>, slightly more than all of Japan uses today, growing about four times faster
          than every other use of electricity.<Cite id="iea" />
        </p>
        <figure className="panel impact-fig">
          <figcaption><strong>Data centre electricity, world</strong> <span className="muted">TWh per year, IEA Base Case</span></figcaption>
          <Bars rows={DC} unit="TWh" title="Data centre electricity, world" />
        </figure>

        <h2><span className="impact-step">2</span> AI is the fastest-growing part</h2>
        <p>
          Servers built for AI are the main reason for that growth: their electricity use is projected to rise about 30% a
          year.<Cite id="iea" /> Forecasters disagree on how far it goes. For 2030, published estimates of the electricity
          AI alone will use in data centres run from <strong>210 TWh</strong> to <strong>670 TWh</strong>.<Cite id="iea4e" />
        </p>
        <figure className="panel impact-fig">
          <figcaption><strong>Electricity for AI in data centres in 2030, by forecaster</strong> <span className="muted">TWh per year</span></figcaption>
          <Bars rows={AI2030} unit="TWh" title="Electricity for AI in data centres in 2030, by forecaster" />
        </figure>

        <h2><span className="impact-step">3</span> Most of it is spent after the model is built</h2>
        <p>
          Training a model makes the headlines, but running it, millions of times a day, is where most of the energy goes.
          Google reported that about <strong>60%</strong> of its machine-learning energy went to running models rather than
          training them,<Cite id="patterson" /> and current estimates put it at <strong>80–90%</strong> of the computing used
          for AI.<Cite id="mit" /> That running stage, inference, is exactly what the Green Computer plans.
        </p>

        <h2><span className="impact-step">4</span> Where the Green Computer comes in</h2>
        <p>
          Today, teams usually find out what a model costs in power and heat after the hardware is bought. The Green
          Computer predicts latency, memory, power, heat, energy and carbon for a model on a specific device <em>before</em>
          it is deployed, and searches for a setup that meets the same requirements with less energy: a lower precision,
          a better batch size, a power mode, a different board.
        </p>
        <ul className="pub-grid impact-facts">
          <li className="pub-card">
            <h3>21–54% less energy per inference</h3>
            <p>Published studies of one change alone, 8-bit quantisation, report this saving, with a median of about 40% and
              a typical accuracy loss of 0–2%.<Cite id="greenai" /></p>
          </li>
          <li className="pub-card">
            <h3>68% less energy per input, predicted</h3>
            <p>Our own worked example: YOLOv8s on a Jetson Orin NX for a robot camera. Today's setup is predicted at 946 mJ per
              image; the recommended plan at 307 mJ. <a href="#/try/robot-vision">See the example</a>. This is a prediction, not
              a measurement.</p>
          </li>
          <li className="pub-card">
            <h3>473 g CO₂ per kWh</h3>
            <p>The world's average electricity in 2024.<Cite id="ember" /> Every kilowatt-hour not used avoids, on average,
              this much carbon dioxide.</p>
          </li>
        </ul>
        <p>
          In the estimate below we use only the published range for quantisation (21–54%), not our larger predicted
          example, so the result does not lean on our own model.
        </p>

        <h2><span className="impact-step">5</span> If it is used everywhere</h2>
        <p>
          Choose how much of the world's AI inference is planned with the Green Computer, and acted on. The rest follows
          from the figures above.
        </p>
        <fieldset className="impact-adopt">
          <legend>Share of the world's AI inference planned with the Green Computer</legend>
          {ADOPTION.map((p) => (
            <label key={p} className={`chip-link ${adoptionPct === p ? "on" : ""}`}>
              <input type="radio" name="adoption" value={p} checked={adoptionPct === p} onChange={() => setAdoptionPct(p)} className="sr-only" />
              {p}%
            </label>
          ))}
        </fieldset>

        <figure className="panel impact-fig">
          <figcaption><strong>From AI's electricity to the share saved, central case, 2030</strong> <span className="muted">TWh per year</span></figcaption>
          <Bars
            title="From AI's electricity to the share saved, central case"
            unit="TWh"
            max={CASES[1].ai}
            rows={[
              { label: "AI in data centres", value: CASES[1].ai },
              { label: "Spent running models", value: central.inference, note: "80%" },
              { label: `Planned (${adoptionPct}%)`, value: central.planned },
              { label: "Saved", value: central.saved, note: "40% of planned", strong: true },
            ]}
          />
        </figure>

        <div className="pub-grid pub-grid-4 impact-headline" aria-live="polite">
          <div className="pub-card">
            <p className="impact-num">{sig(central.saved)} TWh</p>
            <p>electricity saved each year, central case</p>
          </div>
          <div className="pub-card">
            <p className="impact-num">{sig(central.co2Mt)} Mt</p>
            <p>CO₂ avoided each year, at today's world-average grid</p>
          </div>
          <div className="pub-card">
            <p className="impact-num">{n(central.cars / 1000)} thousand</p>
            <p>cars' yearly CO₂, at 4.6 t per car<Cite id="epa" /></p>
          </div>
        </div>

        <div className="table-wrap">
          <table className="tbl">
            <caption className="sr-only">Estimated yearly savings in 2030 at {adoptionPct}% adoption, three cases</caption>
            <thead>
              <tr><th scope="col">Case</th><th scope="col" className="num">AI electricity</th><th scope="col" className="num">Running models</th><th scope="col" className="num">Saving per plan</th><th scope="col" className="num">Saved</th><th scope="col" className="num">CO₂ avoided</th></tr>
            </thead>
            <tbody>
              {all.map(({ c, o }) => (
                <tr key={c.id}>
                  <th scope="row">{c.name}<small className="block muted">{c.why}</small></th>
                  <td className="num">{n(c.ai)} TWh</td>
                  <td className="num">{Math.round(c.inference * 100)}%</td>
                  <td className="num">{Math.round(c.saving * 100)}%</td>
                  <td className="num"><strong>{sig(o.saved)} TWh</strong></td>
                  <td className="num">{sig(o.co2Mt)} Mt</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="hint">
          Saved = AI electricity × share spent running models × share planned with the Green Computer × saving per plan.
          CO₂ = saved × 473 g per kWh.
        </p>

        <h2><span className="impact-step">6</span> What this estimate leaves out</h2>
        <ul>
          <li><strong>It is conservative on scope.</strong> It counts only AI in data centres. Phones, cars, cameras, robots and
            other devices running AI at the edge are not included.</li>
          <li><strong>It is conservative on savings.</strong> It uses one well-studied change, quantisation, not the full plans the
            product searches.</li>
          <li><strong>Grids are getting cleaner.</strong> At a cleaner 2030 grid, the same electricity saved avoids less CO₂ than
            shown.</li>
          <li><strong>Savings can be spent.</strong> Cheaper running can lead to more use (the rebound effect), which this
            estimate does not model.</li>
          <li><strong>Adoption is a choice, not a forecast.</strong> The share you pick above is a what-if; nobody uses the
            Green Computer at that scale today.</li>
        </ul>

        <h2>Sources</h2>
        <ol className="impact-sources">
          {SOURCES.map((s) => (
            <li key={s.id} id={`src-${s.id}`}><a href={s.url} target="_blank" rel="noopener noreferrer">{s.label}</a></li>
          ))}
        </ol>

        <p className="pub-cta">
          <a className="btn-link primary" href="#/try/robot-vision">See a worked example</a>
          <a className="btn-link" href="#/how">How we estimate</a>
        </p>
      </article>
    </PublicChrome>
  );
}
