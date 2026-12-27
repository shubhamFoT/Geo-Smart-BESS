const assert = require("node:assert/strict");
const fs = require("node:fs");
const engine = process.env.BROWSER || "chromium";
const dest = process.env.LAB_SHOTS;
(async () => {
  const browser = await require("playwright")[engine].launch({
    executablePath: process.env.LAB_EXECUTABLE,
  });
  try {
    for (const width of [1440, 375]) {
      const page = await browser.newPage({
        viewport: { width, height: width === 375 ? 830 : 1000 },
        reducedMotion: "reduce",
      });
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      page.setDefaultTimeout(15000);
      await page.goto("http://127.0.0.1:8077/");
      const $ = (s) => page.locator(s);
      if (width === 375) await $("#gs-mobile-toggle").press("Enter");
      await $('.gs-nav-button[data-gs-route="campus"]').press("Enter");
      const button = $("#campus button[type=submit]");
      const status = $("#campus [role=status]");
      await button.waitFor();
      assert(
        await $("#gs-page-title").evaluate((e) => document.activeElement === e),
      );
      assert(
        await $("#campus :is(input,select)").evaluateAll((els) =>
          els.every((el) => el.labels.length),
        ),
      );
      const shot = async (name) => {
        if (dest)
          await page.screenshot({
            // Capture the workspace without the developer names in the desktop sidebar.
            clip:
              width > 1000
                ? await page.evaluate(() => {
                    const x = document
                      .querySelector(".gs-workspace")
                      .getBoundingClientRect().left;
                    return {
                      x,
                      y: 0,
                      width: innerWidth - x,
                      height: innerHeight,
                    };
                  })
                : undefined,
            path: dest + "/" + name + "-" + width + ".png",
          });
      };
      await shot("configuration");
      await button.press("Enter");
      await $("#ca-year").waitFor();
      assert.match(await status.innerText(), /complete/);
      assert.equal(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
        true,
      );
      await $("#ca-year").evaluate((el) =>
        el.closest("section").scrollIntoView(),
      );
      await page.waitForTimeout(350);
      await shot("simulation");
      for (const [id, n] of [
        ["year", 5],
        ["day", 25],
      ]) {
        const download = page.waitForEvent("download");
        await $("#ca-" + id).click();
        const lines = fs
          .readFileSync(await (await download).path(), "utf8")
          .trim()
          .split(/\r?\n/);
        assert.equal(lines.length, n);
        if (id === "year")
          assert.ok(Math.abs(+lines[1].split(",")[1] - 1988101.55483) < 0.01);
      }
      if (width === 1440 && dest && engine === "chromium") {
        await page.pdf({
          path: dest + "/audit.pdf",
          format: "A4",
          printBackground: true,
        });
      }
      await $("#campus [name=day]").fill("1");
      assert.equal(await $("#ca-year").count(), 0);
      const csv = $("#campus [name=file]");
      const data = [
        "timestamp,kwh",
        ...Array.from(
          { length: 8760 },
          (_, i) =>
            new Date(Date.UTC(2025, 0, 1, i)).toISOString().slice(0, 16) +
            ",5.000",
        ),
      ];
      const upload = async (lines) => {
        await csv.setInputFiles({
          name: "sample.csv",
          mimeType: "text/csv",
          buffer: Buffer.from(lines.join("\n")),
        });
        await button.press("Enter");
        await page.waitForFunction(
          () => !document.querySelector("#campus button[type=submit]").disabled,
        );
      };
      for (const invalid of [
        data.slice(1),
        data.with(2, data[1]),
        data.with(1, "2025-01-01T00:00,NaN"),
        data.with(3, "2025-01-01T02:00,-1"),
      ]) {
        await upload(invalid);
        assert.match(
          await status.innerText(),
          /Invalid CSV|Expected timestamp/,
        );
      }
      await upload(data);
      assert.match(await $("#campus").innerText(), /Imported gross load/);
      assert.match(await $("#campus").innerText(), /43,800/);
      assert.deepEqual(errors, []);
      await page.close();
      console.log(
        engine,
        width,
        "keyboard, layout, CSV and annual study passed",
      );
    }
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
