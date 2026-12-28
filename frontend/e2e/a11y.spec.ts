import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

/** WCAG 2.1 A/AA checks with axe-core on the main screens, in light and dark colour schemes. */
const SCREENS = ["summary", "input", "constraints", "check", "system-map", "timeline", "memory", "thermal", "energy", "recommendations", "verify"];

for (const scheme of ["light", "dark"] as const) {
  test(`main screens have no WCAG A/AA violations (${scheme})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    await page.goto("/#/signin");
    await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
    const scan = async (where: string) => {
      const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
      const found = r.violations.map((v) => `${where}: ${v.id} (${v.nodes.length}) ${v.nodes[0]?.target.join(" ")}`);
      expect(found, found.join("\n")).toEqual([]);
    };
    await scan("sign-in");
    await page.goto("/#/");
    await expect(page.getByRole("heading", { name: /Will your AI model run on your hardware/ })).toBeVisible();
    await scan("landing page");
    await page.goto("/#/try/robot-vision");
    await expect(page.getByRole("heading", { name: "The answer" })).toBeVisible({ timeout: 30_000 });
    await scan("try an example");
    // "How we estimate" was retired: an old link opens the home page.
    await page.goto("/#/how");
    await expect(page.getByRole("heading", { name: /Will your AI model run on your hardware/ })).toBeVisible();
    await page.goto("/#/legal/privacy");
    await expect(page.getByRole("heading", { name: "Privacy Policy", level: 1 })).toBeVisible();
    await scan("privacy policy");
    await page.goto("/#/connect");
    await expect(page.getByRole("heading", { name: "Use it with your AI assistant" })).toBeVisible();
    await scan("connect an assistant");
    await page.goto("/#/about");
    await expect(page.getByRole("heading", { name: "About The Green Computer" })).toBeVisible();
    await scan("about");
    await page.goto("/#/signup");
    await page.getByLabel("Email").fill(`a11y-${scheme}-${Date.now()}@example.com`);
    await page.getByLabel("Password").fill("an accessibility test passphrase");
    await page.getByRole("checkbox", { name: /I have read and accept/ }).check();
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page.getByRole("heading", { name: "Start a new analysis" })).toBeVisible();
    await scan("guided start");
    await page.goto("/#/");
    await expect(page.getByRole("heading", { name: /Find out whether/ })).toBeVisible();
    await scan("workspace");
    await page.getByRole("link", { name: /Example: YOLOv8s/ }).click();
    const pid = page.url().match(/#\/p\/(\d+)/)![1];
    await page.getByRole("region", { name: "Decision summary" }).getByRole("button", { name: /^Analyse/ }).click();
    await expect(page.getByText(/today it is predicted to miss/)).toBeVisible();
    // Both display densities: Simple folds detail away, Engineering opens it.
    for (const mode of ["Simple", "Engineering"]) {
      await page.getByRole("radio", { name: mode }).click();
      for (const s of SCREENS) {
        await page.goto(`/#/p/${pid}/${s}`);
        await page.waitForLoadState("networkidle");
        await expect(page.locator("main h1")).toBeVisible();
        await scan(`${s} (${mode})`);
      }
    }
    await page.getByRole("radio", { name: "Simple" }).click();
    await page.goto("/#/account");
    await scan("account");
    await page.goto("/#/impact");
    await expect(page.getByRole("heading", { name: "Estimated impact of the Green Computer on the globe" })).toBeVisible();
    await expect(page.locator(".impact-num").first()).toHaveText("7.36 TWh"); // central case at the default 10%
    await page.getByText("25%", { exact: true }).click();
    await expect(page.locator(".impact-num").first()).toHaveText("18.4 TWh");
    await scan("impact");
  });
}
