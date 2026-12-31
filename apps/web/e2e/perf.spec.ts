import { expect, test } from "@playwright/test";

const P256_PROMPT =
  "Design a plain weave cloth with a 2x2 repeat and dimensions of 256x256.";

test("NFR-PERF-06: 256x256 matrix loads and 2D interactions stay responsive", async ({
  page,
}) => {
  await page.goto("/#/studio");
  await expect(page.getByRole("heading", { name: "What shall we weave?" })).toBeVisible();
  await page.getByLabel("Your brief").fill(P256_PROMPT);

  const submitStarted = Date.now();
  await page.getByRole("button", { name: /Weave this design/i }).click();
  await expect(page.getByRole("tab", { name: "Cloth" })).toBeVisible({
    timeout: 30_000,
  });
  await page.getByRole("button", { name: "2D pattern" }).click();
  await expect(page.getByTestId("matrix-canvas")).toBeVisible();
  const endToEndMs = Date.now() - submitStarted;

  const metrics = await page.evaluate(
    () =>
      new Promise<{
        zoomFrameMs: number;
        fitFrameMs: number;
        canvasWidth: number;
        canvasHeight: number;
        dpr: number;
      }>((resolve) => {
        const canvas = document.querySelector(
          '[data-testid="matrix-canvas"]',
        ) as HTMLCanvasElement | null;
        const zoomButton = document.querySelector(
          'button[aria-label="Zoom in"]',
        ) as HTMLButtonElement | null;
        const fitButton = document.querySelector(
          'button[aria-label="Fit matrix to view"]',
        ) as HTMLButtonElement | null;
        if (!canvas || !zoomButton || !fitButton) {
          throw new Error("matrix controls missing");
        }
        const startZoom = performance.now();
        zoomButton.click();
        requestAnimationFrame(() => {
          requestAnimationFrame(() => {
            const zoomFrameMs = performance.now() - startZoom;
            const startFit = performance.now();
            fitButton.click();
            requestAnimationFrame(() => {
              requestAnimationFrame(() => {
                resolve({
                  zoomFrameMs,
                  fitFrameMs: performance.now() - startFit,
                  canvasWidth: canvas.width,
                  canvasHeight: canvas.height,
                  dpr: window.devicePixelRatio,
                });
              });
            });
          });
        });
      }),
  );

  const report = {
    nfr: "NFR-PERF-06",
    matrix: "256x256",
    endToEndMs,
    ...metrics,
  };
  console.log(`FRONTEND_PERF ${JSON.stringify(report)}`);
  expect(metrics.zoomFrameMs).toBeLessThan(250);
  expect(metrics.fitFrameMs).toBeLessThan(250);
  expect(metrics.canvasWidth).toBeGreaterThan(0);
});

test("NFR-PERF-07: 3D loom reference scene sustains the 30 FPS floor", async ({ page }) => {
  await page.goto("/#/demo/scarf");
  await expect(page.getByTestId("loom-view")).toBeVisible();
  await expect(page.getByTestId("loom-canvas-host").locator("canvas")).toBeVisible();
  await page.locator("#loom").scrollIntoViewIfNeeded();
  await page.waitForTimeout(1200);

  const sample = await page.evaluate(async () => {
    const view = document.querySelector('[data-testid="loom-view"]');
    const canvas = document.querySelector(
      '[data-testid="loom-canvas-host"] canvas',
    ) as HTMLCanvasElement | null;
    if (!canvas) throw new Error("loom canvas missing");
    const rect = view?.getBoundingClientRect();
    const inViewport = Boolean(rect && rect.bottom > 0 && rect.top < window.innerHeight);
    let renderer = "unknown";
    try {
      const gl = canvas.getContext("webgl2") || canvas.getContext("webgl");
      if (gl) {
        const ext = gl.getExtension("WEBGL_debug_renderer_info");
        renderer = ext
          ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL))
          : String(gl.getParameter(gl.RENDERER));
      }
    } catch {
      renderer = "unavailable";
    }
    const start = performance.now();
    let frames = 0;
    await new Promise<void>((resolve) => {
      const tick = () => {
        frames += 1;
        if (performance.now() - start >= 3000) resolve();
        else requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
    const elapsedMs = performance.now() - start;
    return {
      rendererKind: view?.getAttribute("data-renderer"),
      frames,
      elapsedMs,
      fps: (frames * 1000) / elapsedMs,
      gpuRenderer: renderer,
      canvasSize: `${canvas.width}x${canvas.height}`,
      inViewport,
      viewport: `${window.innerWidth}x${window.innerHeight}`,
    };
  });

  const report = { nfr: "NFR-PERF-07", ...sample };
  console.log(`FRONTEND_PERF ${JSON.stringify(report)}`);
  expect(sample.rendererKind).toBe("webgl");
  expect(sample.inViewport).toBe(true);
  expect(sample.fps).toBeGreaterThanOrEqual(30);
});
