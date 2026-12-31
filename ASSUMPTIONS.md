# Assumption register

[Campus](CAMPUS.md) · [Pricing](frontend/evidence/tariffs.json) · [Hardware](configs/hardware_catalog.json) · [Financial engine](docs/FINANCE.md)

For the browser campus study, replace the flat ₹7/kWh and ₹400/kVA-month with contract inputs. The editor accepts nonnegative charges. The 8% annual discount, 11-year horizon and 1% annual maintenance are fixed research settings. No taxes, escalation or export revenue in that calculation. Parameter stress tests are documented in [comparison](reports/v4_6/comparison.md). Bounds in the editor protect the calculation and confer no engineering approval.

Historical runs retain their original assumptions even when the price file postdates the weather. No verified back-billing series or current campus quote is available. Do not treat any utility label as confirmation of service. Reconcile contract demand, applicable year, class, TOD, adjustments, netting and taxes before prospective use. No universal storage emissions benefit follows from annual average accounting.

Three historical billing examples are isolated under historicalExtracts. The GERC GLP schedule uses a per-installation charge and has eligibility conditions. The DERC non-domestic schedule uses apparent energy and a fixed charge per kVA. These incomplete schedules cannot be applied directly to the flat kWh screening model. No interpolation across years is performed.
