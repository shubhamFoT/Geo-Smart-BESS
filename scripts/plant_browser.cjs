const assert = require("node:assert/strict"),
  { join } = require("node:path");
const engine = process.env.BROWSER || "chromium";
(async () => {
  const b = await require("playwright")[engine].launch({
    executablePath: process.env.LAB_EXECUTABLE,
  });
  try {
    for (const width of [1440, 375]) {
      const page = await b.newPage({ viewport: { width, height: 960 } });
      const errors = [];
      page.on("pageerror", (e) => {
        errors.push(e.message);
        console.error(e.message);
      });
      page.setDefaultTimeout(90000);
      await page.goto("http://127.0.0.1:8077/plant/");
      await page.locator("#stats b").first().waitFor();
      const shot = async (name, id) => {
        if (process.env.LAB_SHOTS && width === 1440) {
          const path = join(process.env.LAB_SHOTS, name + ".png");
          if (id) await page.locator("#" + id).screenshot({ path });
          else await page.screenshot({ path });
        }
      };
      await shot("workspace");
      await shot("network", "flow");
      await shot("profiles", "chart");
      await shot("catalogue", "directory");
      await shot("comparison", "compare");
      await shot("finance", "impact");
      assert.match(await page.innerText("#delta"), /39,413/);
      assert.match(await page.innerText("#links"), /Hostels/);
      console.log(
        await page.evaluate(() => [
          innerWidth,
          document.documentElement.scrollWidth,
          ...Array.from(document.querySelectorAll("*"))
            .filter(
              (el) =>
                !el.closest(".scroll,#map,#chart,#annual,details") &&
                el.getBoundingClientRect().right > innerWidth + 1,
            )
            .map((el) => el.tagName + el.id)
            .slice(0, 6),
        ]),
      );
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
      await page.click("#play");
      await page.waitForFunction(
        () => document.querySelector("#hour").value !== "12",
      );
      await page.click("#play");
      await page.locator("#hour").fill("18");
      assert.match(await page.innerText("#nodes"), /Serve deficit/);
      await shot("evening", "flow");
      await page.selectOption("#mode", "A");
      assert.match(await page.innerText("#money"), /Selected case/);
      const download = page.waitForEvent("download");
      await page.click("#download");
      assert.equal((await download).suggestedFilename(), "campus-plan.txt");
      await page.fill("#budget", "0");
      await page.click("#explore");
      await page.locator("#labResults").waitFor();
      assert.equal(await page.locator("#designTable tbody tr").count(), 10);
      assert.match(await page.innerText("#recommend"), /Existing leads/);
      assert.match(await page.innerText("#designTable"), /Over budget/);
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
      await page.fill("#budget", "");
      await page.selectOption("#policy", "Q");
      await page.click("#explore");
      await page.locator("#labResults").waitFor();
      assert.match(await page.innerText("#designTable"), /Pareto/);
      await shot("design", "design");
      await page.fill("#name", "Gandhinagar");
      assert.equal(await page.locator("#list button").count(), 1);
      await page.selectOption("#site", "north");
      await page.waitForFunction(() =>
        document.querySelector("#status").textContent.includes("9 synthetic"),
      );
      assert.match(await page.innerText("#delta"), /58,256/);
      await shot("north", "compare");
      await page.selectOption("#placement", "central");
      await page.click("#explore");
      await page.click("#cancelLab");
      assert(await page.isHidden("#labResults"));
      await page.click("#isolate");
      assert(await page.isHidden("#output"));
      await page.click("#add");
      assert.equal(await page.locator("#edit tbody tr").count(), 16);
      assert.deepEqual(errors, []);
      console.log(engine, width, "pass");
      await page.close();
    }
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
