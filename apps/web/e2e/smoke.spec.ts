import { expect, test } from "@playwright/test";

const SCARF_PROMPT =
  "I'm making a lightweight cotton scarf in plain weave with a 4x4 repeat and dimensions of 16x16, 18 cm wide and 160 cm long. Add a horizontal stripes motif with an invert effect, and give it a fringe finish.";

test("landing page and demo gallery render", async ({ page }) => {
  await page.goto("/#/");
  await expect(page.locator("h1").first()).toContainText(/WEAVE/i);
  await expect(page.getByRole("link", { name: /Open the studio/i }).first()).toBeVisible();

  await page.goto("/#/demo");
  await expect(
    page.getByRole("heading", { name: /Real outputs, frozen for exploring/i }),
  ).toBeVisible();
  await expect(page.getByTestId("gallery-card-scarf")).toBeVisible();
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
