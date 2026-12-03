import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";
import { landingHtml } from "./src/landingStatic";

/** Writes the landing page's words into index.html's root element, so the served HTML carries the real
 * page for crawlers, link previews and outreach tools that do not run JavaScript. It is hidden until
 * React replaces it, so people see no change (see src/landingStatic.ts). */
function staticLanding(): Plugin {
  return {
    name: "static-landing",
    transformIndexHtml(html) {
      const empty = '<div id="root"></div>';
      if (!html.includes(empty)) throw new Error("static-landing: index.html has no empty root element");
      return html.replace(empty, `<div id="root">${landingHtml()}</div>`);
    },
  };
}

// `npm run build` writes straight into the backend so one container serves everything.
export default defineConfig({
  plugins: [react(), staticLanding()],
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000" } },
  build: { outDir: "../backend/app/static", emptyOutDir: true },
});
