/** The landing page's words, in one place. `LandingPage.tsx` renders them for people, and
 * `landingStatic.ts` writes the same words into the served index.html at build time, so crawlers,
 * link previews and outreach tools that do not run JavaScript read the real page. Edit the copy
 * here and both follow. `**word**` marks bold text. */

export const SITE_NAME = "The Green Computer";
export const KICKER = "Free while in early access";
export const HEADLINE = "Will your AI model run on your hardware?";
export const HEADLINE_EM = "Find out before you build it.";
export const LEAD =
  "Predict speed, memory, power, heat, energy, cost and carbon for an AI model on a specific board or chip. " +
  "See what limits it and which change fixes it. Every number has a range and says whether it was predicted or measured.";
export const CTA_TRY = "Try an example, no account needed";
export const CTA_SIGNUP = "Create a free account";
export const HERO_HINT =
  "Your models are analysed, never run on our servers. Predictions are not yet validated on every board, " +
  "so check them on real hardware before you rely on them.";

export const HOW_TITLE = "How it works";
export const STEPS: [string, string][] = [
  ["Describe the job", "Pick a model and a board, or upload an ONNX model and enter your own hardware. Say what matters: speed, power, heat or cost."],
  ["We search thousands of setups", "Precision, batch size, power mode, cooling, input size and pruning, each checked against your requirements."],
  ["You get a plain answer", "Whether it works today, what limits it, the change to make, and a report to hand over."],
  ["Check it on the real device", "Import a benchmark log or pair your own board, and the predictions are corrected with your measurements."],
];

export const OUTPUTS_TITLE = "What you find out";
export const OUTPUTS: [string, string][] = [
  ["Speed", "Latency per frame and how many inputs a second the board can keep up with."],
  ["Memory", "Working memory and weight storage, tensor by tensor, against what the device has."],
  ["Power and energy", "Average and peak power, and energy per inference, for every power mode."],
  ["Heat and throttling", "Steady temperature with your cooling, and whether the chip will slow itself down."],
  ["Cost and carbon", "Electricity cost and emissions per day, from the energy figures."],
  ["What to change", "The changes that fix it, ranked, with side-by-side plans."],
];

export const HONEST_TITLE = "Honest numbers";
export const HONEST_TEXT =
  "Predictions come from a physics model of compute, memory traffic, power and heat. They are labelled **predicted** " +
  "and shown with a best-to-worst-case range. Numbers from a real run are labelled **measured**, and the two are never mixed up.";

export const HARDWARE_TITLE = "From microcontrollers to data-centre GPUs";
export const HARDWARE: [string, string][] = [
  ["Microcontrollers", "STM32, ESP32 and other MCUs for keyword spotting and tiny vision"],
  ["Edge boards", "Jetson, Raspberry Pi and other boards with a GPU or NPU"],
  ["FPGAs", "Kria and similar boards running quantised models"],
  ["Data-centre GPUs", "L4, L40S, H100 and other accelerators, for throughput and cost"],
];
export const HARDWARE_HINT =
  "Not in the library? Enter a board's figures yourself, or read them from its datasheet PDF and confirm each value.";

export const BETA_TITLE = "About Public Beta";
export const BETA_TEXT: string[] = [
  "Green Computer is currently in its Public Beta phase.",
  "We're opening the platform to developers, researchers and engineering enthusiasts to explore its capabilities, " +
    "experiment with its features and help us improve the experience.",
  "During this phase, some features, predictions and workflows may evolve as we continue testing and refining the platform.",
  "Your feedback is valuable to us.",
];
export const DISCLAIMER =
  "Results and performance estimates are generated using computational models and available hardware specifications. " +
  "Actual performance may vary depending on hardware configuration, implementation, operating conditions and workload.";
export const BETA_FEEDBACK = "Share Feedback";

export const FINAL_TITLE = "See a full analysis";
export const FINAL_TEXT = "Six worked examples, from a voice command on a microcontroller to a cloud detection service.";
export const FINAL_TRY = "Try an example";

/** Splits `**bold**` markup into [text, bold] runs. */
export function runs(text: string): [string, boolean][] {
  return text.split("**").map((t, i) => [t, i % 2 === 1] as [string, boolean]).filter(([t]) => t !== "");
}

export const ABOUT_INTRO =
  "The Green Computer predicts how an AI model would run on a specific board or chip: its speed, memory, power, heat, energy, cost and carbon. It also shows what limits the setup and which change would help.";
export const OPERATED_BY = "The Green Computer is operated by T Sharan.";
