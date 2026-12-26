import { useState } from "react";
import PublicChrome from "../components/PublicChrome";

const QUESTIONS = [
  "Can YOLOv8n run at 30 frames per second under 10 W on a Jetson Orin Nano? What should I change?",
  "Compare a Raspberry Pi 5, a Hailo-8 and a Jetson Orin Nano for YOLOv8n at 30 frames per second.",
  "Which microcontrollers do you know, and which could run keyword spotting?",
  "Would an 8-billion-parameter language model fit on a Jetson AGX Orin, and roughly how fast would it be?",
];

const TOOLS: [string, string][] = [
  ["Search hardware", "Boards and chips in the library, with memory, number formats and power modes."],
  ["List models", "The AI models it already knows."],
  ["Analyse a deployment", "Speed, memory, power, heat, cost and carbon for one model on one device, and what to change."],
  ["Compare devices", "The same model on two to five devices, side by side."],
  ["Check requirements", "Whether a setup is predicted to meet your limits: yes, no or uncertain."],
  ["Estimate a language model", "A first estimate of output speed and memory for a model of any size."],
];

function CopyBox({ text, label }: { text: string; label: string }) {
  const [state, setState] = useState("");
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setState("Copied");
    } catch {
      setState("Select the text and copy it");
    }
  }
  return (
    <div className="copy-box">
      <code>{text}</code>
      <button type="button" onClick={copy} aria-label={`Copy ${label}`}>Copy</button>
      <span role="status">{state}</span>
    </div>
  );
}

function Out({ href, children }: { href: string; children: string }) {
  return <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>;
}

/** How to use the engine from an AI assistant, through the MCP server at /mcp. */
export default function ConnectPage({ signedIn = false }: { signedIn?: boolean }) {
  const address = `${window.location.origin}/mcp`;
  const local = ["localhost", "127.0.0.1"].includes(window.location.hostname);
  return (
    <PublicChrome signedIn={signedIn}>
      <article className="pub-section pub-prose connect" aria-labelledby="connect-h1">
        <h1 id="connect-h1">Use it with your AI assistant</h1>
        <p className="pub-lead">
          Connect Claude, ChatGPT or another assistant to The Green Computer and ask hardware questions in plain words.
          Your assistant asks, our engine calculates. It is free, needs no account, and is in beta.
        </p>
        <h2>Your connection address</h2>
        <CopyBox text={address} label="the connection address" />
        {local && <p className="hint">This address works only on this computer, so use it with an app that runs here, such as Claude Code.</p>}

        <h2>Claude</h2>
        <ol>
          <li>Open <Out href="https://claude.ai/customize/connectors">Connectors in Claude</Out>.</li>
          <li>Select <strong>Add</strong>, then <strong>Add custom connector</strong>.</li>
          <li>Paste the address above and select <strong>Continue</strong>.</li>
          <li>For the sign-in method, choose <strong>No sign-in</strong>, then select <strong>Add</strong>.</li>
          <li>In a chat, open the <strong>+</strong> menu, choose <strong>Connectors</strong> and turn on The Green Computer.</li>
        </ol>
        <p className="hint">Free Claude accounts can add one custom connector. On Team and Enterprise plans an owner adds it first.</p>

        <h2>Claude Code</h2>
        <p>Run this in a terminal:</p>
        <CopyBox text={`claude mcp add --transport http green-computer ${address}`} label="the Claude Code command" />

        <h2>ChatGPT</h2>
        <ol>
          <li>Open <Out href="https://chatgpt.com/plugins">Plugins in ChatGPT</Out>, select the plus button, then <strong>Add custom MCP server</strong>.</li>
          <li>Enter a name, paste the address above, and choose no authentication.</li>
          <li>Read the risk warning, accept it if you agree, then select <strong>Create as a plugin</strong>.</li>
        </ol>
        <p className="hint">This depends on your ChatGPT plan and workspace settings. We have not tested ChatGPT ourselves yet.</p>

        <h2>Other assistants</h2>
        <p>Any app that supports remote MCP servers over HTTP can use the same address, with no sign-in or key.</p>

        <h2>Questions to try</h2>
        <ul>{QUESTIONS.map((q) => <li key={q}>{q}</li>)}</ul>

        <h2>What it can do</h2>
        <ul className="pub-grid">
          {TOOLS.map(([t, d]) => <li key={t} className="pub-card"><h3>{t}</h3><p>{d}</p></li>)}
        </ul>

        <h2>Before you rely on an answer</h2>
        <p>
          Every figure is a <strong>prediction with a low to high range, not a measurement</strong>. In our only real checks so far,
          on one computer, predicted times were about two to three times too long. Power and heat have not been checked. Your assistant
          can also misread a result, so test on the real device before you decide.
        </p>

        <h2>Privacy</h2>
        <ul>
          <li>It can only read our built-in models and devices. It cannot see accounts, projects or uploaded files.</li>
          <li>It cannot change anything.</li>
          <li>We receive the values your assistant sends, such as the model, the device and your limits, not your conversation.</li>
        </ul>
        <p>The <a href="#/legal/privacy">Privacy Policy</a> has the details. Your assistant's own provider handles your conversation under its own policy.</p>

        <h2>If it does not work</h2>
        <ul>
          <li><strong>It cannot connect:</strong> check that the address ends in <code>/mcp</code> and that you chose no sign-in.</li>
          <li><strong>It says there are too many requests:</strong> wait a minute and ask again. Usage is limited to keep the service fair.</li>
          <li><strong>It does not know your model or board:</strong> only the built-in ones are available here. <a href="#/signup">Create a free account</a> to analyse your own.</li>
        </ul>
        <p>Still stuck? Use <strong>Send feedback</strong> at the bottom of this page.</p>
      </article>
    </PublicChrome>
  );
}
