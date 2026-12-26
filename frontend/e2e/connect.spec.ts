import { expect, test } from "@playwright/test";

test("setup page: reachable from the menu, and the address it shows is a working MCP server", async ({ page, request }) => {
  await page.goto("/");
  await page.getByRole("navigation", { name: "Site" }).getByRole("link", { name: "Use with AI" }).click();
  await expect(page.getByRole("heading", { name: "Use it with your AI assistant" })).toBeVisible();
  const address = await page.locator(".copy-box code").first().innerText();
  const r = await request.post(address, {
    headers: { accept: "application/json, text/event-stream" },
    data: { jsonrpc: "2.0", id: 1, method: "tools/list", params: {} },
  });
  expect(r.ok()).toBeTruthy();
  // The page lists the server's tools by title, so the two must agree.
  const titles = (await r.json()).result.tools.map((t: { title: string }) => t.title).sort();
  expect((await page.locator(".connect .pub-card h3").allInnerTexts()).sort()).toEqual(titles);
});

test("setup page: copy works, and the page fits a phone", async ({ browser }) => {
  const ctx = await browser.newContext({ viewport: { width: 375, height: 812 }, permissions: ["clipboard-read", "clipboard-write"] });
  const page = await ctx.newPage();
  await page.goto("/#/connect");
  await page.getByRole("button", { name: "Copy the connection address" }).click();
  await expect(page.getByText("Copied")).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toMatch(/\/mcp$/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1)).toBeTruthy();
  await ctx.close();
});
