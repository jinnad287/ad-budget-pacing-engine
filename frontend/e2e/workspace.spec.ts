import { test, expect, type Page } from "@playwright/test";

async function signIn(page: Page, role: "Admin" | "Editor" | "Viewer") {
  await page.goto("/login");
  await page.getByRole("button", { name: new RegExp("^" + role) }).click();
  await expect(page.getByText("Accounts to review")).toBeVisible();
}

test("protected routes restore an HttpOnly session and logout revokes it", async ({
  page,
}) => {
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
  await signIn(page, "Admin");
  const cookie = (await page.context().cookies()).find(
    (c) => c.name === "adpulse_session",
  );
  expect(cookie?.httpOnly).toBe(true);
  expect(cookie?.sameSite).toBe("Strict");
  await page.reload();
  await expect(page.getByText("Accounts to review")).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/rules");
  await expect(page).toHaveURL(/\/login$/);
});

test("viewers compare campaign periods without write controls", async ({
  page,
}) => {
  await signIn(page, "Viewer");
  await page.getByRole("link", { name: "Campaigns", exact: true }).click();
  await page.getByLabel("Start date").fill("2026-04-09");
  await page.getByRole("button", { name: "Compare" }).click();
  await expect(page.getByText(/Compared with 2026-04-02/)).toBeVisible();
  await expect(page.getByText("$9,100.00", { exact: true })).toBeVisible();
  await page.goto("/rules");
  await expect(
    page.getByRole("heading", { name: "Budget rules" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Create rule" })).toHaveCount(
    0,
  );
});

test("editor creates a conditional preview and cannot approve", async ({
  page,
}) => {
  await signIn(page, "Editor");
  await page.getByRole("link", { name: "Automation" }).click();
  await page.getByRole("button", { name: "Create rule" }).click();
  await page.getByLabel("Condition").selectOption("CPA");
  await page.getByLabel("Threshold").fill("60");
  await page.getByRole("button", { name: "Run simulation" }).click();
  await expect(
    page.getByText("Preview saved. Budget unchanged."),
  ).toBeVisible();
  const id = await page.getByRole("dialog").getByRole("heading").innerText();
  expect(id).toMatch(/^Preview #\d+$/);
  await page.getByRole("button", { name: "View approval queue" }).click();
  await expect(
    page.getByText(id.replace("Preview", "DRY_RUN"), { exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Review" })).toHaveCount(0);
});

test("mobile navigation opens the optimizer and preserves the allocation total", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await signIn(page, "Admin");
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Intelligence" }).click();
  await page.getByRole("link", { name: "Budget Optimizer" }).click();
  const total = page.getByText(/daily budget preserved/);
  await expect(total).toBeVisible();
  const before = await total.innerText();
  const result = page.waitForResponse((r) => r.url().includes("limit=11"));
  await page.getByLabel("Maximum budget change").press("ArrowRight");
  expect((await result).ok()).toBe(true);
  await expect(total).toHaveText(before);
  expect(
    await page.evaluate(() => document.body.scrollWidth),
  ).toBeLessThanOrEqual(390);
});
