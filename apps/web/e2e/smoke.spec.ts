import { expect, test, type Page } from "@playwright/test";

const TWILL_SCARF_PROMPT =
  "Design a scarf in 2/2 twill 8x8, colors navy and cream, 24 ends per cm, 22 picks per cm, 16 cm wide and 150 cm long, with a fringed finish.";
const PLAIN_PLACEMAT_PROMPT =
  "Design a placemat in plain weave 8x8, colors beige and brown.";
const VAGUE_PROMPT = "Make me something nice.";

const BANNED_SAMPLE_COPY =
  /Verified deterministic sample run|frozen fixture|No preview produced|\bbackend\b|\bschema\b|\bendpoint\b|colours/i;

async function expectNoHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow, "page should not scroll horizontally").toBeLessThanOrEqual(1);
}

test("landing page renders, nav works, and structure swatches start a design in one click", async ({
  page,
}) => {
  await page.goto("/#/");
  await expect(page.getByTestId("landing")).toBeVisible();
  await expect(page.locator("h1").first()).toContainText(/plain brief/i);
  await expect(page.getByRole("link", { name: /Explore the samples/i })).toHaveAttribute(
    "href",
    "#/samples",
  );
  await expect(
    page.locator(".site-header").getByRole("link", { name: /Open the studio/i }),
  ).toBeVisible();

  // Primary nav has the new Designs entry alongside the existing routes.
  const primaryNav = page.locator(".site-nav");
  for (const label of ["How it works", "Studio", "Samples", "Designs", "About"]) {
    await expect(primaryNav.getByRole("link", { name: label })).toBeVisible();
  }

  // The "How it works" anchor must find the demo section on the landing page.
  await primaryNav.getByRole("link", { name: "How it works" }).click();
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

  // Both landing structure sections link straight into the studio with start=1.
  const orbitLink = page.getByRole("link", {
    name: "Plain weave: start a design from this structure",
  });
  await expect(orbitLink).toHaveAttribute("href", /^#\/studio\?prompt=.*&start=1$/);
  const arcLink = page
    .locator(".arc__stage-wrap")
    .getByRole("link", { name: /^Twill 2\/2: .*Start a design from this structure\.$/ })
    .first();
  await expect(arcLink).toHaveAttribute("href", /^#\/studio\?prompt=.*&start=1$/);

  // About is a real route in the shell.
  await primaryNav.getByRole("link", { name: "About" }).click();
  await expect(page.getByTestId("about-page")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: /A brief is not a specification/i }),
  ).toBeVisible();

  // Designs is a real route too, with human copy and no raw ids.
  await primaryNav.getByRole("link", { name: "Designs" }).click();
  await expect(page.getByTestId("designs-page")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Your studio shelf." })).toBeVisible();
  await expect(page.getByTestId("designs-page")).not.toContainText(/dsg_|colour/i);

  // "How it works" works from any route: navigate home first, then scroll to the section.
  await primaryNav.getByRole("link", { name: "How it works" }).click();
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

  // Clicking a structure swatch auto-runs the design and opens its workspace.
  await orbitLink.click();
  await expect(page).toHaveURL(/#\/studio\/dsg_/, { timeout: 25_000 });
  await expect(page.getByTestId("studio-page")).toBeVisible();
  await expect(page.getByRole("tab", { name: "Cloth" })).toBeVisible({ timeout: 25_000 });
  await expect(page.getByRole("tab", { name: /Checks/ })).toHaveCount(0);
  await expect(page.locator(".studio-run-title")).toContainText(/placemat/i);
});

test("samples page shows cloth preview cards, a clean walkthrough, and unified /#/demo entry", async ({
  page,
}) => {
  await page.goto("/#/samples");
  await expect(page.getByTestId("gallery-page")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "See how a brief becomes cloth." }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: /Open the scarf sample/i })).toHaveAttribute(
    "href",
    "#/demo/scarf",
  );

  const keys = ["scarf", "cushion", "throw", "placemat"];
  for (const key of keys) {
    await expect(page.getByTestId(`gallery-card-${key}`)).toBeVisible();
  }
  await expect(page.getByTestId("gallery-card-scarf")).toHaveAttribute("href", "#/demo/scarf");

  // Edge cases stay directly linkable but are kept off the shelf.
  for (const key of ["apron", "invalid-symmetry", "unsupported-waffle", "clarify"]) {
    await expect(page.getByTestId(`gallery-card-${key}`)).toHaveCount(0);
  }

  // Four complete samples show real cloth previews; no edge-case props remain.
  await expect(page.locator(".gallery-grid .sample-card__cloth")).toHaveCount(4);
  await expect(page.locator(".gallery-grid .sample-card__prop")).toHaveCount(0);
  const firstPreview = page
    .getByTestId("gallery-card-scarf")
    .locator("img.sample-card__cloth");
  await expect(firstPreview).toBeVisible();
  await expect(firstPreview).toHaveAttribute("src", /^data:image\/svg\+xml/);

  // No status pills, banners, backend notes or raw meta copy on Samples.
  const galleryText = await page.getByTestId("gallery-page").innerText();
  expect(galleryText).not.toMatch(BANNED_SAMPLE_COPY);
  expect(galleryText).not.toContain("—");
  await expect(page.locator(".gallery-grid .status-chip")).toHaveCount(0);

  // Cleaned walkthrough sits below the grid.
  await expect(page.getByTestId("guided-demo-page")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "One brief, start to finish." }),
  ).toBeVisible();
  const demo = page.getByTestId("e2e-demo");
  await expect(demo).toBeVisible();
  await expect(page.getByTestId("e2e-panel-brief")).toBeVisible();
  await expect(demo).not.toContainText(/Verified deterministic sample run|frozen fixture/i);

  // Closing CTA is a single studio link.
  await expect(page.locator(".gallery-studio-cta").getByRole("link", { name: /Open the studio/i })).toHaveAttribute(
    "href",
    "#/studio",
  );

  // /#/demo opens the same unified Samples page.
  await page.goto("/#/demo");
  await expect(page.getByTestId("gallery-page")).toBeVisible();
  await expect(page.getByTestId("guided-demo-page")).toBeVisible();
  await expect(page.getByTestId("gallery-card-scarf")).toBeVisible();
});

