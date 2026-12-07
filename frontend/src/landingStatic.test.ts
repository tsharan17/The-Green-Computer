import { describe, expect, it } from "vitest";
import * as C from "./landingCopy";
import { landingHtml } from "./landingStatic";

const text = (html: string) => html.replace(/<[^>]+>/g, "").replace(/&amp;/g, "&").replace(/&#39;/g, "'");

describe("static landing copy", () => {
  const html = landingHtml();
  const plain = text(html);

  it("carries every section of the landing page, word for word", () => {
    const words = [
      C.KICKER, C.HEADLINE, C.HEADLINE_EM, C.LEAD, C.HERO_HINT, C.HOW_TITLE, C.OUTPUTS_TITLE, C.HONEST_TITLE,
      C.HONEST_TEXT.replace(/\*\*/g, ""), C.BETA_TITLE, ...C.BETA_TEXT, C.DISCLAIMER, C.HARDWARE_TITLE, C.HARDWARE_HINT, C.FINAL_TITLE, C.FINAL_TEXT,
      ...[...C.STEPS, ...C.OUTPUTS, ...C.HARDWARE].flat(),
    ];
    for (const w of words) expect(plain).toContain(w);
    expect(C.STEPS).toHaveLength(4);
    expect(C.OUTPUTS.map(([t]) => t)).toEqual(["Speed", "Memory", "Power and energy", "Heat and throttling", "Cost and carbon", "What to change"]);
    expect(C.HARDWARE.map(([t]) => t)).toEqual(["Microcontrollers", "Edge boards", "FPGAs", "Data-centre GPUs"]);
  });

  it("is hidden from people with JavaScript and bolds the labels", () => {
    expect(html.startsWith('<div class="gc-static')).toBe(true);
    expect(html).toContain("<strong>predicted</strong>");
    expect(html).toContain("<strong>measured</strong>");
  });
});
