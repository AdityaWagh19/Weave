import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs/promises";

const TWILL_SCARF_PROMPT =
  "Design a scarf in 2/2 twill 8x8, colors navy and cream, 24 ends per cm, 22 picks per cm, 16 cm wide and 150 cm long, with a fringed finish.";
const PLAIN_PLACEMAT_PROMPT =
  "Design a placemat in plain weave 8x8, colors beige and brown.";
const THROW_PROMPT = "Design a throw in 2/2 twill 12x12, colors plum and sand.";
const VAGUE_PROMPT = "Make me something nice.";
const UNSUPPORTED_PROMPT = "Weave a waffle weave bath towel in cream cotton.";
const INVALID_PROMPT =
  "A cotton 2/2 twill, 8 by 8, with max float warp 2 crossings and symmetry vertical.";

async function expectNoHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow, "page should not scroll horizontally").toBeLessThanOrEqual(1);
}

test("New brief leaves the live workspace and direct hash navigation resets it", async ({ page }) => {
  await page.goto("/#/studio");
  await page.getByLabel("Your brief").fill(PLAIN_PLACEMAT_PROMPT);
  await page.getByRole("button", { name: /Weave this design/i }).click();
  await expect(page.getByRole("tab", { name: "Cloth" })).toBeVisible({ timeout: 25_000 });
  await expect(page).toHaveURL(/#\/studio\/dsg_/);
  const designUrl = page.url();

  await page.getByRole("link", { name: "New brief" }).click();
  await expect(page.getByRole("heading", { name: "What shall we weave?" })).toBeVisible();
  await expect(page).toHaveURL(/#\/studio$/);
  await expect(page.getByRole("tablist", { name: "Result views" })).toHaveCount(0);
  await expect(page.getByTestId("export-bar")).toHaveCount(0);

  // Deep-link load, then direct hash navigation back to the start screen.
  await page.goto(designUrl);
  await expect(page.getByRole("tab", { name: "Cloth" })).toBeVisible({ timeout: 25_000 });
  await page.evaluate(() => {
    window.location.hash = "#/studio";
  });
  await expect(page.getByRole("heading", { name: "What shall we weave?" })).toBeVisible();
  await expect(page.getByTestId("export-bar")).toHaveCount(0);
});

test("brief drawer sits above the header and closes with a pointer on desktop and mobile", async ({
  page,
}) => {
  for (const viewport of [
    { width: 1280, height: 900 },
    { width: 390, height: 844 },
  ]) {
    await page.setViewportSize(viewport);
    await page.goto("/#/demo/scarf");
    await expect(page.getByRole("tab", { name: "Cloth" })).toBeVisible();
    await page.getByTestId("brief-toggle").click();
    const dialog = page.getByRole("dialog", { name: "Sample brief" });
    await expect(dialog).toBeVisible();
    const close = dialog.getByRole("button", { name: "Close brief" });
    await expect(close).toBeVisible();
    const hitClose = await close.evaluate((button) => {
      const rect = button.getBoundingClientRect();
      const x = rect.left + rect.width / 2;
      const y = rect.top + rect.height / 2;
      const top = document.elementFromPoint(x, y);
      return Boolean(top && (top === button || button.contains(top))) && rect.top >= 0;
    });
    expect(hitClose, `close button reachable at ${viewport.width}px`).toBe(true);
    await close.click();
    await expect(dialog).toHaveCount(0);
    await expect(page.getByTestId("brief-toggle")).toBeFocused();
  }
});

test("completed transport replays reset then run, disables invalid controls, and keeps More in view", async ({
  page,
}) => {
  await page.goto("/#/studio");
  await page.getByLabel("Your brief").fill(THROW_PROMPT);
  await page.getByRole("button", { name: /Weave this design/i }).click();
  await expect(page.getByRole("tab", { name: "Cloth" })).toBeVisible({ timeout: 25_000 });
  await expect(page.getByTestId("simulation-controls")).toBeVisible();

  const step = page.getByRole("button", { name: "Step one pick" });
  const reset = page.getByRole("button", { name: "Reset simulation" });
  const replay = page.getByRole("button", { name: "Replay simulation" });
  // Deterministic simulation ids can share a stored row across reruns; if a
  // prior run left this session at created, start it so Replay is exercised
  // from Completed.
  const runButton = page.getByRole("button", { name: "Run simulation" });
  if ((await runButton.count()) > 0) {
    // The first REST snapshot can briefly show Run before the socket snapshot
    // confirms the run is already Completed; only click if it stays available.
    await runButton.click({ timeout: 2000 }).catch(() => {});
  }
  await expect(replay).toBeVisible({ timeout: 15_000 });
  await expect(step).toBeDisabled();
  await expect(reset).toBeEnabled();

  // More menu opens inside the viewport and its terminal-state actions are disabled.
  await page.getByRole("button", { name: "More" }).click();
  const moreMenu = page.getByRole("group", { name: "More simulation controls" });
  await expect(moreMenu).toBeVisible();
  const forward = moreMenu.getByRole("button", { name: /Fast-forward/ });
  const stop = moreMenu.getByRole("button", { name: "Stop simulation" });
  await expect(forward).toBeDisabled();
  await expect(stop).toBeDisabled();
  const rect = await moreMenu.boundingBox();
  expect(rect).not.toBeNull();
  expect((rect?.x ?? -1) >= 0).toBe(true);
  expect((rect?.y ?? -1) >= 0).toBe(true);
  expect((rect?.x ?? 9999) + (rect?.width ?? 0)).toBeLessThanOrEqual(1280);
  expect((rect?.y ?? 9999) + (rect?.height ?? 0)).toBeLessThanOrEqual(900);
  await page.keyboard.press("Escape");
  await expect(moreMenu).toHaveCount(0);

  // Replay sends reset then run.
  const commands: string[] = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && request.url().includes("/commands")) {
      try {
        commands.push(JSON.parse(request.postData() ?? "{}").command);
      } catch {
        /* ignore */
      }
    }
  });
  await replay.click();
  await expect.poll(() => commands).toEqual(["reset", "run"]);
  await expect(replay).toBeVisible({ timeout: 15_000 });
  await expect(step).toBeDisabled();

  // A manual reset shows Pick 0 / N and a Run button.
  await reset.click();
  await expect(page.getByTestId("loom-pick")).toContainText("0");
  await expect(page.getByTestId("loom-pick")).toContainText("/ 12");
  await expect(page.getByRole("button", { name: "Run simulation" })).toBeVisible();

  // Forced command refusal uses friendly copy, not the raw server message.
  await page.route("**/api/v1/simulations/*/commands", async (route) => {
    await route.fulfill({
      status: 409,
      contentType: "application/json",
      body: JSON.stringify({
        error: {
          code: "STATE_CONFLICT",
          message:
            "Command 'reset' is not allowed while simulation status is 'completed'.",
          stage: "simulation",
        },
      }),
    });
  });
  await reset.click();
  const alert = page.getByRole("alert");
  await expect(alert).toContainText("That action isn't available right now.");
  await expect(alert).not.toContainText("Command 'reset'");
  await expect(alert).not.toContainText("Command refused");
  await alert.getByRole("button", { name: "Dismiss" }).click();
  await expect(alert).toHaveCount(0);

  // The More menu also stays inside a 390x844 mobile viewport.
  await page.unroute("**/api/v1/simulations/*/commands");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "More" }).click();
  const mobileMenu = page.getByRole("group", { name: "More simulation controls" });
  await expect(mobileMenu).toBeVisible();
  const mobileBox = await mobileMenu.boundingBox();
  expect(mobileBox).not.toBeNull();
  expect((mobileBox?.x ?? -1) >= 0).toBe(true);
  expect((mobileBox?.y ?? -1) >= 0).toBe(true);
  expect((mobileBox?.x ?? 9999) + (mobileBox?.width ?? 0)).toBeLessThanOrEqual(390);
  expect((mobileBox?.y ?? 9999) + (mobileBox?.height ?? 0)).toBeLessThanOrEqual(844);
  await page.keyboard.press("Escape");
  await expect(mobileMenu).toHaveCount(0);
});

