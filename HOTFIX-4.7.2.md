# V4.7.2 cloud reliability

Baseline `3a7f9cb`. HTTP 429, browser challenges, HTML responses and fetch failures now end the current connection attempt. A visible Retry-After takes precedence. Without a usable header, rate limits and challenges pause live requests in this tab for 10 seconds. Retry manually after the indicated wait. The cloud button checks readiness only. Use the tool’s Retry or Run button to repeat work.

Financial Lab allows 30 seconds for readiness and configuration together. A slow cold start may require another attempt. Other readiness checks retain the 150-second ceiling for slow hosts. Calculations retain their existing deadlines.

The browser cannot clear an upstream challenge. CORS can hide status and headers, leaving only a generic connection error. Cooldowns are local to the page and do not coordinate across tabs. No production recovery has been verified.

Local check — `node tests/cloud471.test.mjs` uses mocked transport and time. Full regression matrix deferred to hosted CI.
