// Run via tests/live_todos.py against its disposable project.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");

async function uploadImage(page, width, height, name) {
  const png = await page.evaluate(
    ([width, height]) => {
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const g = canvas.getContext("2d");
      g.fillRect(0, 0, width, height);
      g.strokeStyle = "#1177cc";
      g.lineWidth = 12;
      g.strokeRect(0, 0, width, height);
      return canvas.toDataURL().split(",")[1];
    },
    [width, height],
  );
  await page.locator("input[type=file]").setInputFiles({
    name,
    mimeType: "image/png",
    buffer: Buffer.from(png, "base64"),
  });
}

/* Pin buttons insert at the caret, references work in the rendered text, and copies point to the copy. */
async function pinReferences(page) {
  const article = page.locator(".td article").filter({ has: page.locator("img") });
  const show = page.getByRole("button", { name: "Show rendered description" });
  const edit = page.getByRole("button", { name: "Edit raw description" });
  const field = page.getByLabel("Image description");
  const id = (await article.getAttribute("id")).slice(3);
  const ref = `[Pin 1](#pin-${id}-1)`;
  const insert = page.getByRole("button", { name: "Insert reference to pin 1" });

  await insert.click();
  assert.equal(await field.inputValue(), "Before keyboard opens " + ref);
  await field.evaluate((el) => el.setSelectionRange(0, 0));
  await insert.click();
  assert.equal(await field.inputValue(), ref + " Before keyboard opens " + ref);
  await field.fill("1) First\n2) **Bold** <img src=x onerror=window.hacked=1> gone [Pin 9](#pin-" + id + "-9)");
  await field.evaluate((el) => el.setSelectionRange(8, 8));
  await insert.click();
  assert((await field.inputValue()).startsWith("1) First " + ref + "\n2)"));
  await show.click();

  const rendered = article.locator(".td-note-rendered");
  assert.equal(await rendered.locator("ol li").count(), 2);
  assert.equal(await rendered.locator("strong").innerText(), "Bold");
  assert.equal(await rendered.locator("img").count(), 0);
  assert.equal(await page.evaluate(() => window.hacked), undefined);
  assert.match(await rendered.locator(".is-missing").innerText(), /Pin 9 \(missing\)/);
  assert(!(await article.locator("img").getAttribute("alt")).includes("#pin-"));
  await rendered.locator("a.td-pin-ref").focus();
  await page.keyboard.press("Enter");
  const focus = article.locator(".td-pin-focus");
  await focus.waitFor();
  const [mark, image] = [await focus.boundingBox(), await article.locator("img").boundingBox()];
  const center = [mark.x + mark.width / 2, mark.y + mark.height / 2];
  assert(center[0] > image.x && center[0] < image.x + image.width);
  assert(center[1] > image.y && center[1] < image.y + image.height);

  await page.getByRole("button", { name: "Duplicate" }).last().click();
  const copy = article.last();
  const copyId = (await copy.getAttribute("id")).slice(3);
  assert.notEqual(copyId, id);
  assert.equal(await copy.locator("a.td-pin-ref").getAttribute("data-pin-block"), copyId);
  await copy.getByRole("button", { name: "Remove", exact: true }).click();
  await page.getByRole("button", { name: "Confirm removal" }).click();

  await edit.click();
  await field.fill("Before keyboard opens");
  await show.click();
  await page.getByText("All changes saved", { exact: true }).waitFor();
}

async function editorLayout(page, click) {
  const initialViewport = page.viewportSize();
  const dialog = page.getByRole("dialog", { name: "Annotate screenshot" });
  const stage = dialog.locator(".td-stage");
  const canvas = dialog.getByLabel("Image canvas");
  const zoom = dialog.getByLabel("Zoom", { exact: true });

  async function checkFit(w, h) {
    const bounds = await dialog.evaluate((el) => {
      const { x, y, right, bottom } = el.getBoundingClientRect();
      return [x, y, visualViewport.width - right, visualViewport.height - bottom];
    });
    assert(Math.max(...bounds) - Math.min(...bounds) < 3, `Unequal dialog insets: ${bounds}`);
    const area = await stage.evaluate((el) => {
      const css = getComputedStyle(el);
      return {
        width: el.clientWidth - parseFloat(css.paddingLeft) - parseFloat(css.paddingRight),
        height: el.clientHeight - parseFloat(css.paddingTop) - parseFloat(css.paddingBottom),
        panel: css.backgroundColor,
      };
    });
    const fitted = await canvas.boundingBox();
    assert.equal(area.panel, "rgba(0, 0, 0, 0)");
    const scale = Math.min(area.width / w, area.height / h);
    assert(Math.abs(fitted.height - h * scale) < 2 && Math.abs(fitted.width - w * scale) < 2);
    for (const edge of ["left", "right", "top", "bottom"]) {
      const handle = dialog.getByLabel("Resize " + edge);
      const rect = await handle.boundingBox();
      const visible = await stage.boundingBox();
      assert(rect.x >= visible.x && rect.y >= visible.y);
      assert(
        rect.x + rect.width <= visible.x + visible.width &&
          rect.y + rect.height <= visible.y + visible.height,
      );
    }
    return fitted;
  }

  for (const [w, h] of [
    [640, 640],
    [480, 720],
  ]) {
    await uploadImage(page, w, h, "workspace.png");
    const evidence = page.locator(".td article").filter({ has: page.locator("img") });
    await evidence.getByRole("button", { name: "Annotate" }).click();
    const fitted = await checkFit(w, h);
    assert(fitted.height > initialViewport.height * 0.6);
    await zoom.press("End");
    const zoomed = await canvas.boundingBox();
    assert(zoomed.height > fitted.height * 2.8);
    await stage.evaluate((el) => el.scrollTo(el.scrollWidth, el.scrollHeight));
    assert(await stage.evaluate((el) => el.scrollTop > 0));
    await dialog.getByLabel("Fit image").click();
    await checkFit(w, h);
    if (w !== h) {
      for (const viewport of [
        { width: 390, height: 820 },
        { width: 740, height: 420 },
      ]) {
        await page.setViewportSize(viewport);
        await checkFit(w, h);
        await dialog.getByRole("button", { name: "Save image" }).click({ trial: true });
      }
      await page.setViewportSize(initialViewport);
    }
    await click("Cancel");
    await evidence.getByRole("button", { name: "Remove", exact: true }).click();
    await click("Confirm removal");
    await evidence.waitFor({ state: "detached" });
  }
}