test("live exports match their labels and produce the promised files", async ({ page }) => {
  await page.goto("/#/studio");
  await page.getByLabel("Your brief").fill(PLAIN_PLACEMAT_PROMPT);
  await page.getByRole("button", { name: /Weave this design/i }).click();
  await expect(page.getByRole("tab", { name: "Cloth" })).toBeVisible({ timeout: 25_000 });

  const menu = () => page.getByRole("menu", { name: "Export design" });

  await page.getByTestId("export-toggle").click();
  const jsonDownloadPromise = page.waitForEvent("download");
  await menu().getByRole("menuitem", { name: /JSON data/i }).click();
  const jsonDownload = await jsonDownloadPromise;
  expect(jsonDownload.suggestedFilename()).toMatch(/\.json$/);
  const jsonPath = await jsonDownload.path();
  const parsed = JSON.parse(await fs.readFile(jsonPath ?? "", "utf-8"));
  expect(parsed).toBeTruthy();
  const lastToast = () => page.locator(".toast").last();

  await expect(lastToast()).toHaveText("JSON downloaded.");

  await page.getByTestId("export-toggle").click();
  const svgDownloadPromise = page.waitForEvent("download");
  await menu().getByRole("menuitem", { name: /SVG preview/i }).click();
  const svgDownload = await svgDownloadPromise;
  expect(svgDownload.suggestedFilename()).toMatch(/\.svg$/);
  const svgPath = await svgDownload.path();
  const svgText = await fs.readFile(svgPath ?? "", "utf-8");
  expect(svgText.trimStart().startsWith("<svg")).toBe(true);
  expect(svgText.length).toBeGreaterThan(500);
  await expect(lastToast()).toHaveText("SVG downloaded.");

  await page.getByTestId("export-toggle").click();
  const pngDownloadPromise = page.waitForEvent("download");
  await menu().getByRole("menuitem", { name: /PNG image/i }).click();
  const pngDownload = await pngDownloadPromise;
  expect(pngDownload.suggestedFilename()).toMatch(/\.png$/);
  const pngPath = await pngDownload.path();
  const png = await fs.readFile(pngPath ?? "");
  expect(png.subarray(0, 8).toString("hex")).toBe("89504e470d0a1a0a");
  await expect(lastToast()).toHaveText("PNG downloaded.");

  await page.getByTestId("export-toggle").click();
  const weaveLink = menu().getByRole("menuitem", { name: /\.weave source/i });
  const weaveDownloadPromise = page.waitForEvent("download");
  await weaveLink.click();
  const weaveDownload = await weaveDownloadPromise;
  expect(weaveDownload.suggestedFilename()).toMatch(/\.weave$/);
  await expect(lastToast()).toHaveText("Source file downloaded.");
});

