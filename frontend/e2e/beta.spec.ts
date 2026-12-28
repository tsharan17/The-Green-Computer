import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

/** Public beta: the notice, the feedback form (against the real API and the e2e server's throwaway
 * database) and the optional ₹90 coffee. Razorpay is never contacted: Checkout's script and the three
 * coffee endpoints are replaced in the browser, so no order is created and no money can move. The
 * server-side payment checks are covered by backend/tests/api/test_public_beta.py. */

const ORDER = "order_E2Etest000001";
const PAYMENT = "pay_E2Etest000001";
const SIG = "a".repeat(64);

/** A stand-in for checkout.js: records the options and, on open(), acts out window.__rzpMode. */
const FAKE_CHECKOUT = `
window.Razorpay = function (options) {
  window.__rzpOptions = options;
  var failed = [];
  this.on = function (ev, fn) { if (ev === "payment.failed") failed.push(fn); };
  this.open = function () {
    var mode = window.__rzpMode || "success";
    setTimeout(function () {
      if (mode === "success") options.handler({ razorpay_order_id: options.order_id, razorpay_payment_id: "${PAYMENT}", razorpay_signature: "${SIG}" });
      else if (mode === "dismiss") options.modal.ondismiss();
      else failed.forEach(function (fn) { fn({ error: { description: "Card declined by the test bank." } }); });
    }, 0); // as fast as possible: the result must still show even if it beats the dialog's own close event
  };
};`;

async function mockCoffee(page: Page, verify: { status: number; body: object }) {
  // The test server has no Razorpay keys, so its content policy names no payment host. Allow Checkout's
  // script on the page, as a server with keys does.
  await page.route((u) => u.pathname === "/", async (r) => {
    const res = await r.fetch();
    const csp = res.headers()["content-security-policy"].replace("script-src 'self'", "script-src 'self' https://checkout.razorpay.com");
    await r.fulfill({ response: res, headers: { ...res.headers(), "content-security-policy": csp } });
  });
  const calls: { order: number; verify: unknown[] } = { order: 0, verify: [] };
  await page.route("https://checkout.razorpay.com/**", (r) => r.fulfill({ contentType: "application/javascript", body: FAKE_CHECKOUT }));
  await page.route("**/api/v1/support/coffee", (r) =>
    r.fulfill({ json: { enabled: true, key_id: "rzp_test_E2E", amount_paise: 9000, currency: "INR", test_mode: true } }));
  await page.route("**/api/v1/support/coffee/order", (r) => {
    calls.order += 1;
    return r.fulfill({ json: { order_id: ORDER, amount_paise: 9000, currency: "INR", key_id: "rzp_test_E2E", test_mode: true } });
  });
  await page.route("**/api/v1/support/coffee/verify", (r) => {
    calls.verify.push(r.request().postDataJSON());
    return r.fulfill({ status: verify.status, json: verify.body });
  });
  return calls;
}

