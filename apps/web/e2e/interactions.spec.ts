import { expect, test } from "@playwright/test";

const THROW_PROMPT = "Design a throw in 2/2 twill 12x12, colors plum and sand.";

test("live simulation steps one pick at a time, resumes to the end, and can run to end from More", async ({
  page,
}) => {
  await page.goto("/#/studio");
  await page.getByLabel("Your brief").fill(THROW_PROMPT);
  await page.getByRole("button", { name: /Weave this design/i }).click();
  await expect(page.getByRole("tab", { name: "Cloth" })).toBeVisible({ timeout: 25_000 });
  await expect(page.getByTestId("simulation-controls")).toBeVisible();

  const pick = page.getByTestId("loom-pick").locator("strong");
  const step = page.getByRole("button", { name: "Step one pick" });
  const reset = page.getByRole("button", { name: "Reset simulation" });

  await reset.click();
  await expect(page.getByRole("button", { name: "Run simulation" })).toBeVisible();
  await expect(pick).toHaveText("0");
  await expect(page.getByTestId("loom-pick")).toContainText("/ 12");

  await step.click();
  await expect(pick).toHaveText("1");
  await expect(page.getByRole("button", { name: "Pause simulation" })).toBeVisible();
  await step.click();
  await expect(pick).toHaveText("2");

  await page.getByRole("button", { name: "Pause simulation" }).click();
  await expect(page.getByRole("button", { name: "Resume simulation" })).toBeVisible();
  await expect(step).toBeDisabled();
  await page.getByRole("button", { name: "Resume simulation" }).click();
  await expect(page.getByRole("button", { name: "Replay simulation" })).toBeVisible({
    timeout: 15_000,
  });
  await expect(pick).toHaveText("12");

  await reset.click();
  await expect(pick).toHaveText("0");
  await step.click();
  await expect(pick).toHaveText("1");
  await page.getByRole("button", { name: "More" }).click();
  await page.getByRole("button", { name: "Run simulation to end" }).click();
  await expect(page.getByRole("button", { name: "Replay simulation" })).toBeVisible({
    timeout: 15_000,
  });
  await expect(pick).toHaveText("12");
});

test("3D loom supports a cloth close-up, turntable spin, and keyboard orbit", async ({ page }) => {
  await page.goto("/#/demo/scarf");
  const host = page.getByTestId("loom-canvas-host");
  const canvas = host.locator("canvas");
  await expect(canvas).toBeVisible({ timeout: 15_000 });
  await page.waitForTimeout(900);
  await expect(host).toHaveAttribute("tabindex", "0");
  await expect(host).toHaveAttribute("role", "group");

  const spin = page.getByRole("button", { name: "Auto-rotate 3D view" });
  await expect(spin).toHaveAttribute("aria-pressed", "false");
  await spin.click();
  await expect(spin).toHaveAttribute("aria-pressed", "true");
  await spin.click();
  await expect(spin).toHaveAttribute("aria-pressed", "false");
  await page.waitForTimeout(300);

  const before = await canvas.screenshot();
  await page.getByRole("button", { name: "Cloth close-up view" }).click();
  await page.waitForTimeout(500);
  const cloth = await canvas.screenshot();
  expect(Buffer.compare(before, cloth)).not.toBe(0);

  await host.focus();
  await page.keyboard.press("ArrowRight");
  await page.waitForTimeout(500);
  const orbited = await canvas.screenshot();
  expect(Buffer.compare(cloth, orbited)).not.toBe(0);

  await page.keyboard.press("r");
  await page.waitForTimeout(500);
  await host.dblclick({ position: { x: 24, y: 24 } });
  await expect(page.getByTestId("loom-view")).toHaveAttribute("data-renderer", "webgl");
});