test("export menu supports keyboard opening, roving arrows, and Escape focus return", async ({
  page,
}) => {
  await page.goto("/#/demo/scarf");
  await expect(page.getByTestId("export-bar")).toBeVisible();
  const toggle = page.getByTestId("export-toggle");
  await toggle.focus();
  await page.keyboard.press("Enter");
  const menu = page.getByRole("menu", { name: "Export design" });
  await expect(menu).toBeVisible();
  const first = menu.getByRole("menuitem", { name: /\.weave source/i });
  await expect(first).toBeFocused();
  await page.keyboard.press("ArrowDown");
  await expect(menu.getByRole("menuitem", { name: /JSON data/i })).toBeFocused();
  await page.keyboard.press("End");
  await expect(menu.getByRole("menuitem", { name: /PNG image/i })).toBeFocused();
  await page.keyboard.press("Home");
  await expect(first).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(menu).toHaveCount(0);
  await expect(toggle).toBeFocused();
});

test("live result names are human-friendly, update after edits, and match Designs rows", async ({
  page,
}) => {
  await page.goto("/#/studio");
  await page.getByLabel("Your brief").fill(TWILL_SCARF_PROMPT);
  await page.getByRole("button", { name: /Weave this design/i }).click();
  await expect(page.locator(".studio-run-title")).toHaveText("Scarf · 2/2 twill", {
    timeout: 25_000,
  });
  const designId = new URL(page.url()).hash.split("/").pop() ?? "";

  await page.getByTestId("brief-toggle").click();
  const dialog = page.getByRole("dialog", { name: "Edit brief" });
  await dialog.getByLabel("Your brief").fill("Design a throw in plain weave 8x8, colors rust and cream.");
  await dialog.getByRole("button", { name: /Weave this design/i }).click();
  await expect(dialog).toHaveCount(0, { timeout: 25_000 });
  await expect(page.locator(".studio-run-title")).toHaveText("Throw · Plain weave", {
    timeout: 25_000,
  });

  // Outcome titles never echo raw prompts or structure-only fragments.
  await page.goto("/#/studio");
  await page.getByLabel("Your brief").fill(VAGUE_PROMPT);
  await page.getByRole("button", { name: /Weave this design/i }).click();
  await expect(page.getByTestId("clarify-panel")).toBeVisible({ timeout: 25_000 });
  await expect(page.locator(".studio-run-title")).toHaveText("Details needed");
  await page.getByRole("button", { name: "Revise brief" }).click();
  const clarifyDialog = page.getByRole("dialog", { name: "Edit brief" });
  await expect(clarifyDialog).toBeVisible();
  expect(await clarifyDialog.locator(".chat-msg__meta").count()).toBe(0);
  await clarifyDialog.getByRole("button", { name: "Close brief" }).click();

  await page.goto("/#/studio");
  await page.getByLabel("Your brief").fill(UNSUPPORTED_PROMPT);
  await page.getByRole("button", { name: /Weave this design/i }).click();
  await expect(page.getByTestId("unsupported-panel")).toBeVisible({ timeout: 25_000 });
  await expect(page.locator(".studio-run-title")).toHaveText("Waffle weave bath towel");

  await page.goto("/#/studio");
  await page.getByLabel("Your brief").fill(INVALID_PROMPT);
  await page.getByRole("button", { name: /Weave this design/i }).click();
  const checksTab = page.getByRole("tab", { name: /Checks/ });
  await expect(checksTab).toBeVisible({ timeout: 25_000 });
  await expect(checksTab).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".studio-run-title")).toHaveText("Needs changes");
  const findingCards = page.locator("article.finding");
  await expect(findingCards).toHaveCount(1);
  await expect(findingCards.first()).toContainText("VAL-CON-001");
  await expect(findingCards.first()).toContainText("VAL-SYM-002");
  await expect(findingCards.first()).toContainText("Requested symmetry 'vertical' is incompatible");
  await expect(findingCards.first()).toContainText("Matrix does not satisfy vertical symmetry");

  // Designs shelf shows the updated latest name for the edited design.
  await page.goto("/#/designs");
  await expect(page.getByTestId("designs-page")).toBeVisible();
  const row = page.locator(`a[href="#/studio/${designId}"]`);
  await expect(row).toContainText("Throw · Plain weave", { timeout: 15_000 });
  await expect(row).not.toContainText("Scarf · 2/2 twill");
});