async function editor(page, click) {
  const canvas = page.getByLabel("Image canvas");
  const pixel = (x, y) =>
    canvas.evaluate(
      (c, [x, y]) => Array.from(c.getContext("2d").getImageData(x, y, 1, 1).data),
      [x, y],
    );
  const drag = async (x, y, dx, dy) => {
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x + dx, y + dy, { steps: 6 });
    await page.mouse.up();
  };
  await click("Annotate");
  await canvas.waitFor();

  const draw = async (tool, y) => {
    await click(tool);
    const b = await canvas.boundingBox();
    await drag(b.x + b.width * 0.2, b.y + b.height * y, b.width * 0.4, 0);
  };
  const original = await pixel(320, 180);
  await draw("Pen", 0.5);
  assert.notDeepEqual(await pixel(320, 180), original);
  await click("Eraser");
  const ring = page.locator(".td-eraser");
  for (const width of [4, 8, 16, 64, 32]) {
    if (width === 64) await page.getByLabel("Zoom", { exact: true }).press("ArrowLeft");
    await page.getByLabel("Eraser size").selectOption(String(width));
    const b = await canvas.boundingBox();
    const x = b.x + b.width / 2,
      y = b.y + b.height / 2;
    await page.mouse.move(x, y);
    const cursor = await ring.boundingBox({ timeout: 2000 });
    assert(Math.abs(cursor.width - (width * b.width) / 640) < 1);
    assert(Math.abs(cursor.height - cursor.width) < 1);
    assert(
      Math.abs(cursor.x + cursor.width / 2 - x) < 1 &&
        Math.abs(cursor.y + cursor.height / 2 - y) < 1,
    );
    assert.notDeepEqual(await pixel(320, 180), original);
    await page.mouse.move(b.x - 6, b.y - 6);
    assert(!(await ring.isVisible()));
  }
  await click("Fit image");
  await draw("Eraser", 0.5);
  assert.deepEqual(await pixel(320, 180), original);
  await click("Undo");
  assert.notDeepEqual(await pixel(320, 180), original);
  await click("Redo");
  assert.deepEqual(await pixel(320, 180), original);
  const point = async (x, y) => {
    const b = await canvas.boundingBox();
    return [b.x + x * b.width, b.y + y * b.height];
  };
  const dragOnImage = async (x, y, dx, dy) => {
    const [u, v] = await point(x, y);
    const b = await canvas.boundingBox();
    await drag(u, v, dx * b.width, dy * b.height);
  };
  const size = () => canvas.evaluate((c) => [c.width, c.height]);
  const handle = async (edge, distance) => {
    const el = page.getByLabel("Resize " + edge);
    await el.scrollIntoViewIfNeeded();
    const b = await el.boundingBox();
    const horizontal = ["left", "right"].includes(edge);
    const sign = ["left", "top"].includes(edge) ? -1 : 1;
    await drag(
      b.x + b.width / 2,
      b.y + b.height / 2,
      horizontal ? sign * distance : 0,
      horizontal ? 0 : sign * distance,
    );
  };
  assert.equal(await page.getByRole("button", { name: "Crop", exact: true }).count(), 0);
  for (const tool of ["Arrow", "Box", "Highlight"]) {
    await click(tool);
    const before = await canvas.evaluate((c) => c.toDataURL());
    await dragOnImage(0.1, 0.1, 0.4, 0.4);
    const drawn = await canvas.evaluate((c) => c.toDataURL());
    assert.notEqual(drawn, before);
    await click("Move layer");
    const y = tool === "Box" ? 0.1 : 0.25;
    await dragOnImage(0.25, y, 0.15, 0.15);
    assert.notEqual(await canvas.evaluate((c) => c.toDataURL()), drawn);
    await click("Undo");
    assert.equal(await canvas.evaluate((c) => c.toDataURL()), drawn);
    await click("Undo");
    assert.equal(await canvas.evaluate((c) => c.toDataURL()), before);
  }
  await click("Box");
  await dragOnImage(0.12, 0.12, 0.15, 0.14);
  await dragOnImage(0.42, 0.12, 0.15, 0.14);
  await click("Move layer");
  const boxes = page.locator(".td-selection");
  const bounds = () => boxes.evaluateAll((els) => els.map((el) => el.getBoundingClientRect().x));
  const marquee = page.locator(".td-marquee");
  const startSelection = async (reverse = false) => {
    const a = await point(0.05, 0.04),
      b = await point(0.7, 0.36);
    await page.mouse.move(...(reverse ? b : a));
    await page.mouse.down();
    await page.mouse.move(...(reverse ? a : b), { steps: 5 });
    const rect = await marquee.boundingBox({ timeout: 2000 });
    assert(Math.abs(rect.width - (b[0] - a[0])) < 2 && Math.abs(rect.height - (b[1] - a[1])) < 2);
    assert.equal(await boxes.count(), 0);
  };
  const initial = await canvas.evaluate((c) => c.toDataURL());
  await dragOnImage(0.05, 0.04, 0.45, 0.32);
  const previous = await bounds();
  assert.equal(previous.length, 1, "Partially enclosed boxes must be excluded");
  await startSelection();
  await page.keyboard.press("Escape");
  await page.mouse.up();
  assert(!(await marquee.isVisible()));
  assert.deepEqual(await bounds(), previous);
  await startSelection();
  await page.mouse.up();
  assert(!(await marquee.isVisible()));
  const both = await bounds();
  assert.equal(both.length, 2);
  assert.equal(await canvas.evaluate((c) => c.toDataURL()), initial);
  await dragOnImage(0.16, 0.12, 0.08, 0.04);
  const moved = await bounds();
  assert.equal(moved.length, 2);
  assert(moved.every((x, i) => x > both[i] + 10));
  await click("Undo");
  assert.equal(await canvas.evaluate((c) => c.toDataURL()), initial);
  await startSelection(true);
  await page.mouse.up();
  assert.deepEqual(await bounds(), both);
  await page.keyboard.press("ArrowRight");
  assert((await bounds()).every((x, i) => x > both[i]));
  await page.keyboard.press("Delete");
  assert.equal(await boxes.count(), 0);
  const layerCount = () => page.getByLabel("Layer selection").locator("option").count();
  assert.equal(await layerCount(), 3);
  await click("Undo");
  assert.equal(await layerCount(), 5);
  await click("Redo");
  assert.equal(await layerCount(), 3);
  await click("Text");
  await page.mouse.click(...(await point(0.14, 0.16)));
  const input = page.getByLabel("Annotation text");
  assert.equal(await input.evaluate((el) => getComputedStyle(el).borderStyle), "dashed");
  assert(await input.evaluate((el) => document.activeElement === el));
  await page.keyboard.type("Visible text");
  assert.equal(await input.inputValue(), "Visible text");
  await page.getByLabel("Font size").fill("24");
  await page.getByLabel("Font family").selectOption("serif");
  for (const name of ["Bold", "Italic", "Underline"]) await click(name);
  await click("Apply text");
  const red = (x, y, w, h) =>
    canvas.evaluate(
      (c, r) =>
        c
          .getContext("2d")
          .getImageData(...r)
          .data.some((v, i) => i % 4 === 0 && v > 150),
      [x, y, w, h],
    );
  assert(await red(85, 55, 145, 35));
  await click("Move layer");
  await dragOnImage(0.18, 0.2, 0.25, 0.25);
  assert(!(await red(85, 55, 145, 35)));
  assert(await red(240, 145, 160, 40));
  await page.mouse.dblclick(...(await point(0.43, 0.45)));
  assert.equal(await input.inputValue(), "Visible text");
  const selectedText = () =>
    input.evaluate(
      (el) => document.activeElement === el && el.value.slice(el.selectionStart, el.selectionEnd),
    );
  assert.equal(await selectedText(), "Visible text");
  await page.keyboard.type("After moving");
  assert.equal(await input.inputValue(), "After moving");
  await input.press("Control+Enter");
  await click("Pin");
  await page.getByLabel("Pin caption").fill("Check this");
  await page.mouse.click(...(await point(0.7, 0.4)));
  await click("Move layer");
  await dragOnImage(0.7, 0.4, 0.1, 0.1);
  await click("Undo");
  await click("Redo");
  await click("Box");
  await dragOnImage(0.07, 0.6, 0.22, 0.2);
  await click("Move layer");
  await dragOnImage(0.07, 0.68, 0.12, -0.05);
  await click("Move right");
  await click("Delete layer");
  await click("Undo");
  await page.getByLabel("Background color").fill("#33cc66");
  for (const [edge, axis] of [
    ["left", 0],
    ["top", 1],
    ["right", 0],
    ["bottom", 1],
  ]) {
    const original = await size();
    await handle(edge, -30);
    assert((await size())[axis] < original[axis]);
    const preview = page.locator(".td-crop-preview");
    const outer = await preview.boundingBox(),
      inner = await canvas.boundingBox();
    const margin = {
      left: inner.x - outer.x,
      top: inner.y - outer.y,
      right: outer.x + outer.width - inner.x - inner.width,
      bottom: outer.y + outer.height - inner.y - inner.height,
    };
    assert(margin[edge] > 20);
    const opacity = await preview.evaluate((c) => Number(getComputedStyle(c).opacity));
    assert(opacity > 0 && opacity < 1);
    assert.deepEqual(
      await preview.evaluate((c, edge) => {
        const x = edge === "right" ? 639 : edge === "left" ? 0 : 320,
          y = edge === "bottom" ? 359 : edge === "top" ? 0 : 180;
        return [
          ...c.getContext("2d").getImageData(x, y, 1, 1).data,
          c.getContext("2d").getImageData(320, 180, 1, 1).data[3],
        ];
      }, edge),
      [17, 119, 204, 255, 0],
    );
    await click("Undo");
    assert.deepEqual(await size(), original);
    await handle(edge, 14);
    assert((await size())[axis] > original[axis]);
  }
  assert.deepEqual(await pixel(0, 0), [51, 204, 102, 255]);
  await handle("right", -100);
  await handle("bottom", -78);
  const extended = await size();
  assert(extended[0] < 640 && extended[1] < 360);
  await click("Hand");
  await dragOnImage(0.5, 0.4, -0.08, -0.09);
  assert.deepEqual(await size(), extended);
  assert.deepEqual(await pixel(0, 0), original);
  await click("Undo");
  assert.deepEqual(await pixel(0, 0), [51, 204, 102, 255]);
  await click("Redo");
  const expectedPixels = await canvas.evaluate((c) => c.toDataURL());
  await click("Save image");
  await page.getByText("1 · Check this").waitFor();
  await page.getByText("All changes saved", { exact: true }).waitFor();
  const view = JSON.parse(
    require("node:child_process").execFileSync(
      process.argv[3],
      [
        "-c",
        "from groundcontrol.cli.app import app; app()",
        "--project",
        process.argv[4],
        "todo",
        "show",
        "TD-0001",
      ],
      { encoding: "utf8" },
    ),
  ).data;
  const evidence = view.blocks.find((b) => b.path);
  const pinRef = `[Pin 1](#pin-${evidence.id}-1)`;
  assert.deepEqual(evidence.pins, [{ number: 1, text: "Check this", ref: pinRef }]);
  assert(!/"(points|annotations|source|activity|uploads)":/.test(JSON.stringify(view)));
  assert(
    (await page.locator("article img").getAttribute("src")).endsWith(
      evidence.path.split("/").pop(),
    ),
  );
  await page.reload();
  const img = page.locator(".td article img");
  await img.waitFor();
  const actualPixels = await img.evaluate(async (el) => {
    await el.decode();
    const c = document.createElement("canvas");
    c.width = el.naturalWidth;
    c.height = el.naturalHeight;
    c.getContext("2d").drawImage(el, 0, 0);
    return c.toDataURL();
  });
  assert(
    actualPixels === expectedPixels,
    "Saved evidence must exactly match the canvas without selection handles",
  );
  assert.deepEqual(
    await img.evaluate(async (el) => {
      await el.decode();
      return [el.naturalWidth, el.naturalHeight];
    }),
    extended,
  );
  await click("Annotate");
  await canvas.waitFor();
  assert.deepEqual(await size(), extended);
  assert.deepEqual(await pixel(0, 0), original);
  assert(await page.locator(".td-crop-preview").isVisible());
  await click("Move layer");
  await page.getByLabel("Layer selection").selectOption({ label: "Text · After moving" });
  await click("Edit text");
  assert.equal(await input.inputValue(), "After moving");
  assert.equal(await page.getByLabel("Font size").inputValue(), "24");
  assert.equal(await selectedText(), "After moving");
  await page.keyboard.type("Cancelled");
  await input.press("Escape");
  await click("Hand");
  await click("Reset frame");
  assert.deepEqual(await size(), [640, 360]);
  assert(!(await page.locator(".td-crop-preview").isVisible()));
  assert(await red(245, 145, 140, 38));
  await page.getByLabel("Frame edge").selectOption("top");
  await click("Shrink edge");
  assert.deepEqual(await size(), [640, 350]);
  await click("Expand edge");
  assert.deepEqual(await size(), [640, 360]);
  await page.getByLabel("Zoom", { exact: true }).press("ArrowRight");
  assert.equal(await page.getByLabel("Zoom", { exact: true }).inputValue(), "125");
  await click("Fit image");
  await page.getByLabel("Resize left").press("Space");
  assert.deepEqual(await size(), [630, 360]);
  await page.getByLabel("Resize left").press("Enter");
  assert.deepEqual(await size(), [640, 360]);
  await click("Pen");
  await page.getByLabel("Stroke width").selectOption("8");
  await page.getByLabel("Ink", { exact: true }).fill("#2266cc");
  await dragOnImage(0.1, 0.85, 0.25, 0);
  assert.deepEqual(await pixel(125, 306), [34, 102, 204, 255]);
  await click("Move layer");
  await dragOnImage(0.2, 0.85, 0, -0.1);
  assert.deepEqual(await pixel(125, 306), original);
  await canvas.press("Control+z");
  assert.deepEqual(await pixel(125, 306), [34, 102, 204, 255]);
  await canvas.press("Control+Shift+z");
  assert.deepEqual(await pixel(125, 306), original);
  await click("Cancel");
}