test("guided walkthrough steps, edge-case toggles and result links still work", async ({
  page,
}) => {
  await page.goto("/#/samples");
  await expect(page.getByTestId("gallery-page")).toBeVisible();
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

  await page.getByTestId("e2e-prev").click();
  await expect(page.getByTestId("e2e-panel-source")).toBeVisible();
  await page.getByTestId("e2e-tab-result").click();
  const result = page.getByTestId("e2e-panel-result");
  await expect(result).toBeVisible();
  await expect(result.getByRole("link", { name: /Open this sample/i })).toHaveAttribute(
    "href",
    "#/demo/scarf",
  );
  await expect(result.getByRole("link", { name: /Start your own brief/i })).toHaveAttribute(
    "href",
    "#/studio",
  );
});

test("sample workspace outcomes: invalid opens Checks, clarify and unsupported show one panel", async ({
  page,
}) => {
  // Invalid symmetry: Checks tab exists, opens first, and explains the failure plainly.
  await page.goto("/#/demo/invalid-symmetry");
  await expect(page.getByTestId("studio-page")).toBeVisible();
  const checksTab = page.getByRole("tab", { name: /Checks/ });
  await expect(checksTab).toBeVisible();
  await expect(checksTab).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("studio-page")).toContainText("VAL-CON-001");
  await expect(page.getByTestId("studio-page")).toContainText("VAL-SYM-002");
  await expect(page.getByTestId("studio-page")).toContainText(
    "Requested symmetry 'vertical' is incompatible",
  );
  await expect(page.getByTestId("studio-page")).toContainText(
    "Matrix does not satisfy vertical symmetry",
  );
  const invalidText = await page.getByTestId("studio-page").innerText();
  expect(invalidText).not.toContain("SESSION_REALIZATION_FAILED");
  expect(invalidText).not.toContain("creative realization did not complete");
  expect(invalidText).not.toMatch(/This result is usable/i);
  await expect(page.getByTestId("export-bar")).toHaveCount(0);
  await expect(page.getByTestId("studio-page")).not.toContainText(/colours/i);

  // Vague brief: one outcome panel, no tabs.
  await page.goto("/#/demo/clarify");
  await expect(page.getByTestId("studio-page")).toBeVisible();
  const clarify = page.getByTestId("clarify-panel");
  await expect(clarify).toBeVisible();
  await expect(clarify).toContainText("A few details needed before weaving");
  await expect(clarify).toContainText("Which structure would you like to weave?");
  await expect(page.getByRole("tablist")).toHaveCount(0);
  await expect(page.getByTestId("export-bar")).toHaveCount(0);
  await expect(page.getByTestId("studio-page")).not.toContainText(/dsg_/);
  await expect(clarify.getByRole("link", { name: /Try your own brief/i })).toHaveAttribute(
    "href",
    /#\/studio\?prompt=Make%20me%20something%20nice/,
  );

  // Unsupported structure: one outcome panel, no tabs.
  await page.goto("/#/demo/unsupported-waffle");
  await expect(page.getByTestId("studio-page")).toBeVisible();
  const unsupported = page.getByTestId("unsupported-panel");
  await expect(unsupported).toBeVisible();
  await expect(unsupported).toContainText("Waffle isn't supported yet");
  await expect(unsupported).toContainText("Supported structures");
  await expect(page.getByRole("tablist")).toHaveCount(0);
  await expect(page.getByTestId("export-bar")).toHaveCount(0);
  await expect(page.getByTestId("studio-page")).not.toContainText(/dsg_/);
});

