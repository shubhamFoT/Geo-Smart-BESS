# Browser acceptance · 27.10

Playwright 1.56.1 with headless Chromium exercised the FastAPI dashboard
on loopback. The final local run passed 27 checks in 8.655 s with warm caches.
No unexpected console or page errors were detected. Two local-only routes
simulate an HTTP 503 and delayed response for retry and cancellation checks.
All financial assertions use real API responses. Production mode skips
fault injection. The test covers Chromium emulation, not physical devices.

* [Site comparison at 1480 px](site.png) and [mobile navigation at 390 px](mobile.png)
* [Annual flows with replacement markers](cash-flow.png)
* [Discount sensitivity and price surface](sensitivity.png)
* [Fleet settlement](fleet.png)

Run the server on port 8077, install Playwright as documented in the root
README and run `LAB_SHOTS=/tmp/lab node scripts/finance_browser.cjs`.