async function mobileEditor(page, click) {
  await click("Annotate");
  const dialog = page.locator(".td-editor");
  const canvas = dialog.getByLabel("Image canvas");
  await canvas.waitFor();
  await click("Text");
  await canvas.click({ position: { x: 50, y: 42 } });
  const input = page.getByLabel("Annotation text");
  assert(await input.evaluate((el) => document.activeElement === el));
  await input.fill("First line\nSecond line");
  assert(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth + 1));
  await click("Discard text");
  await input.waitFor({ state: "hidden" });
  await canvas.click({ position: { x: 53, y: 40 } });
  await input.fill("Mobile label");
  await click("Apply text");
  await click("Move layer");
  await click("Move left");
  await dialog.getByRole("button", { name: "Move up", exact: true }).click();
  await click("Save image");
  await dialog.waitFor({ state: "hidden" });
  await page.reload();
  await click("Human Notes");
  await page.getByText("Note · Mobile label", { exact: true }).waitFor();
  await click("Toggle navigation");
  await page.waitForFunction(
    () => document.querySelector(".gc-sidebar").getBoundingClientRect().right > 200,
  );
  await page.mouse.click(365, 420);
  await page.waitForFunction(
    () => document.querySelector(".gc-sidebar").getBoundingClientRect().right <= 1,
  );
  await click("Annotate");
  await click("Move layer");
  await page.getByLabel("Layer selection").selectOption({ label: "Text · Mobile label" });
  await click("Delete layer");
  await click("Save image");
  await dialog.waitFor({ state: "hidden" });
  assert.equal(await page.getByText("Note · Mobile label", { exact: true }).count(), 0);
}

async function failedSave(page) {
  const editRaw = page.getByRole("button", { name: "Edit raw Markdown" }).first();
  if (await editRaw.count()) await editRaw.click();
  const note = page.getByPlaceholder("Write Markdown note…");
  await page.route("**/gc-todo", (route) => {
    if (route.request().postDataJSON().action === "edit")
      return route.fulfill({ status: 422, json: { detail: "Simulated write failure" } });
    return route.continue();
  });
  await note.fill("Retry this note");
  await page.getByText("Simulated write failure").waitFor();
  assert.equal(await page.getByText("All changes saved").count(), 0);
  await page.unroute("**/gc-todo");
  await note.fill("Retry this note");
  await page.getByText("All changes saved", { exact: true }).waitFor();
  await page.reload();
  await page.getByRole("button", { name: "Edit raw Markdown" }).first().click();
  assert.equal(await note.inputValue(), "Retry this note");
}

async function share(page, click) {
  await page.evaluate(() => {
    navigator.mediaDevices.getDisplayMedia = async () => {
      const c = document.createElement("canvas");
      c.width = 420;
      c.height = 240;
      const stream = c.captureStream(10);
      window.track = stream.getVideoTracks()[0];
      const ctx = c.getContext("2d");
      ctx.fillStyle = "white";
      requestAnimationFrame(() => ctx.fillRect(0, 0, 420, 240));
      return stream;
    };
  });
  await click("Share tab");
  await page.waitForFunction(() => document.querySelector(".td video").videoWidth === 420);
  await page.locator(".td-live-frame .td-live-badge").filter({ hasText: "LIVE" }).waitFor();
  await click("Expand preview");
  await page.locator(".td-sharing:modal .td-live-frame .td-live-badge").waitFor();
  await click("Restore preview");
  assert.equal(await page.locator(".td-sharing:modal").count(), 0);
  await click("Capture frame");
  await click("Cancel");
  await click("Redact frame");
  await click("Redact");
  const b = await page.getByLabel("Image canvas").boundingBox();
  await page.mouse.move(b.x + b.width * 0.2, b.y + b.height * 0.2);
  await page.mouse.down();
  await page.mouse.move(b.x + b.width * 0.8, b.y + b.height * 0.8);
  await page.mouse.up();
  await click("Save image");
  await page.waitForFunction(() => document.querySelectorAll(".td article img").length === 3);
  const redacted = await page
    .locator(".td article img")
    .last()
    .evaluate(async (el) => {
      await el.decode();
      const c = document.createElement("canvas");
      c.width = 420;
      c.height = 240;
      const ctx = c.getContext("2d");
      ctx.drawImage(el, 0, 0);
      return [ctx.getImageData(4, 4, 1, 1).data[0], ctx.getImageData(210, 120, 1, 1).data[0]];
    });
  assert.deepEqual(redacted, [255, 0]);
  await click("Stop sharing");
  assert.equal(await page.evaluate(() => window.track.readyState), "ended");
}