test("live studio submits a brief, renders the compact workspace, exports, and shows a human name in Designs", async ({
  page,
}) => {
  await page.goto("/#/studio");
  await expect(page.getByRole("heading", { name: "What shall we weave?" })).toBeVisible();

  await page.getByLabel("Your brief").fill(TWILL_SCARF_PROMPT);
  await page.getByRole("button", { name: /Weave this design/i }).click();

  const resultTabs = page.getByRole("tablist", { name: "Result views" });
  const clothTab = resultTabs.getByRole("tab", { name: "Cloth" });
  await expect(clothTab).toBeVisible({ timeout: 25_000 });
  await expect(clothTab).toHaveAttribute("aria-selected", "true");
  await expect(resultTabs.getByRole("tab", { name: "Draft" })).toBeVisible();
  await expect(resultTabs.getByRole("tab", { name: "Details" })).toBeVisible();
  await expect(resultTabs.getByRole("tab", { name: /Checks/ })).toHaveCount(0);

  // Human-friendly run title, clean check status, no raw ids in the primary view.
  await expect(page.locator(".studio-run-title")).toHaveText(/Scarf · 2\/2 twill/i);
  await expect(page.locator(".check-status")).toContainText("All checks passed");
  const stageText = await page.locator(".studio-stage").innerText();
  expect(stageText).not.toContain("dsg_");
  expect(stageText).not.toMatch(/colours/i);

  // The 3D loom simulation is the default view; the 2D pattern is one switch away.
  await expect(page.getByTestId("loom-view")).toBeVisible();
  await expect(page.getByTestId("matrix-panel")).toHaveCount(0);
  await page.getByRole("button", { name: "2D pattern" }).click();
  await expect(page.getByTestId("matrix-panel")).toBeVisible();
  await expect(page.getByTestId("matrix-canvas")).toBeVisible();

  await page.getByRole("button", { name: "Table", exact: true }).click();
  await expect(
    page.getByRole("region", { name: "Interlacement matrix table" }),
  ).toBeVisible();

  await page.getByRole("button", { name: "3D loom" }).click();
  await expect(page.getByTestId("loom-view")).toBeVisible();

  // Export is a labeled menu that lives on complete runs.
  await page.getByTestId("export-toggle").click();
  const menu = page.getByRole("menu", { name: "Export design" });
  await expect(menu).toBeVisible();
  const weaveLink = menu.getByRole("menuitem", { name: /\.weave source/i });
  await expect(weaveLink).toBeVisible();
  const weaveHref = await weaveLink.getAttribute("href");
  expect(weaveHref ?? "").toMatch(/^\/api\/v1\/designs\/[^/]+\/export\?format=weave/);
  await page.keyboard.press("ArrowDown");
  await expect(weaveLink).toBeFocused();
  await page.keyboard.press("ArrowDown");
  await expect(menu.getByRole("menuitem", { name: /JSON data/i })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(menu).toHaveCount(0);
  await expect(page.getByTestId("export-toggle")).toBeFocused();

  // Details carries the checks summary on a clean run.
  await resultTabs.getByRole("tab", { name: "Details" }).click();
  await expect(page.getByTestId("checks-summary")).toContainText("Every check passed.");

  // Draft tab shows the draft without the legacy simulation controls.
  await resultTabs.getByRole("tab", { name: "Draft" }).click();
  await expect(page.locator("#draft")).toBeVisible();
  await expect(page.getByTestId("simulation-controls")).toHaveCount(0);

  // Designs lists a human name, never the prompt or the raw id.
  await page.locator(".site-nav").getByRole("link", { name: "Designs" }).click();
  await expect(page.getByTestId("designs-page")).toBeVisible();
  await expect(page.getByTestId("designs-page")).toContainText("Scarf · 2/2 twill", {
    timeout: 10_000,
  });
  const designsText = await page.getByTestId("designs-page").innerText();
  expect(designsText).not.toMatch(/dsg_|^Design a|\bAPI\b|\bbackend\b|\bendpoint\b/i);
});

test("studio examples start instantly and the Edit brief drawer creates a new run", async ({
  page,
}) => {
  await page.goto("/#/studio");
  await expect(page.getByRole("heading", { name: "What shall we weave?" })).toBeVisible();

  // Clicking a Studio example immediately runs the brief.
  await page.getByRole("button", { name: /^Clarify: needs details/i }).click();
  const clarifyPanel = page.getByTestId("clarify-panel");
  await expect(clarifyPanel).toBeVisible({ timeout: 25_000 });
  await expect(clarifyPanel).toContainText("A few details needed before weaving");
  await expect(page.getByRole("tablist")).toHaveCount(0);
  await expect(page.getByTestId("export-bar")).toHaveCount(0);
  const revise = clarifyPanel.getByRole("button", { name: "Revise brief" });
  await expect(revise).toBeVisible();

  // Revise brief opens the drawer; submitting there weaves a new result.
  await revise.click();
  const dialog = page.getByRole("dialog", { name: "Edit brief" });
  await expect(dialog).toBeVisible();
  await dialog.getByLabel("Your brief").fill(PLAIN_PLACEMAT_PROMPT);
  await dialog.getByRole("button", { name: /Weave this design/i }).click();
  await expect(dialog).toHaveCount(0, { timeout: 25_000 });

  await expect(page.getByRole("tab", { name: "Cloth" })).toBeVisible({ timeout: 25_000 });
  await expect(page.locator(".studio-run-title")).toHaveText(/Placemat · Plain weave/i);
  await expect(page.getByRole("tab", { name: /Checks/ })).toHaveCount(0);
  await expect(page.getByRole("tab", { name: "Details" })).toBeVisible();
  await expect(page.getByTestId("export-bar")).toBeVisible();

  // The sample brief drawer opens read-only from a sample workspace.
  await page.goto("/#/demo/scarf");
  await expect(page.getByRole("tab", { name: "Cloth" })).toBeVisible();
  await page.getByTestId("brief-toggle").click();
  const sampleDialog = page.getByRole("dialog", { name: "Sample brief" });
  await expect(sampleDialog).toBeVisible();
  await expect(sampleDialog).toContainText("Design a scarf in 2/2 twill");
  await expect(sampleDialog.getByRole("link", { name: /Try your own brief/i })).toBeVisible();
  await sampleDialog.getByRole("button", { name: "Close brief" }).click();
  await expect(sampleDialog).toHaveCount(0);
  await expect(page.getByTestId("brief-toggle")).toBeFocused();

  // Sample exports download a source file and show a clean toast.
  await page.getByTestId("export-toggle").click();
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("menuitem", { name: /\.weave source/i }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toMatch(/\.weave$/);
  const toast = page.locator(".toast");
  await expect(toast).toHaveText("Source file downloaded.");
  expect(await toast.innerText()).not.toMatch(/frozen|server/i);
});

test("studio prompt link without start fills the brief and waits for submit", async ({ page }) => {
  const prompt = "Design a placemat in plain weave 8x8, colors beige and brown.";
  await page.goto(`/#/studio?prompt=${encodeURIComponent(prompt)}`);
  await expect(page.getByRole("heading", { name: "What shall we weave?" })).toBeVisible();
  await expect(page.getByLabel("Your brief")).toHaveValue(prompt);
  await expect(page.getByRole("tab", { name: "Cloth" })).toHaveCount(0);
  expect(page.url()).not.toContain("start=1");
});

test("auto-start failure stays on the start screen with a retryable error", async ({ page }) => {
  let blocked = false;
  await page.route("**/api/v1/designs", async (route) => {
    if (route.request().method() === "POST" && !blocked) {
      blocked = true;
      await route.abort();
      return;
    }
    await route.continue();
  });

  await page.goto(
    `/#/studio?prompt=${encodeURIComponent(PLAIN_PLACEMAT_PROMPT)}&start=1`,
  );
  await expect(page.getByRole("heading", { name: "What shall we weave?" })).toBeVisible();
  await expect(page.getByLabel("Your brief")).toHaveValue(PLAIN_PLACEMAT_PROMPT);
  expect(page.url()).not.toContain("start=1");

  const alert = page.locator(".error-card");
  await expect(alert).toBeVisible({ timeout: 15_000 });
  await expect(alert).toContainText("That request did not finish");
  await expect(alert).toContainText("Could not reach the local WEAVE service. Start it and try again.");
  await expect(alert).not.toContainText(/NETWORK_ERROR|HTTP/);
  await expect(page.getByRole("tab", { name: "Cloth" })).toHaveCount(0);

  await alert.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByRole("tab", { name: "Cloth" })).toBeVisible({ timeout: 25_000 });
  await expect(page).toHaveURL(/#\/studio\/dsg_/);
});

test("mobile: start composer fits above the fold and live results are stage-first", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/#/studio");
  await expect(page.getByRole("heading", { name: "What shall we weave?" })).toBeVisible();
  await expectNoHorizontalOverflow(page);

  const textarea = page.getByLabel("Your brief");
  const submit = page.getByRole("button", { name: /Weave this design/i });
  await expect(textarea).toBeVisible();
  await expect(submit).toBeVisible();
  const textareaBox = await textarea.boundingBox();
  const submitBox = await submit.boundingBox();
  expect((textareaBox?.y ?? 9999) + (textareaBox?.height ?? 0)).toBeLessThanOrEqual(844);
  expect((submitBox?.y ?? 9999) + (submitBox?.height ?? 0)).toBeLessThanOrEqual(844);

  // Deep link auto-start on mobile lands stage-first.
  await page.goto(
    `/#/studio?prompt=${encodeURIComponent(PLAIN_PLACEMAT_PROMPT)}&start=1`,
  );
  await expect(page.getByRole("tab", { name: "Cloth" })).toBeVisible({ timeout: 25_000 });
  await expect(page.getByTestId("loom-view")).toBeVisible();
  const loomBox = await page.locator("#loom").boundingBox();
  expect(loomBox?.y ?? 9999).toBeLessThan(520);
  await expectNoHorizontalOverflow(page);
  await expect(page.getByTestId("export-bar")).toBeVisible();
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
  await expect(page.getByTestId("loom-fallback")).toBeVisible();
  await expect(page.getByTestId("loom-view")).toHaveAttribute("data-renderer", "fallback");
  await expect(page.getByText(/WebGL|3D view/i).first()).toBeVisible();

  // Switching to the 2D pattern still renders the canvas grid for the same sample.
  await page.getByRole("button", { name: "2D pattern" }).click();
  await expect(page.getByTestId("matrix-panel")).toBeVisible();
  await expect(page.getByTestId("matrix-canvas")).toBeVisible();
});
