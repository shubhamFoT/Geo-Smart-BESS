const assert = require("node:assert/strict");
const engine = process.env.BROWSER || "chromium";

(async () => {
    const browser = await require("playwright")[engine].launch({executablePath:process.env.LAB_EXECUTABLE});
    try {
        const offline = await browser.newPage();
        await offline.route("**/metrics", route => route.abort());
        await offline.route("**/recommend", route => route.abort());
        await offline.goto("http://127.0.0.1:8077/");
        await offline.locator('.gs-nav-button[data-gs-route="planner"]').click();
        await offline.locator("#plannerStatus").filter({hasText:"Saved example"}).waitFor();
        await offline.selectOption("#objective", "max_life");
        await offline.check("#has_ev");
        await offline.check("#include_dispatch_pay");
        await offline.check("#include_backup_credit");
        await offline.getByRole("button", {name:/Leh Cold Desert/}).click();
        assert.equal(await offline.inputValue("#city"), "leh");
        assert.equal(await offline.inputValue("#objective"), "max_npv");
        assert.equal(await offline.inputValue("#dispatch_start_hr"), "18");
        assert.equal(await offline.locator("#configPanel input:checked").count(), 0);
        assert.match(await offline.innerText("#plannerStatus"), /Saved example/);
        await offline.close();

        const page = await browser.newPage({viewport:{width:360,height:740}, reducedMotion:"reduce"});
        const $ = selector => page.locator(selector);
        const focused = item => item.evaluate(el => el === document.activeElement);
        await page.goto("http://127.0.0.1:8077/");
        const toggle = $("#gs-mobile-toggle");
        const menu = $("#gs-sidebar");
        assert(await menu.evaluate(el => el.inert));
        await toggle.focus();
        await page.keyboard.press("Enter");
        assert(await focused(menu.locator("[aria-current]")));
        await page.keyboard.press("Escape");
        assert(await focused(toggle) && await menu.evaluate(el => el.inert));
        await toggle.press("Space");
        await menu.locator('[data-gs-route="vpp"]').press("Enter");
        assert(await focused($("#gs-page-title")) && await menu.evaluate(el => el.inert));
        let busyRequests = 0;
        await page.route("**/vpp/day", route => {
            busyRequests++;
            return route.fulfill({status:503, headers:{"Retry-After":"7"}});
        });
        await $("#vpp-day").click();
        await $("#vpp-status").filter({hasText:"Retry in 7 seconds"}).waitFor();
        assert(await $("#vpp-day").isEnabled());

        // An early manual retry must not replay the request.
        await $("#vpp-day").click();
        await page.waitForTimeout(300);
        assert.equal(busyRequests, 1, "Retry-After must prevent premature requests");
        console.log("Retry-After cooldown prevents premature requests");

        // Allow the advertised cooldown to expire before recovery.
        await page.unroute("**/vpp/day");
        await page.waitForTimeout(7100);
        await $("#vpp-day").click();
        await $("#vpp-results").waitFor({timeout:120000});
        console.log("VPP recovers after the Retry-After cooldown");
        await $('#vpp-form [name="monthly_kwh"]').fill("550");
        assert(await $("#vpp-results").isHidden() && await $("#vpp-csv").isDisabled());
        await page.setViewportSize({width:1280,height:768});
        await page.waitForFunction(() => !document.getElementById("gs-sidebar").inert);
        await menu.locator('[data-gs-route="planner"]').click();
        await page.route("**/recommend", route => route.fulfill({status:422,json:{detail:"<b>invalid</b>"}}));
        await $("#runBtn").click();
        await $("#outputArea [role=alert]").waitFor();
        assert.equal(await $("#outputArea b").count(), 0);
        assert.equal(await $("#outputArea [role=alert]").innerText(), "<b>invalid</b>");
        console.log(engine, "navigation, busy recovery and text-only error rendering passed");
    } finally {
        await browser.close();
    }
})().catch(error => { console.error(error); process.exitCode = 1; });