async function importedNotes(page, click) {
  for (const event of ["paste", "drop"]) {
    await page.locator("main.td").evaluate((root, event) => {
      const transfer = new DataTransfer();
      transfer.items.add(new File([event + " note"], "note.txt", { type: "text/plain" }));
      root.dispatchEvent(
        event === "paste"
          ? new ClipboardEvent(event, { clipboardData: transfer })
          : new DragEvent(event, { dataTransfer: transfer }),
      );
    }, event);
  }
  const rendered = page.locator(".td-note-rendered");
  await rendered.filter({ hasText: "drop note" }).waitFor();
  assert.match(await rendered.last().innerText(), /drop note/);
  await page.getByRole("button", { name: "Move up", exact: true }).last().click();
  await page.getByText("All changes saved", { exact: true }).waitFor();
  await page.reload();
  await rendered.first().waitFor();
  assert.match(await rendered.nth(1).innerText(), /drop note/);
  assert.match(await rendered.last().innerText(), /paste note/);
  for (let i = 0; i < 2; i++) {
    await page.getByRole("button", { name: "Remove", exact: true }).last().click();
    await click("Confirm removal");
  }
  assert.equal(await rendered.count(), 1);
}

async function resizeNote(page) {
  await page.getByText("All changes saved", { exact: true }).waitFor();
  const stamp = page.locator(".td-revision time");
  const saved = await stamp.getAttribute("datetime");
  const notes = page.getByLabel("Text note", { exact: true });
  const first = notes.first();
  const collapse = page.getByRole("button", { name: "Collapse text note" }).first();
  await collapse.waitFor({ timeout: 2000 });
  const large = await first.boundingBox();
  assert(large.height >= 160, "Default text note height must be large");
  const arrow = await collapse.boundingBox();
  assert(arrow.y >= large.y + large.height - 1);
  assert(Math.abs(arrow.x + arrow.width / 2 - large.x - large.width / 2) < 1);
  await collapse.click();
  const expand = page.getByRole("button", { name: "Expand text note" }).first();
  assert.equal(await expand.getAttribute("aria-expanded"), "false");
  assert((await first.boundingBox()).height < large.height);
  assert.equal(await stamp.getAttribute("datetime"), saved);
  await expand.press("Enter");
  assert.equal((await first.boundingBox()).height, large.height);
  assert.equal(await first.inputValue(), "Move Save above the keyboard.");
  await page.getByRole("button", { name: "Show rendered Markdown" }).first().click();
  await page.locator(".td-note-rendered").first().waitFor();
  await page.getByRole("button", { name: "Edit raw Markdown" }).first().click();
  assert.equal(await first.inputValue(), "Move Save above the keyboard.");
}

async function checkActionOrder(page) {
  const buttons = page.locator(".td-actions button");
  assert.deepEqual(
    await buttons.evaluateAll((els) =>
      els.map((el) => el.getAttribute("aria-label") || el.innerText),
    ),
    ["Copy task", "Delete Todo"],
  );
  const [copy, remove] = await buttons.evaluateAll((els) =>
    els.map((el) => el.getBoundingClientRect()),
  );
  assert(copy.right <= remove.left);
  assert(Math.abs(copy.top - remove.top) < 2);
}

async function detailHeader(page, click) {
  const header = page.locator(".td-heading");
  const back = header.getByRole("button", { name: "Back to Todos" });
  await back.waitFor();
  await checkActionOrder(page);
  assert.equal(await header.getByText("New", { exact: true }).count(), 0);
  const stamp = header.locator("time");
  const checkDate = async () =>
    stamp.evaluate((el) => {
      const d = new Date(el.dateTime);
      if (
        el.textContent !== d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })
      )
        throw Error("The header must show the saved local date and time");
      return el.dateTime;
    });
  const first = await checkDate();
  const status = header.locator(".td-revision");
  const previous = await status.innerText();
  // Isolate clipboard writes from the system clipboard.
  await page.evaluate(() => {
    Object.defineProperty(navigator, "clipboard", {
      value: {
        writeText: async (text) => {
          window.copied = text;
        },
      },
    });
  });
  await click("Copy task");
  await header.getByText("Copied", { exact: true }).waitFor();
  assert.equal(await page.evaluate(() => window.copied), "TD-0001 — Save button overlaps keyboard");
  assert.equal(await status.innerText(), previous);
  await click("Edit title");
  const title = page.getByLabel("Title", { exact: true });
  await title.fill("Keyboard layout");
  await click("Copy task");
  assert.equal(await page.evaluate(() => window.copied), "TD-0001 — Keyboard layout");
  const height = (await header.boundingBox()).height;
  await page.getByText("All changes saved", { exact: true }).waitFor();
  assert.match(await status.innerText(), /All changes saved.*Rev 2/);
  assert.equal((await header.boundingBox()).height, height);
  assert.notEqual(await checkDate(), first);
  await click("Copy task");
  assert.equal(await page.evaluate(() => window.copied), "TD-0001 — Keyboard layout");
  await page.evaluate(() => {
    navigator.clipboard.writeText = async () => {
      throw new Error("Permission denied");
    };
  });
  await click("Copy task");
  const fallback = page.getByLabel("Task reference", { exact: true });
  assert.equal(await fallback.inputValue(), "TD-0001 — Keyboard layout");
  assert(
    await fallback.evaluate(
      (el) =>
        document.activeElement === el && el.selectionEnd - el.selectionStart === el.value.length,
    ),
  );
  await fallback.press("Escape");
  await fallback.waitFor({ state: "hidden" });
}

