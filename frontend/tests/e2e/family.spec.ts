import { expect, test } from "@playwright/test";

import { BrainDailyPage } from "./pages/BrainDailyPage";

// Requires the backend API running at http://127.0.0.1:8000.

test.describe("family viewer", () => {
  test("owner grants consent and viewer sees a non-medical summary", async ({ page }) => {
    const app = new BrainDailyPage(page);
    await app.goto();

    // Register the viewer first (owner grants by email, so viewer must exist).
    await app.openTab("settings");
    await page.getByRole("button", { name: "注册", exact: true }).click();
    const viewerEmail = `viewer-${Date.now()}@example.com`;
    await page.getByTestId("auth-email").fill(viewerEmail);
    await page.getByTestId("auth-password").fill("StrongPass1");
    await page.getByRole("button", { name: "注册并登录" }).click();
    await page.getByTestId("auth-logout").click();

    // Register the owner and complete a session so the summary has data.
    await page.getByRole("button", { name: "注册", exact: true }).click();
    const ownerEmail = `owner-${Date.now()}@example.com`;
    await page.getByTestId("auth-email").fill(ownerEmail);
    await page.getByTestId("auth-password").fill("StrongPass1");
    await page.getByRole("button", { name: "注册并登录" }).click();
    await expect(page.getByTestId("auth-user-email")).toHaveText(ownerEmail);

    await app.openTab("session");
    await app.completeAllTasks();

    // Owner grants the viewer consent.
    await app.openTab("family");
    await page.getByTestId("grant-email").fill(viewerEmail);
    await page.getByTestId("grant-submit").click();
    await expect(page.getByTestId("outgoing-grants")).toContainText(viewerEmail);

    // Switch to the viewer and view the owner's summary.
    await app.openTab("settings");
    await page.getByTestId("auth-logout").click();
    await page.getByTestId("auth-email").fill(viewerEmail);
    await page.getByTestId("auth-password").fill("StrongPass1");
    await page.getByTestId("auth-submit").click();
    await expect(page.getByTestId("auth-user-email")).toHaveText(viewerEmail);

    await app.openTab("family");
    await expect(page.getByTestId("incoming-grants")).toContainText(ownerEmail);
    await page.locator('[data-testid^="view-"]').first().click();
    await expect(page.getByTestId("family-summary")).toBeVisible();
    // NFR-11: the summary exposes only aggregate counts, never raw trials.
    await expect(page.getByText("不提供疾病风险或临床结论")).toBeVisible();
  });
});
