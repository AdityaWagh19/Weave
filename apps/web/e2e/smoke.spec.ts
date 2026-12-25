import { expect, test } from "@playwright/test";

const SCARF_PROMPT =
  "I'm making a lightweight cotton scarf in plain weave with a 4x4 repeat and dimensions of 16x16, 18 cm wide and 160 cm long. Add a horizontal stripes motif with an invert effect, and give it a fringe finish.";

test("landing page renders, navigates to About, and jumps back to How it works", async ({
  page,
}) => {
  await page.goto("/#/");
  await expect(page.getByTestId("landing")).toBeVisible();
  await expect(page.locator("h1").first()).toContainText(/plain brief/i);
  await expect(page.getByRole("link", { name: /See a live end-to-end example/i })).toBeVisible();
  await expect(
    page.locator(".site-header").getByRole("link", { name: /Open the studio/i }),
  ).toBeVisible();

  // The "How it works" anchor must find the demo section on the landing page.
  await page.locator(".site-nav").getByRole("link", { name: "How it works" }).click();
  await expect
    .poll(
      async () =>
        page.evaluate(() => {
          const el = document.getElementById("how-it-works");
          if (!el) return false;
          const rect = el.getBoundingClientRect();
          return rect.top > 20 && rect.top < 220;
        }),
      { timeout: 10_000 },
    )
    .toBe(true);
  await expect(page.getByTestId("e2e-demo")).toBeVisible();

  // About is a real route in the new shell.
  await page.locator(".site-nav").getByRole("link", { name: "About" }).click();
  await expect(page.getByTestId("about-page")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: /A brief is not a specification/i }),
  ).toBeVisible();

  // "How it works" works from any route: navigate home first, then scroll to the section.
  await page.locator(".site-nav").getByRole("link", { name: "How it works" }).click();
  await expect(page.getByTestId("landing")).toBeVisible();
  await expect
    .poll(
      async () =>
        page.evaluate(() => {
          const el = document.getElementById("how-it-works");
          if (!el) return 9999;
          return Math.round(el.getBoundingClientRect().top);
        }),
      { timeout: 10_000 },
    )
    .toBeLessThan(200);
});

test("samples gallery renders frozen sample cards", async ({ page }) => {
  await page.goto("/#/samples");
  await expect(page.getByTestId("gallery-page")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: /Real briefs, frozen for exploring/i }),
  ).toBeVisible();
  await expect(page.getByTestId("gallery-card-scarf")).toBeVisible();
  await expect(page.getByTestId("gallery-card-scarf")).toHaveAttribute("href", "#/demo/scarf");
  await expect(page.getByTestId("gallery-card-invalid-symmetry")).toBeVisible();
  await expect(page.getByTestId("gallery-card-invalid-symmetry")).toHaveAttribute(
    "href",
    "#/demo/invalid-symmetry",
  );
});

test("guided demo walks through the frozen sample run", async ({ page }) => {
  await page.goto("/#/demo");
  await expect(page.getByTestId("guided-demo-page")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: /One brief, followed all the way through/i }),
  ).toBeVisible();

  const demo = page.getByTestId("e2e-demo");
  await expect(demo).toBeVisible();
  await expect(demo).toContainText("Verified deterministic sample run");
  await expect(demo).toContainText("frozen fixture, not live backend state");
  await expect(page.getByTestId("e2e-panel-brief")).toBeVisible();

  // Tabs are keyboard-accessible and switch steps.
  await page.getByTestId("e2e-tab-interpretation").click();
  const interpretation = page.getByTestId("e2e-panel-interpretation");
  await expect(interpretation).toBeVisible();
  await expect(interpretation).toContainText("Twill");
  await expect(interpretation).toContainText("navy");
  await expect(interpretation).toContainText("16 × 150 cm");

  // Previous / next controls advance through the stepper.
  await page.getByTestId("e2e-next").click();
  await expect(page.getByTestId("e2e-panel-clarify")).toBeVisible();
  await page.getByTestId("e2e-ambiguous-toggle").click();
  const ambiguous = page.getByTestId("e2e-ambiguous-panel");
  await expect(ambiguous).toContainText("Make me something nice.");
  await expect(ambiguous).toContainText("Which structure would you like to weave?");

  await page.getByTestId("e2e-tab-validation").click();
  await expect(page.getByTestId("e2e-panel-validation")).toBeVisible();
  await page.getByTestId("e2e-fail-toggle").click();
  const failPanel = page.getByTestId("e2e-fail-panel");
  await expect(failPanel).toContainText("VAL-CON-001");
  await expect(failPanel).toContainText("VAL-SYM-002");

  await page.getByTestId("e2e-tab-result").click();
  const result = page.getByTestId("e2e-panel-result");
  await expect(result).toBeVisible();
  await expect(
    result.getByRole("link", { name: /Open this sample in the workspace/i }),
  ).toHaveAttribute("href", "#/demo/scarf");
  await expect(result.getByRole("link", { name: /Start your own brief/i })).toHaveAttribute(
    "href",
    "#/studio",
  );
});

test("live studio submits a prompt through the API and renders the full workspace", async ({
  page,
}) => {
  await page.goto("/#/studio");
  await expect(page.getByRole("heading", { name: "What shall we weave?" })).toBeVisible();

  await page.getByLabel("Your brief").fill(SCARF_PROMPT);
  await page.getByRole("button", { name: /Weave this design/i }).click();

  await expect(page.getByRole("heading", { name: /Matrix, cell by cell/i })).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByTestId("matrix-panel")).toBeVisible();
  await expect(page.getByTestId("loom-view")).toBeVisible();
  await expect(page.getByTestId("export-bar")).toBeVisible();

  await page.getByRole("button", { name: /Table/i }).first().click();
  await expect(
    page.getByRole("region", { name: "Interlacement matrix table" }),
  ).toBeVisible();

  const weaveHref = await page
    .getByTestId("export-bar")
    .getByRole("link", { name: ".weave" })
    .getAttribute("href");
  expect(weaveHref ?? "").toMatch(/^\/api\/v1\/designs\/[^/]+\/export\?format=weave/);
});

test("sample workspace renders with non-WebGL loom fallback", async ({ page }) => {
  await page.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (
      this: HTMLCanvasElement,
      type: string,
      ...args: unknown[]
    ) {
      if (String(type).toLowerCase().startsWith("webgl")) return null;
      return (original as unknown as (...a: unknown[]) => unknown).apply(this, [type, ...args]);
    } as typeof HTMLCanvasElement.prototype.getContext;
  });

  await page.goto("/#/demo/scarf");
  await expect(page.getByTestId("studio-page")).toBeVisible();
  await expect(page.getByTestId("matrix-panel")).toBeVisible();
  await expect(page.getByTestId("loom-fallback")).toBeVisible();
  await expect(page.getByTestId("loom-view")).toHaveAttribute("data-renderer", "fallback");
  await expect(page.getByText(/WebGL|3D view/i).first()).toBeVisible();
});