/* Priorities of new Todos: grouping, saving, failure, focus, filter and narrow screens. */
async function priorities(page) {
  const origin = new URL(page.url()).origin;
  const listed = page.waitForRequest((r) => r.url() === origin + "/gc-todo");
  await page.goto(origin + "/todos");
  const token = (await listed).headers()["x-gc-todo"];
  const rpc = async (action, params) => {
    const response = await page.request.post(origin + "/gc-todo", {
      headers: { "X-GC-Todo": token },
      data: { action, ...params },
    });
    assert(response.ok(), await response.text());
    return response.json();
  };
  const ids = [];
  for (const title of ["Alpha idea", "Beta idea", "Gamma idea", "Planned idea"])
    ids.push((await rpc("create", { title })).id);
  const [alpha, beta, gamma, plan] = ids;
  await rpc("publish", {
    id: plan,
    revision: 1,
    plan: {
      problem: "P",
      outcome: "O",
      tasks: [
        { id: "T1", title: "T", workflow_id: "feature", acceptance: ["A"], verification: ["V"] },
      ],
    },
  });
  await page.goto(origin + "/todos");
  const select = (id) => page.getByLabel("Priority of " + id, { exact: true });
  const filter = page.getByLabel("Filter new Todos by priority");
  const heading = page.locator(".td-low-heading");
  const order = (...expected) =>
    page.waitForFunction(
      (want) =>
        [...document.querySelectorAll(".td-item code")].map((e) => e.innerText).join() === want,
      expected.join(),
    );
  const focused = (locator) => locator.evaluate((el) => el === document.activeElement);
  const saved = (text) => page.getByRole("status").filter({ hasText: text }).waitFor({ state: "attached" });

  await order(gamma, beta, alpha, plan);
  assert.equal(await page.locator(".td-priority").count(), 3);
  assert.equal(await select(gamma).inputValue(), "normal");
  assert.equal(await heading.count(), 0);
  assert.equal(await page.locator("a select").count(), 0);

  // The select fades in on the hovered or keyboard-focused row, and stays visible without hover.
  const opacity = (id, value) =>
    page.waitForFunction(
      ([key, want]) =>
        getComputedStyle(document.getElementById("td-priority-" + key)).opacity === want,
      [id, value],
    );
  const row = (id) => page.locator(".td-item").filter({ has: select(id) });
  await page.mouse.move(0, 0);
  for (const id of [alpha, beta, gamma]) await opacity(id, "0");
  await row(beta).scrollIntoViewIfNeeded();
  const before = await row(beta).boundingBox();
  await row(beta).hover();
  await opacity(beta, "1");
  await opacity(alpha, "0");
  assert.deepEqual(await row(beta).boundingBox(), before);
  assert.equal(await select(beta).evaluate((el) => getComputedStyle(el).transitionDuration), "0.2s");
  await page.emulateMedia({ reducedMotion: "reduce" });
  assert(
    (await select(beta).evaluate((el) => parseFloat(getComputedStyle(el).transitionDuration))) < 0.001,
  );
  await page.emulateMedia({ reducedMotion: null });
  // A change made with the mouse leaves nothing visible once the pointer moves away.
  const box = await select(beta).boundingBox();
  await page.mouse.click(box.x + 10, box.y + box.height / 2);
  await page.keyboard.press("Escape");
  await select(beta).evaluate((el) => {
    el.value = "low";
    el.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await saved(beta + " priority set to Low");
  await page.mouse.move(0, 0);
  await opacity(beta, "0");
  await rpc("priority", { id: beta, priority: "normal" });
  await page.reload();
  await order(gamma, beta, alpha, plan);
  await row(alpha).locator("a").focus();
  await page.keyboard.press("Tab");
  assert(await focused(select(alpha)));
  await opacity(alpha, "1");
  const touch = await page.context().browser().newContext({ hasTouch: true, isMobile: true });
  const phone = await touch.newPage();
  await phone.goto(origin + "/todos");
  const phoneSelect = phone.getByLabel("Priority of " + alpha, { exact: true });
  await phoneSelect.waitFor();
  assert.equal(await phoneSelect.evaluate((el) => getComputedStyle(el).opacity), "1");
  await touch.close();

  const url = page.url();
  await select(gamma).focus();
  await select(gamma).selectOption("low");
  await order(beta, alpha, gamma, plan);
  await saved(gamma + " priority set to Low");
  assert(await focused(select(gamma)));
  assert.equal(page.url(), url);
  assert.match(await heading.innerText(), /Low priority\s*1/);
  await select(alpha).focus();
  await page.keyboard.press("l");
  await saved(alpha + " priority set to Low");
  await order(beta, gamma, alpha, plan);
  assert(await focused(select(alpha)));
  await select(alpha).selectOption("normal");
  await saved(alpha + " priority set to Normal");
  await order(beta, alpha, gamma, plan);
  await page.reload();
  await order(beta, alpha, gamma, plan);
  assert.equal(await select(alpha).inputValue(), "normal");
  assert.deepEqual(await select(alpha).locator("option").allInnerTexts(), ["Normal", "Low"]);

  // A failed save restores the level, and the message survives the next refresh.
  const failing = (route) =>
    route.request().postDataJSON().action === "priority"
      ? route.fulfill({ status: 422, json: { detail: "Priority not saved" } })
      : route.continue();
  await page.route("**/gc-todo", failing);
  await select(beta).selectOption("low");
  const alert = page.getByRole("alert").filter({ hasText: "Priority not saved" });
  await alert.waitFor();
  assert.equal(await select(beta).inputValue(), "normal");
  await order(beta, alpha, gamma, plan);
  await page.waitForResponse((r) => r.request().postDataJSON()?.action === "list");
  assert(await alert.isVisible());
  await page.unroute("**/gc-todo", failing);
  await page.getByRole("button", { name: "Dismiss" }).click();
  await alert.waitFor({ state: "hidden" });

  await filter.selectOption("normal");
  await order(beta, alpha, plan);
  await page.reload();
  await order(beta, alpha, plan);
  await select(beta).focus();
  await select(beta).selectOption("low");
  await order(alpha, plan);
  await saved(beta + " priority set to Low, hidden by the filter");
  assert(await focused(filter));
  await filter.selectOption("low");
  await order(gamma, beta, plan);
  await page.locator(".td-item-link").first().click();
  await page.getByRole("button", { name: "Back to Todos" }).click();
  await order(gamma, beta, plan);
  assert.equal(await filter.inputValue(), "low");
  await page.getByLabel("Search Todos").fill("Alpha");
  await page.getByLabel("Search mode").selectOption("lexical");
  await page.getByText("No matches", { exact: true }).waitFor();
  await page.getByRole("button", { name: "Reset search" }).click();
  await order(alpha, gamma, beta, plan);
  assert.equal(await filter.inputValue(), "");
  await page.getByLabel("Filter by state").selectOption("planned");
  await order(plan);
  assert.equal(await filter.count(), 0);
  await page.goto(origin + "/todos?priority=urgent");
  await order(alpha, gamma, beta, plan);
  assert.equal(await filter.inputValue(), "");
  // An address saved when the list had pages still opens it.
  await page.goto(origin + "/todos?offset=50");
  await order(alpha, gamma, beta, plan);
  assert(!page.url().includes("offset"));

  for (const [name, width] of [["wide", 1440], ["narrow", 390]]) {
    await page.setViewportSize({ width, height: 900 });
    await page.waitForFunction(() => document.documentElement.scrollWidth <= innerWidth);
    // One reading for both: the sidebar may still be sliding.
    const [box, link] = await row(alpha).evaluate((el) =>
      ["select", "a"].map((tag) => el.querySelector(tag).getBoundingClientRect().toJSON()),
    );
    await row(alpha).hover();
    await opacity(alpha, "1");
    assert(box.height >= (name === "narrow" ? 44 : 24) && box.height < 50);
    assert(box.x >= link.x + link.width && box.x + box.width <= width);
    const dates = page.locator(".td-item-dates").first();
    assert(await dates.evaluate((el) => el.scrollWidth <= el.clientWidth), "Dates are cut");
    if (process.env.SHOTS)
      for (const theme of ["dark", "light"]) {
        await page.evaluate((dark) => document.body.classList.toggle("body--dark", dark), theme === "dark");
        await page.screenshot({ path: `${process.env.SHOTS}/${name}-${theme}.png` });
      }
  }
  for (const id of ids) await rpc("delete", { id, revision: id === plan ? 2 : 1 });
}

const task = (id, status, lines) => ({
  id,
  title: "Task " + id,
  workflow_id: "feature",
  status,
  acceptance: Array.from({ length: lines }, (_, i) => "Criterion " + i),
  verification: ["V"],
});
const planOf = (tasks) => ({ problem: "P", outcome: "O", tasks });

async function todoRpc(page, origin) {
  const listed = page.waitForRequest((r) => r.url() === origin + "/gc-todo");
  await page.goto(origin + "/todos");
  const token = (await listed).headers()["x-gc-todo"];
  return async (action, params) => {
    const response = await page.request.post(origin + "/gc-todo", {
      headers: { "X-GC-Todo": token },
      data: { action, ...params },
    });
    assert(response.ok(), await response.text());
    return response.json();
  };
}

/* Long sections: height, automatic loading, real totals, refresh, failure and return from a Todo. */
async function longSections(page) {
  const origin = new URL(page.url()).origin;
  await page.setViewportSize({ width: 1370, height: 910 });
  const rpc = await todoRpc(page, origin);
  const ids = [];
  for (let i = 0; i < 100; i += 1) {
    const { id } = await rpc("create", { title: "Long " + i });
    await rpc("publish", { id, revision: 1, plan: planOf([task("T1", "pending", 1)]) });
    ids.push(id);
  }
  const lone = (await rpc("create", { title: "Alone" })).id;
  await page.goto(origin + "/todos");
  const section = (name) => page.locator("details.td-group").filter({ has: page.getByRole("region", { name }) });
  const rows = page.getByRole("region", { name: "Planned Todos" });
  const shown = () => rows.locator(".td-item code").allInnerTexts();
  const loaded = (n) =>
    page.waitForFunction(
      (want) => document.querySelectorAll('[aria-label="Planned Todos"] .td-item').length === want,
      n,
    );
  const toEnd = () => rows.evaluate((el) => el.scrollTo(0, el.scrollHeight));
  const top = () => rows.evaluate((el) => el.scrollTop);

  await loaded(45);
  assert.match(await section("Planned Todos").locator("summary").innerText(), /Planned\s*100/);
  const height = (await rows.boundingBox()).height;
  assert(height <= Math.min(480, 910 * 0.42) + 1, "Height " + height);
  assert((await page.getByRole("region", { name: "New Todos" }).boundingBox()).height < 100);
  for (const name of ["Previous", "Next"])
    assert.equal(await page.getByRole("button", { name, exact: true }).count(), 0);

  const first = await shown();
  await toEnd();
  const before = await top();
  await loaded(90);
  assert.equal(await top(), before);
  assert.deepEqual((await shown()).slice(0, 45), first);
  assert.equal((await rows.boundingBox()).height, height);

  // A Todo that leaves the section between two loads makes no other one repeat or disappear.
  await rpc("delete", { id: first[0], revision: 2 });
  await page.route("**/gc-todo", (route) => route.fulfill({ status: 500, json: { detail: "Down" } }));
  await toEnd();
  await page.getByText("Could not load more Todos.").waitFor();
  assert.equal((await shown()).length, 90);
  await page.unroute("**/gc-todo");
  await rows.getByRole("button", { name: "Retry" }).click();
  await loaded(99);
  const all = await shown();
  assert.equal(new Set(all).size, 99);
  assert.deepEqual([...all].sort(), ids.filter((id) => id !== first[0]).sort());

  // The refresh and the return from a Todo keep rows, position and focus.
  await rows.evaluate((el) => el.scrollTo(0, 2000));
  const link = rows.locator(".td-item-link").nth(40);
  await link.evaluate((el) => el.focus({ preventScroll: true }));
  const kept = await top();
  await page.waitForResponse((r) => r.request().postDataJSON()?.action === "list");
  await page.waitForTimeout(100);
  assert.equal(await top(), kept);
  assert.equal(await shown().then((r) => r.length), 99);
  assert(await link.evaluate((el) => el === document.activeElement));
  await section("New Todos").locator("summary").click();
  await link.press("Enter");
  await page.getByRole("button", { name: "Back to Todos" }).click();
  await loaded(99);
  await page.waitForFunction(
    (want) => Math.abs(document.querySelector('[aria-label="Planned Todos"]').scrollTop - want) < 2,
    kept,
  );
  assert.equal(await section("New Todos").count(), 0); // Closed, so its region is not exposed.
  assert.equal(await page.locator("details.td-group[open]").count(), 1);

  // A new search starts again from the first rows.
  await page.getByLabel("Filter by state").selectOption("planned");
  await loaded(45);
  assert.equal(await page.getByText(lone).count(), 0);
  await page.setViewportSize({ width: 390, height: 820 });
  await page.waitForFunction(() => document.documentElement.scrollWidth <= innerWidth);
  assert((await rows.boundingBox()).height <= 820 * 0.42 + 1);
  if (process.env.SHOTS) await page.screenshot({ path: process.env.SHOTS + "/sections-phone.png" });
  for (const id of ids.slice(0, 100)) if (id !== first[0]) await rpc("delete", { id, revision: 2 });
  await rpc("delete", { id: lone, revision: 1 });
}

/* Progress pills: green in proportion to the percentage, readable in both themes, live and of constant size. */
async function progressPills(page) {
  const origin = new URL(page.url()).origin;
  await page.setViewportSize({ width: 1370, height: 910 });
  const rpc = await todoRpc(page, origin);
  const tasks = (done) => ["T1", "T2", "T3", "T4"].map((id, i) => task(id, i < done ? "done" : "pending", 1));
  const ids = [];
  for (let done = 0; done <= 4; done += 1) {
    const { id } = await rpc("create", { title: `Progress ${done} of 4` });
    await rpc("publish", { id, revision: 1, plan: planOf(tasks(done)) });
    ids.push(id);
  }
  const unplanned = (await rpc("create", { title: "No plan" })).id;
  await page.goto(origin + "/todos");
  const pill = (id) => page.locator(".td-item").filter({ hasText: id }).locator(".td-item-progress");
  const look = (id) =>
    pill(id).evaluate((el) => {
      const { color, backgroundImage } = getComputedStyle(el);
      return { color, stop: Number(/(\d+)%/.exec(backgroundImage)?.[1] ?? -1), width: el.offsetWidth };
    });
  await pill(ids[0]).waitFor();
  const completed = page.locator("details.td-group").filter({ hasText: "Completed" });
  if (!(await completed.evaluate((el) => el.open))) await completed.locator("summary").click();
  await pill(ids[4]).waitFor();
  const dark = await page.evaluate(() => document.body.classList.contains("body--dark"));
  for (const theme of [true, false]) {
    await page.evaluate((on) => document.body.classList.toggle("body--dark", on), theme);
    const looks = [];
    for (const id of ids) looks.push(await look(id));
    assert.deepEqual(looks.map((l) => l.stop), [0, 25, 50, 75, 100]);
    assert.equal(new Set(looks.map((l) => l.color)).size, 5, JSON.stringify(looks));
    assert.equal((await look(unplanned)).stop, -1);
    if (process.env.SHOTS)
      await page.screenshot({ path: `${process.env.SHOTS}/pills-${theme ? "dark" : "light"}.png` });
  }
  await page.evaluate((on) => document.body.classList.toggle("body--dark", on), dark);
  const { width } = await look(ids[1]);
  await rpc("task_status", { id: ids[1], revision: 2, task_id: "T2", status: "done" });
  await pill(ids[1]).filter({ hasText: "50%" }).waitFor({ timeout: 15000 });
  assert.equal((await look(ids[1])).stop, 50);
  assert(Math.abs((await look(ids[1])).width - width) <= 2);
  await page.setViewportSize({ width: 390, height: 820 });
  // The menu closes by itself on a narrow window, after a short movement.
  await page.waitForFunction((id) => {
    const row = [...document.querySelectorAll(".td-item")].find((el) => el.textContent.includes(id));
    const box = row.querySelector(".td-item-progress").getBoundingClientRect();
    const top = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
    return box.right <= innerWidth && row.contains(top) && document.documentElement.scrollWidth <= innerWidth;
  }, ids[1]);
  if (process.env.SHOTS) await page.screenshot({ path: process.env.SHOTS + "/pills-phone.png" });
  await rpc("reopen", { id: ids[4], revision: 2 });
  for (const [i, id] of ids.entries()) await rpc("delete", { id, revision: i === 1 || i === 4 ? 3 : 2 });
  await rpc("delete", { id: unplanned, revision: 1 });
}

/* Dots beside a plan: number, jump, size while scrolling, keyboard, live change and narrow windows. */
async function planDots(page) {
  const origin = new URL(page.url()).origin;
  await page.setViewportSize({ width: 1370, height: 910 });
  const rpc = await todoRpc(page, origin);
  const { id } = await rpc("create", { title: "Dots" });
  await page.goto(origin + "/todos/" + id);
  await page.getByRole("button", { name: "Agent Plan" }).click();
  const dots = page.locator(".td-dot-link");
  assert.equal(await dots.count(), 0);
  // T3 is taller than the window; T5 and T6 are too short to ever fill most of it.
  const tasks = [
    task("T1", "done", 5),
    task("T2", "cancelled", 12),
    task("T3", "pending", 70),
    task("T4", "pending", 12),
    task("T5", "pending", 1),
    task("T6", "pending", 1),
  ];
  await rpc("publish", { id, revision: 1, plan: planOf(tasks) });
  await page.reload();
  await dots.first().waitFor();
  assert.equal(await dots.count(), 6);
  assert.equal(await dots.first().getAttribute("aria-label"), "T1 · Task T1");

  const current = (index) =>
    page.waitForFunction((want) => {
      const all = [...document.querySelectorAll(".td-dot-link")];
      return all.filter((d) => d.ariaCurrent).length === 1 && all[want].ariaCurrent === "true";
    }, index);
  const size = (index) =>
    dots.nth(index).locator("span").evaluate((el) => el.getBoundingClientRect().width);
  const cardTop = (key) => page.locator("#td-task-" + key).evaluate((el) => el.getBoundingClientRect().top);
  const header = await page.locator(".gc-header").evaluate((el) => el.getBoundingClientRect().bottom);
  const settle = async () => {
    let last = -1;
    for (let y = await page.evaluate(() => scrollY); y !== last; y = await page.evaluate(() => scrollY)) {
      last = y;
      await page.waitForTimeout(150);
    }
    await page.waitForTimeout(250);
  };

  const box = await page.locator(".td-dots").boundingBox();
  const card = await page.locator("#td-task-T1").boundingBox();
  assert(box.x >= card.x + card.width - 1, "The dots cover the cards");
  assert(Math.abs(box.y + box.height / 2 - (header + (910 - header) / 2)) < 2);

  for (const [index, key] of [[2, "T3"], [0, "T1"], [3, "T4"]]) {
    await dots.nth(index).click();
    await current(index);
    await page.locator("#td-task-" + key + ".is-found").waitFor();
    await settle();
    assert(Math.abs((await cardTop(key)) - header - 16) < 3, key + " at " + (await cardTop(key)));
  }
  await dots.nth(5).click();
  await settle();
  await current(5);
  const last = await page.locator("#td-task-T6").boundingBox();
  assert(last.y >= header && last.y + last.height <= 910);

  // Sizes follow the wheel: the card that fills the window has the largest dot.
  await page.mouse.move(600, 500);
  await dots.nth(2).evaluate((el) => el.blur());
  await page.evaluate(() => {
    const el = document.getElementById("td-task-T3");
    window.scrollTo(0, scrollY + el.getBoundingClientRect().top + 300);
  });
  await current(2);
  await page.waitForTimeout(250);
  const sizes = [];
  for (let i = 0; i < 6; i += 1) sizes.push(await size(i));
  assert(sizes.every((s, i) => i === 2 || s < sizes[2]), sizes.join());
  await page.mouse.wheel(0, 400);
  await settle();
  await current(2);
  await page.evaluate(() => window.scrollTo(0, 0));
  await current(0);

  // One Tab stop, arrows between the dots, and a title for the focused or pointed dot.
  assert.equal(await page.locator('.td-dot-link[tabindex="0"]').count(), 1);
  await dots.first().focus();
  const hint = page.locator(".td-dots-hint");
  assert.equal(await hint.innerText(), "T1 · Task T1");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("ArrowDown");
  assert.equal(await hint.innerText(), "T3 · Task T3");
  await page.keyboard.press("End");
  await page.keyboard.press("ArrowDown");
  assert.equal(await hint.innerText(), "T6 · Task T6");
  await page.keyboard.press("Home");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await current(1);
  await settle();
  assert(Math.abs((await cardTop("T2")) - header - 16) < 3);
  await dots.nth(1).evaluate((el) => el.blur());
  await dots.nth(4).hover();
  assert.equal(await hint.innerText(), "T5 · Task T5");
  if (process.env.SHOTS)
    for (const theme of ["dark", "light"]) {
      await page.evaluate((dark) => document.body.classList.toggle("body--dark", dark), theme === "dark");
      await page.waitForTimeout(300);
      await page.screenshot({ path: `${process.env.SHOTS}/dots-${theme}.png` });
    }
  await page.mouse.move(600, 500);
  await hint.waitFor({ state: "hidden" });

  // Reduced motion jumps at once.
  await page.emulateMedia({ reducedMotion: "reduce" });
  await dots.nth(3).click();
  await page.waitForTimeout(60);
  assert(Math.abs((await cardTop("T4")) - header - 16) < 3);
  await page.emulateMedia({ reducedMotion: null });

  // A plan of 60 tasks published elsewhere: the column stays in the window and follows the current dot.
  const many = Array.from({ length: 60 }, (_, i) => task("M" + i, "pending", 2));
  await rpc("publish", { id, revision: 2, plan: planOf(many) });
  await page.waitForFunction(() => document.querySelectorAll(".td-dot-link").length === 60, null, {
    timeout: 12000,
  });
  await page.waitForTimeout(300);
  const column = await page.locator(".td-dots-column").boundingBox();
  assert(column.y >= header && column.y + column.height <= 910);
  await page.evaluate(() => window.scrollTo(0, document.getElementById("td-task-M57").offsetTop + 200));
  await page.waitForTimeout(900);
  const seen = await page.locator(".td-dot-link.is-current").boundingBox();
  assert(seen.y >= column.y - 1 && seen.y + seen.height <= column.y + column.height + 1);
  const slowest = await page.evaluate(async () => {
    const long = [];
    new PerformanceObserver((list) => long.push(...list.getEntries().map((e) => e.duration))).observe({
      type: "longtask",
    });
    const end = document.documentElement.scrollHeight;
    for (let y = 0; y < end; y += 150) {
      window.scrollTo(0, y);
      await new Promise(requestAnimationFrame);
    }
    return Math.max(0, ...long);
  });
  assert(slowest < 100, "Long task of " + slowest + " ms while scrolling");

  await page.getByRole("button", { name: "Edit plan" }).click();
  assert.equal(await dots.count(), 0);
  await page.getByRole("button", { name: "Cancel edit" }).click();
  await dots.first().waitFor();
  await page.getByRole("button", { name: "Human Notes" }).click();
  assert.equal(await dots.count(), 0);
  await page.getByRole("button", { name: "Agent Plan" }).click();
  await dots.first().waitFor();
  await page.setViewportSize({ width: 390, height: 820 });
  await page.locator(".td-dots").waitFor({ state: "hidden" });
  await rpc("delete", { id, revision: 3 });
}

async function smoke() {
  const url = new URL(process.argv[2]);
  assert.equal(url.hostname, "127.0.0.1");
  const browser = await chromium.launch({ executablePath: process.env.CHROME_BIN || undefined });
  try {
    const page = await browser.newPage({ viewport: { width: 1370, height: 910 } });
    const errors = [];
    page.on("pageerror", (e) => {
      console.error(e.message);
      errors.push(e.message);
    });
    page.setDefaultTimeout(7000);
    await page.goto(url.origin + "/todos");
    const button = (name) => page.getByRole("button", { name, exact: true }).first();
    const click = (name) => button(name).click();
    const search = page.getByLabel("Search Todos");
    await search.waitFor();
    assert((await page.locator(".gc-sidebar").boundingBox()).x >= 0);
    assert.equal(await button("Reset search").count(), 0);
    await search.fill("missing");
    await click("Clear search");
    assert.equal(await search.inputValue(), "");
    await page.getByLabel("Filter by state").selectOption("planned");
    await page.getByLabel("Search mode").selectOption("lexical");
    await search.fill("missing");
    await click("Search");
    await page.getByText("No matches", { exact: true }).waitFor();
    await click("Clear search");
    await click("Reset search");
    await button("Reset search").waitFor({ state: "hidden" });
    assert.equal(await page.getByLabel("Filter by state").inputValue(), "");
    assert.equal(await page.getByLabel("Search mode").inputValue(), "hybrid");
    const top = async (loc) => Math.round((await loc.boundingBox()).y);
    assert(Math.abs((await top(search)) - (await top(button("Search")))) < 5);
    await click("New Todo");
    await page.getByPlaceholder("What needs to change?").fill("Save button overlaps keyboard");
    await click("Create Todo");
    await detailHeader(page, click);
    const tools = page.locator(".td-add");
    const toolbar = await tools.boundingBox();
    const tabs = await page.locator(".td-tabs").boundingBox();
    assert(toolbar.y >= tabs.y + tabs.height);
    assert(Math.abs(toolbar.x + toolbar.width / 2 - tabs.x - tabs.width / 2) < 3);
    assert.equal(await button("Import media").count(), 0);
    assert.equal(await tools.locator(".td-dropzone").count(), 1);
    assert.equal(await button("Activity").count(), 0);
    assert.equal(await button("Linked work").count(), 0);
    await page.locator(".td-flow-connector").waitFor();
    await page.evaluate(() => {
      window.copied = "";
      navigator.clipboard.writeText = async (text) => {
        window.copied = text;
      };
    });
    await page.getByRole("button", { name: "Copy create plan prompt" }).click();
    await page.locator(".td-prompt-copy .material-icons").filter({ hasText: "check" }).waitFor();
    assert.match(await page.evaluate(() => window.copied), /^Create .+TD-0001/);
    await click("Add text");
    await click("Remove");
    assert.equal(await page.locator(".td section:not(.td-plan) article").count(), 0);
    await click("Add text");
    await page.getByPlaceholder("Write Markdown note…").fill("Move Save above the keyboard.");
    await click("Duplicate");
    await resizeNote(page);
    await click("Remove");
    await click("Cancel");
    assert.equal(await page.locator(".td section:not(.td-plan) article").count(), 2);
    await click("Remove");
    await click("Confirm removal");
    assert.equal(await page.locator(".td section:not(.td-plan) article").count(), 1);
    assert.equal(await button("Undo removal").count(), 0);
    await page.getByText("All changes saved", { exact: true }).waitFor();
    await failedSave(page);
    await importedNotes(page, click);
    await editorLayout(page, click);
    await uploadImage(page, 640, 360, "before.png");
    await page.getByLabel("Image description").fill("Before keyboard opens");
    await page.getByRole("button", { name: "Remove", exact: true }).last().click();
    await click("Cancel");
    assert.equal(
      await page
        .locator(".td article")
        .filter({ has: page.locator("img") })
        .getByRole("button", { name: "Expand text note" })
        .count(),
      0,
    );
    await editor(page, click);
    await pinReferences(page);
    await click("Annotate");
    await page.getByRole("button", { name: "Highlight" }).locator("svg").waitFor();
    await click("Cancel");
    assert.match(await page.locator(".td-description").innerText(), /Before keyboard opens/);
    await page.getByRole("heading", { name: "Keyboard layout" }).waitFor();
    await page.getByRole("button", { name: "Move up" }).last().click();
    await click("Agent Plan");
    await page.getByLabel("Problem", { exact: true }).fill("Problem for keyboard");
    await page.getByLabel("Expected outcome", { exact: true }).fill("Outcome for keyboard");
    await click("Add task");
    await page.getByLabel("Task title", { exact: true }).fill("Adjust footer");
    await page.getByLabel("Acceptance criteria", { exact: true }).fill("Save visible");
    await page.getByLabel("Verification", { exact: true }).fill("Check phone");
    await click("Add subtask");
    await page.getByLabel("Subtask title", { exact: true }).fill("Verify viewport");
    await page.getByLabel("Add evidence").selectOption({ index: 1 });
    await click("Save draft");
    await page.getByText("New Plan · Draft", { exact: true }).waitFor();
    await page.reload();
    await click("Agent Plan");
    assert.equal(
      await page.getByLabel("Problem", { exact: true }).inputValue(),
      "Problem for keyboard",
    );
    await page.getByLabel("Target specs", { exact: true }).first().fill("S001");
    await click("Publish plan");
    await page.getByText("Plan · v1", { exact: true }).waitFor();
    const specChip = page.locator(".td-spec-chip").first();
    assert.equal(await specChip.getAttribute("href"), "/specs/S001");
    const wfChip = page.locator(".td-wf-chip").first();
    const wfHref = await wfChip.getAttribute("href");
    assert.match(wfHref, /^\/workflows\/[a-z0-9_-]+$/i);
    const planPageUrl = page.url();
    await wfChip.click();
    await page.waitForURL("**" + wfHref);
    await page.getByText("Agent Workflow Blueprint Explorer", { exact: true }).waitFor();
    await page.goto(planPageUrl + "#plan");
    await page.getByText("Plan · v1", { exact: true }).waitFor();
    await page.evaluate(() => {
      window.copied = "";
      navigator.clipboard.writeText = async (text) => {
        window.copied = text;
      };
    });
    const promptIcon = page.locator(".td-prompt-copy .material-icons");
    assert.equal(await promptIcon.innerText(), "play_arrow");
    await page.getByRole("button", { name: "Copy implement plan prompt" }).click();
    await promptIcon.filter({ hasText: "check" }).waitFor();
    assert.match(await page.evaluate(() => window.copied), /^Proceed with implementing .+TD-0001/);
    await page.locator(".td-subtask-row input[type='checkbox']").first().check();
    await button("Reopen").waitFor();
    await page.goto(page.url().split("#")[0]);
    await page.getByText("Plan · v1", { exact: true }).waitFor();
    assert.equal(await button("Agent Plan").getAttribute("aria-pressed"), "true");
    assert(await button("Copy task").isVisible());
    assert.equal(await button("Edit title").count(), 0);
    assert.equal(await button("Delete Todo").count(), 0);
    await click("Human Notes");
    for (const name of ["Remove", "Add text", "Import media", "Share tab", "Save now", "Annotate"])
      assert.equal(await button(name).count(), 0);
    await click("Reopen");
    await button("Mark completed").waitFor();
    await page.goto(page.url().split("#")[0]);
    await page.getByText("Plan · v1", { exact: true }).waitFor();
    assert.equal(await button("Agent Plan").getAttribute("aria-pressed"), "true");
    assert(await page.getByText("Problem for keyboard", { exact: true }).isVisible());
    await page.getByRole("link", { name: /File 1/ }).waitFor();
    const picker = page.getByLabel("Find task or specification");
    await picker.fill("unmatched-name");
    await page.getByText("No matching tasks or specifications.").waitFor();
    for (const [term, id] of [
      ["keyboard", "S001"],
      ["footer", "TSK-001"],
    ]) {
      await picker.fill(term);
      await page.locator(".td-options button").filter({ hasText: id }).click();
      await page.getByRole("link", { name: id, exact: true }).waitFor();
    }
    await page.reload();
    await page.getByText("Plan · v1", { exact: true }).waitFor();
    assert.equal(await button("Agent Plan").getAttribute("aria-pressed"), "true");
    for (const id of ["TSK-001", "S001"])
      await page.getByRole("link", { name: id, exact: true }).waitFor();
    await click("Unlink");
    await page.getByRole("link", { name: "TSK-001", exact: true }).waitFor({ state: "hidden" });
    await picker.fill("TSK-001");
    await page.locator(".td-options button").filter({ hasText: "TSK-001" }).click();
    await page.getByRole("link", { name: "TSK-001", exact: true }).waitFor();
    await page.getByRole("heading", { name: "Activity" }).waitFor();
    await click("Human Notes");
    await page.getByRole("button", { name: "Edit raw Markdown" }).first().click();
    await page.getByPlaceholder("Write Markdown note…").first().fill("Updated note text.");
    await page.getByText("All changes saved", { exact: true }).waitFor();
    await page.evaluate(() => {
      window.copied = "";
      navigator.clipboard.writeText = async (text) => {
        window.copied = text;
      };
    });
    await promptIcon.filter({ hasText: "edit_note" }).waitFor();
    await page.getByRole("button", { name: "Copy modify plan prompt" }).click();
    await promptIcon.filter({ hasText: "check" }).waitFor();
    assert.match(await page.evaluate(() => window.copied), /^Modify .+TD-0001.*:\s*$/);
    assert(await page.locator(".td-prompt-copy.is-stale").isVisible());
    await click("Remove");
    await page.getByText("The plan will keep its reference to the file.").waitFor();
    await click("Cancel");
    const todoUrl = page.url().split("#")[0];
    await page.goto(url.origin + "/settings/appearance");
    await page.getByRole("button", { name: "Dark", exact: true }).click();
    await page.locator("body.body--dark").waitFor();
    await page.goto(todoUrl);
    await page.locator("body.body--dark").waitFor();
    await page.getByText("Plan · v1", { exact: true }).waitFor();
    assert.equal(await button("Agent Plan").getAttribute("aria-pressed"), "true");
    await click("Human Notes");
    await share(page, click);
    await page.setViewportSize({ width: 390, height: 820 });
    await page.waitForFunction(
      () => document.querySelector(".gc-sidebar").getBoundingClientRect().right <= 1,
    );
    await page.waitForFunction(
      () =>
        document.documentElement.scrollWidth <= 390 &&
        document.querySelector(".td-heading").clientWidth >= 300,
    );
    await checkActionOrder(page);
    await page.setViewportSize({ width: 320, height: 820 });
    await checkActionOrder(page);
    await page.setViewportSize({ width: 390, height: 820 });
    const editMobileRaw = page.getByRole("button", { name: "Edit raw Markdown" }).first();
    if (await editMobileRaw.count()) await editMobileRaw.click();
    const mobileNote = page.getByLabel("Text note", { exact: true }).first();
    const large = (await mobileNote.boundingBox()).height;
    await click("Collapse text note");
    assert((await mobileNote.boundingBox()).height < large);
    await click("Expand text note");
    assert.equal((await mobileNote.boundingBox()).height, large);
    await mobileEditor(page, click);
    await click("Edit title");
    const rename = page.getByLabel("Title", { exact: true });
    await rename.fill("Keyboard layout " + "x".repeat(90));
    await rename.press("Enter");
    await page.waitForFunction(() => document.documentElement.scrollWidth <= 390);
    assert(await button("Copy task").isVisible());
    await click("Back to Todos");
    await search.fill("Updated note text.");
    await search.press("Enter");
    const itemRow = page.locator(".td-item").filter({ hasText: "Updated note text." });
    await itemRow.locator(".td-item-progress").filter({ hasText: /tasks · \d+%/ }).waitFor();
    await itemRow.locator(".td-item-dates").filter({ hasText: /Created .+ · Updated .+/ }).waitFor();
    await itemRow.click();
    await page.locator(".td-note-rendered").first().waitFor();
    assert((await page.locator(".td-heading h1").innerText()).endsWith("x".repeat(90)));
    await click("Delete Todo");
    await click("Cancel");
    await click("Delete Todo");
    await click("Confirm deletion");
    await page.getByText("No Todos yet").waitFor();
    await priorities(page);
    await longSections(page);
    await progressPills(page);
    await planDots(page);
    assert.deepEqual(errors, []);
    console.log("Todo browser test passed", page.url());
  } finally {
    await browser.close();
  }
}
smoke().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
