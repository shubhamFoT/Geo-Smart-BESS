# Geo-Smart BESS — Physics-Informed Digital Twin & ML Recommender
**Team Strategos** · BPCL × IIM Visakhapatnam NTMIL Ideathon 2026–27 (Theme 2: Energy Storage & Grid Resilience)

* **Live Web App (GitHub Pages):** https://shubhamfot.github.io/Geo-Smart-BESS/
* **Live ML API & Swagger Docs (Render Docker):** https://geo-smart-bess.onrender.com/docs
* **Equations & Assumptions:** [`docs/EQUATIONS.md`](docs/EQUATIONS.md)
* **Automated Physics & Finance Tests:** `python tests/test_physics.py` (5 passing invariants)
* **Surrogate Validation (`sector-cqr-v2`):**
  * **Residential:** Annual Saving $R^2 = 0.9899$, MAE ₹2,407/yr, CQR P10–P90 coverage **79.6%** (target 80%), **2.48 ms** for 24 designs.
  * **Industry (C&I):** Annual Saving $R^2 = 0.9860$, MAE ₹38,925/yr, CQR P10–P90 coverage **82.7%** (target 80%), **2.19 ms** for 24 designs.