test("beta notice, badge and About section are shown; the notice can be hidden", async ({ page }) => {
  // Contributions switched off, whatever keys the machine running the tests happens to have.
  await page.route("**/api/v1/support/coffee", (r) =>
    r.fulfill({ json: { enabled: false, key_id: null, amount_paise: 9000, currency: "INR", test_mode: false } }));
  await page.goto("/");
  const banner = page.getByRole("region", { name: "Public beta", exact: true });
  await expect(banner).toContainText("Green Computer is currently in Public Beta.");
  await expect(page.locator(".beta-badge").first()).toBeVisible();
  expect(await page.locator(".beta-badge").first().evaluate((el) => (el as HTMLElement).innerText)).toBe("PUBLIC BETA");
  await expect(page.getByRole("heading", { name: "About Public Beta" })).toBeVisible();
  await expect(page.getByText("Actual performance may vary depending on hardware configuration").first()).toBeVisible();
  // Contributions off: the coffee button is not offered at all.
  await expect(page.getByRole("button", { name: /buy me a coffee/i })).toHaveCount(0);
  await banner.getByRole("button", { name: "Hide this notice" }).click();
  await expect(banner).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("heading", { name: "About Public Beta" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Public beta", exact: true })).toHaveCount(0);
});

test("feedback: validation, then a stored message with a reference; dialog passes axe", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("region", { name: "Public beta", exact: true }).getByRole("button", { name: "Share Feedback" }).click();
  const dialog = page.getByRole("dialog", { name: "Share feedback" });
  await expect(dialog).toBeVisible();
  const axe = await new AxeBuilder({ page }).include("dialog[open]").analyze();
  expect(axe.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);

  await dialog.getByLabel("Type of feedback").selectOption({ label: "Feature Request" });
  await dialog.getByLabel("Feedback", { exact: true }).fill("short");
  await dialog.getByRole("button", { name: "Submit Feedback" }).click();
  await expect(dialog.getByRole("alert")).toContainText("at least 10 characters");

  await dialog.getByLabel("Feedback", { exact: true }).fill("E2E: please add a CSV export of the memory timeline.");
  await dialog.getByLabel("4", { exact: true }).check();
  await dialog.getByLabel("Email (optional)").fill("not-an-email");
  await dialog.getByRole("button", { name: "Submit Feedback" }).click();
  await expect(dialog.getByRole("alert")).toContainText("email address does not look right");

  await dialog.getByLabel("Email (optional)").fill("");
  const sent = page.waitForResponse((r) => r.url().endsWith("/api/v1/feedback") && r.request().method() === "POST");
  await dialog.getByRole("button", { name: "Submit Feedback" }).click();
  expect((await sent).status()).toBe(201);
  await expect(dialog).toContainText("Thank you for helping us improve Green Computer. Your feedback has been received!");
  await expect(dialog).toContainText(/FB-[0-9A-F]{8}/);
  await dialog.getByRole("button", { name: "Close" }).last().click();
  await expect(dialog).toBeHidden();
});

test("coffee: nav and footer, ₹90 modal, Checkout gets the server's order, success only after verify", async ({ page }) => {
  const calls = await mockCoffee(page, { status: 200, body: { ok: true, payment_id: PAYMENT, status: "captured", message: "Thank you for supporting Green Computer!" } });
  await page.goto("/");
  await expect(page.getByText("Enjoying Green Computer? Support independent development").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Buy Me a Coffee - ₹90" })).toBeVisible();
  await page.getByRole("button", { name: /buy me a coffee/i }).first().click();

  const dialog = page.getByRole("dialog", { name: /buy me a coffee/i });
  await expect(dialog).toContainText("₹90 per coffee");
  await expect(dialog).toContainText("Test mode: no real money is charged.");
  const axe = await new AxeBuilder({ page }).include("dialog[open]").analyze();
  expect(axe.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);

  await dialog.getByRole("button", { name: "Continue to Payment" }).click();
  await expect(dialog).toContainText("Thank you for supporting Green Computer!");
  await expect(dialog).toContainText("Your contribution helps us continue building better tools for the developer community.");
  await expect(dialog).toContainText(PAYMENT);
  await expect(dialog.getByText("Confirmed", { exact: true })).toBeVisible();
  const thanksAxe = await new AxeBuilder({ page }).include("dialog[open]").analyze();
  expect(thanksAxe.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);

  expect(calls.order).toBe(1);
  expect(calls.verify).toEqual([{ razorpay_order_id: ORDER, razorpay_payment_id: PAYMENT, razorpay_signature: SIG }]);
  const opts = await page.evaluate(() => {
    const o = (window as unknown as { __rzpOptions: Record<string, unknown> }).__rzpOptions;
    return { key: o.key, order_id: o.order_id, amount: o.amount, currency: o.currency };
  });
  expect(opts).toEqual({ key: "rzp_test_E2E", order_id: ORDER, amount: 9000, currency: "INR" });
});

test("coffee: a failed server check, a declined payment and a closed window never show thanks", async ({ page }) => {
  const calls = await mockCoffee(page, { status: 400, body: { detail: "The payment could not be verified. If money left your account, contact us with the payment id." } });
  await page.goto("/");
  const open = async () => {
    await page.getByRole("button", { name: /buy me a coffee/i }).first().click();
    return page.getByRole("dialog", { name: /buy me a coffee/i });
  };

  let dialog = await open();
  await dialog.getByRole("button", { name: "Continue to Payment" }).click();
  await expect(dialog.getByRole("alert")).toContainText("could not be verified");
  await expect(dialog.getByRole("alert")).toContainText(PAYMENT);
  await expect(dialog).not.toContainText("Thank you for supporting");
  await dialog.getByRole("button", { name: "Not now" }).click();

  await page.evaluate(() => { (window as unknown as { __rzpMode: string }).__rzpMode = "fail"; });
  dialog = await open();
  await dialog.getByRole("button", { name: "Continue to Payment" }).click();
  await expect(dialog.getByRole("alert")).toContainText("Card declined by the test bank.");
  await dialog.getByRole("button", { name: "Not now" }).click();

  await page.evaluate(() => { (window as unknown as { __rzpMode: string }).__rzpMode = "dismiss"; });
  dialog = await open();
  await dialog.getByRole("button", { name: "Continue to Payment" }).click();
  await expect(dialog.getByRole("button", { name: "Continue to Payment" })).toBeEnabled();
  await expect(dialog.getByRole("alert")).toHaveCount(0);
  await expect(dialog).not.toContainText("Thank you for supporting");
  expect(calls.verify).toHaveLength(1); // only the first, successful-looking Checkout reached verify
});

test("coffee: on a phone the nav item and dialog fit the screen", async ({ browser }) => {
  const ctx = await browser.newContext({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true });
  const page = await ctx.newPage();
  await mockCoffee(page, { status: 200, body: { ok: true, payment_id: PAYMENT, status: "captured" } });
  await page.goto("/");
  await page.getByRole("button", { name: /buy me a coffee/i }).first().click();
  const dialog = page.getByRole("dialog", { name: /buy me a coffee/i });
  await expect(dialog).toBeVisible();
  const box = await dialog.boundingBox();
  expect(box && box.x >= 0 && box.x + box.width <= 375).toBeTruthy();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1)).toBeTruthy();
  await ctx.close();
});