test("details are tidy, manual fallback is accessible, and artifact stages are labelled", async ({
  page,
}) => {
  await page.goto("/#/studio");
  await page.getByLabel("Your brief").fill(PLAIN_PLACEMAT_PROMPT);
  await page.getByRole("button", { name: /Weave this design/i }).click();
  await expect(page.getByRole("tab", { name: "Details" })).toBeVisible({ timeout: 25_000 });
  await page.getByRole("tab", { name: "Details" }).click();
  await expect(page.getByRole("heading", { name: "What WEAVE understood." })).toBeVisible();
  await expect(page.getByText("What WEAVE understood from your brief")).toHaveCount(0);
  const rows = page.locator(".artifact-row__type");
  await expect(rows.filter({ hasText: "Pattern validation" })).toHaveCount(1);
  await expect(rows.filter({ hasText: "Draft validation" })).toHaveCount(1);
  await expect(rows.filter({ hasText: "Simulation validation" })).toHaveCount(1);

  await page.getByRole("tab", { name: /Manual fallback/i }).click();
  const textarea = page.getByLabel("DSL source to inspect");
  await expect(textarea).toBeVisible();
  await page.getByRole("button", { name: "DesignSpec JSON" }).click();
  await page.getByLabel("DesignSpec JSON to inspect").fill("{ bad");
  await expect(page.getByTestId("manual-fallback")).toContainText(
    "That JSON could not be read. Check the punctuation and try again.",
  );
  await expect(page.getByTestId("manual-fallback")).not.toContainText("JSON syntax error");
});

test("WebGL fallback is a calm single-column view and mobile keeps working", async ({ page }) => {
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
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/#/demo/scarf");
  await expect(page.getByTestId("loom-fallback")).toBeVisible();
  await expect(page.getByText("Simplified 2D loom.")).toBeVisible();
  await expect(page.getByText("Camera controls need WebGL.")).toHaveCount(0);
  await expect(page.getByText("2D loom fallback")).toHaveCount(0);
  const layout = await page.getByTestId("loom-fallback").evaluate((node) => {
    const style = getComputedStyle(node);
    return { display: style.display, direction: style.flexDirection };
  });
  expect(layout).toEqual({ display: "flex", direction: "column" });
  await expectNoHorizontalOverflow(page);
});

test("landing, About, and 404 copy no longer exposes backend wording or guided demo links", async ({
  page,
}) => {
  await page.goto("/#/");
  await expect(page.getByTestId("landing")).toBeVisible();
  const landingText = await page.getByTestId("landing").innerText();
  expect(landingText).not.toMatch(/API key|AI model|network call|local database|local engine|clearly marked/i);
  await page.goto("/#/about");
  await expect(page.getByTestId("about-page")).toBeVisible();
  const aboutText = await page.getByTestId("about-page").innerText();
  expect(aboutText).not.toMatch(/SQLite|FastAPI|Postgres|Docker|local database/i);
  await page.goto("/#/does-not-exist");
  const notFound = page.getByTestId("not-found");
  await expect(notFound).toBeVisible();
  await expect(notFound).not.toContainText(/guided demo/i);
  await expect(notFound.locator('a[href="#/samples"]')).toBeVisible();
  await expect(notFound.locator('a[href="#/demo"]')).toHaveCount(0);
});
