# Snapshot fields

* institutions.years uses academic year, total kWh, renewable kWh, renewable nameplate kWp and built ft². Percent fields use 100 as unity. First changes are null. baseline uses January–December 2025 synthetic kWh.
* sensitivity uses grid, discharge, spill, loss and balance in kWh, peak and forecast MAE in kW, project NPV in INR and flags as a count. ok also requires no missed service.
* Annual plant results use hourly kW summed as kWh. shared counts direct received solar, packShared is separate, charge and discharge are AC quantities. throughput sums both. saved removes demand and shift retains it. Peak is coincident import kW. violations count flagged hours. Cash, bills and npv are INR. co2 is tonnes.
* Weather arrays are ordered hourly IST temperature °C and AC kW per kWp. The SHA-256 of serialized weather differs from the Parquet file digest. Account IDs partition dispatch and billing. Null tariff terms are unknown. A zero export payment is a scenario choice.
* Report CSV uses scenario, section, field and JSON value. Parse the fourth column as JSON. The scenario hash includes configuration, private readings when used, model revision, pack and weather. Reproduction of private cases requires the original local series.
