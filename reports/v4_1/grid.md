# 27.14 · Synthetic distribution study

This six-bus radial benchmark is an engineering assumption. No BPCL or utility network records were used. A balanced, positive sequence, three-phase equivalent runs at 100 MVA base. The 1 pu 66 kV slack feeds a 63 MVA 66/33 kV ideal-ratio transformer with 0.009+j0.085 pu series impedance on its own rating. Lines 1–2, 2–3, 1–4 and 4–5 have respectively 0.075+j0.13, 0.09+j0.15, 0.12+j0.18 and 0.10+j0.14 Ω total series impedance per phase. Current limits correspond to 50, 24, 8 and 5 MVA at 33 kV nominal. Shunts, taps, unbalance, harmonics, protection and islanding are omitted.

Nodes 2 and 3 split the matched fleet active exchange and gross household reactive demand 60/40. Loads have assumed 0.97 lagging power factor. Inverters exchange active power only. Node 4 adds commercial demand at 0.95 PF (25% off hours, full from 08 through 19 IST). Node 5 adds constant industry at 0.94 and evening EV demand from 18 through 22 at 0.99. The same additional loads apply to all cases. Battery trajectories are cyclic. Grid-only uses gross demand. Solar uses baseline net demand. The study screens dispatch after simulation without closing the loop on line limits.

For radial constant-PQ networks, the backward sweep sums conjugate(S/V) currents and the forward sweep updates child voltage by subtracting ZI from the parent voltage. Each iteration updates all bus voltages. The solver rejects low-voltage collapse, 80-iteration nonconvergence and complex mismatch above 1e-6 MVA. Convergence requires less than 1e-11 pu update. Sending-end powers, I²Z losses, current loading and reverse flow are calculated per snapshot. Screen limits default to 0.95–1.05 pu, with no claim about statutory compliance. This restricted solver avoids an additional general-purpose power-flow package on the single-worker host. Independent two-bus roots check load, reverse flow, loss and current. There is no published solution for this synthetic topology.

Default Jaipur, 17 June 2025, 24 snapshots, 1.5 MW commercial, 2.3 MW industry, 0.7 MW EV. Maximum complex power imbalance across the 96 solves was below 3e-10 MVA.

| Mode | Minimum pu | Maximum transformer % | Loss MWh |
|---|---:|---:|---:|
| Grid | 0.97223 | 68.56 | 3.35673 |
| Solar | 0.97223 | 68.56 | 2.58571 |
| Independent | 0.97642 | 54.02 | 2.13219 |
| Coordinated | 0.97665 | 54.02 | 2.12173 |

POST /jobs with `{"operation":"distribution","inputs":{"day":"2025-06-17","hours":24}}`. Choose 1–72 consecutive hours in one year. Inspect the solver flags before interpreting values. Reproduce with `python -m pytest tests/test_distribution.py`.
