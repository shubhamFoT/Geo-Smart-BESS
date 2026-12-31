"""Build deterministic static evidence and citation files from reviewed records."""
import hashlib
import json
from pathlib import Path

out = Path("frontend/evidence")
out.mkdir(exist_ok=True)
sources = []

def add(key, title, publisher, date, url, section, claim, limitation, coverage="General method",
        units=None, version=None, status="reviewed", doi=None, reuse="Link only. Check publisher terms."):
    if url.startswith("10."):
        doi, url = url, "https://doi.org/" + url
    sources.append(dict(id=key, title=title, publisher=publisher, publication=date, doi=doi,
                        url=url, accessed="2026-12-31", section=section, version=version,
                        coverage=coverage, units=units, reuse=reuse, claim=claim,
                        limitations=limitation, status=status, sha256=None))

add("nirf", "Sustainable Institutions • Submitted Institute Data IR-B-U-0139", "IIT Gandhinagar", None,
    "https://iitgn.ac.in/assets/pdfs/nirf/nirf-2026/SDG_Institution_NIRF_2026.pdf", "pp. 2–3, electricity table",
    "Annual consumption, renewable generation, installed capacity and built area", "Unknown meter scope and cutoffs",
    "Gandhinagar AY 2022–23 to 2024–25", "kWh, kWp, ft²", "NIRF 2026")
add("allocation", "Solar Photovoltaic Systems", "IIT Gandhinagar CSD", None,
    "https://csd.iitgn.ac.in/wp/practice3/", "Solar Photovoltaic Systems",
    "Approximate academic 190, hostel 120, carport 190", "No hourly split", "IITGN, undated", "kWp")
add("solar", "Solar Energy", "IIT Gandhinagar", None, "https://campus.iitgn.ac.in/solar.html",
    "Solar Energy Generation", "Existing PV feeds campus grid", "No circuit or export rights inferred", "IITGN, undated", "kWp")
add("north", "North Campus", "University of Delhi", None, "https://www.du.ac.in/index.php?page=north-campus",
    "College directory", "North Delhi study geography", "No electrical interconnection evidence", "Delhi, undated")
add("hostel", "Welcome to Meghdoot Hostel", "University of Delhi", None, "https://meghdoothostel.du.ac.in/",
    "Welcome", "Example of a university residence for eligible postgraduate and research students", "No FoT allocation inferred", "Delhi, undated")
add("drc", "Annual Report 2024–25", "Daulat Ram College", None,
    "https://www.dr.du.ac.in/sites/default/files/2025-04/DRC%202024-25%20Annual%20Report%20_compressed.pdf",
    "p. 69", "Installed rooftop PV 333", "Full-year availability assumed", "Delhi 2024–25", "kWdc")
add("archive", "Historical Weather API", "Open-Meteo", None, "https://open-meteo.com/en/docs/historical-weather-api",
    "Reanalysis models", "Hourly temperature, radiation and wind", "Original eleven requests have no model pin",
    "India 2023–25 extract", "°C, W/m², m/s", reuse="Attribute Open-Meteo and underlying providers. Check dataset terms.")
add("era5", "The ERA5 global reanalysis", "Hersbach et al.", "2020", "10.1002/qj.3803",
    "Article identity", "Model family explicitly selected only for Gandhinagar", "No site validation", "Global", version="ERA5", status="metadata only")
add("pvlib", "pvlib python: a python package for modeling solar energy systems", "Holmgren, Hansen and Mikofski", "2018",
    "10.21105/joss.00884", "JOSS 3(29), 884", "Library used for solar position, POA, SAPM and PVWatts", "Paper does not establish local coefficients", version="Python package 0.16.1")
add("trees", "LightGBM: A Highly Efficient Gradient Boosting Decision Tree", "Ke et al.", "2017",
    "https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html",
    "Abstract", "Tree boosting family used in surrogate", "No imported accuracy or speed claim")
add("cqr", "Conformalized Quantile Regression", "Romano, Patterson and Candès", "2019-05-08",
    "https://arxiv.org/abs/1905.03222", "Abstract", "Quantile models plus held-out conformal correction", "Exchangeability cannot be assumed for field data", version="v1")
add("dispatch", "Implementation of Optimal Two-Stage Scheduling of Energy Storage System Based on Big-Data-Driven Forecasting—An Actual Case Study in a Campus Microgrid",
    "Jeong, Shin, Im, Park and Kim", "2019-03-22", "10.3390/en12061124", "Introduction and scheduling framework",
    "Prior art for forecast updates and campus storage dispatch", "Our hourly lag heuristic lacks their five-minute correction and field trial")
add("network", "pandapower - an Open Source Python Tool for Convenient Modeling, Analysis and Optimization of Electric Power Systems",
    "Thurner et al.", "2017", "https://arxiv.org/abs/1709.06743", "Abstract",
    "Balanced network solver comparison", "Preprint reviewed. Journal DOI landing page inaccessible. No solver equivalence.", doi="10.1109/TPWRS.2018.2829021")
add("cea", "CO₂ Baseline Database for the Indian Power Sector", "Central Electricity Authority", None,
    "https://cea.nic.in/api/cdm-report-version/view-pdf/hi/76#page=24", "Annexure I, 2023–24 including RE",
    "0.727 weighted average for imported energy", "Not marginal or a forecast", "India FY 2023–24", "tCO₂/MWh", "CEA file 76", "table excerpt reviewed")
add("gerc", "UGVCL tariff order FY 2024–25", "GERC", "2024-06-01",
    "https://gercin.org/wp-content/uploads/2024/06/UGVCL-2321-2024-Tariff-Order-for-FY-2024-25-dtd.-01.06.2024.pdf",
    "Printed p. 250, GLP item 3 and HTP-II applicability", "GLP base price 390 paise/unit plus INR 70 per installation-month", "Cannot assign to IITGN", "Gujarat FY 2024–25", "paise/unit, INR/installation-month", status="excerpt reviewed")
add("derc-fy22", "Electricity Tariff for FY 2021–22", "DERC", "2021-09-30",
    "https://derc.gov.in/sites/default/files/Press%20Release%202022%20Eng%2030.09.2021.pdf#page=5",
    "Annexure p. 5, entries 2.1 and 2.2", "Non-domestic fixed and energy charges for Delhi licensees including TPDDL",
    "Historical extract only. Apparent energy billing cannot be substituted for kWh.", "Delhi FY 2021–22", "INR/kVAh, INR/kVA-month", status="table excerpt reviewed")
add("derc", "Tariff Orders", "DERC", None, "https://www.derc.gov.in/tarriff-orders", "TPDDL entries",
    "Delhi utility order lookup", "True-up is not proof of campus rates", "Delhi")
add("bee", "Compendium on DSM measures undertaken by DISCOMs", "Bureau of Energy Efficiency", None,
    "https://www.beeindia.gov.in/sites/default/files/publications/files/Compendium_on_DSM_measures_by_DISCOMs_BEE.pdf#page=18",
    "p. 18", "Demand response and efficiency distinguished", "No campus flexible fraction inferred", "India", status="excerpt reviewed")
add("mnre", "PM Surya Ghar residential CFA examples", "MNRE", None,
    "https://mnre.gov.in/static/uploads/2025/07/5307df6a2e5fa7bdf8a5efa80a5ab29c.pdf#page=9",
    "p. 9 example iii", "Residential cap 78000", "No institutional subsidy inferred", "India", "INR", status="excerpt reviewed")
add("outlook", "TotalEnergies Energy Outlook 2026", "TotalEnergies", "2026-11-02",
    "https://totalenergies.com/newsroom/totalenergies-energy-outlook-2026-517258/?lang=eng",
    "Scenario overview", "Context for comparing scenarios only", "No model input", "Global through 2060")
add("iitb-roofs", "Annual Report 2013–14", "IIT Bombay", None,
    "https://www.iitb.ac.in/sites/www.iitb.ac.in/files/AnnualReport/2016/AnnualReport2013-14.pdf#page=18",
    "p. 18, 1MW Solar PV Power Plant", "Distributed academic rooftop installation of 1 MWp",
    "Historical report only. Current status and meter scope unknown.", "Mumbai 2013–14", "MWp", status="excerpt reviewed")
add("iiser-roofs", "Sustainability Report", "IISER Pune", None,
    "https://www.iiserpune.ac.in/storage/media-library/05ad0af4-076f-4f68-9cac-dc6b17ac4847.pdf#page=8",
    "p. 8, Green Infrastructure, Solar Energy", "Academic rooftop solar plant of 787 kWp",
    "Current status and meter scope unknown.", "Pune, period unresolved", "kWp", status="excerpt reviewed")
add("fot-building", "Executive Council 1276, 12 July 2025", "University of Delhi", "2025-07-12",
    "https://www.du.ac.in/uploads/new-web/03102025-1278-Appendix-1.pdf#page=22",
    "p. 22, construction projects", "New building for Faculty of Technology",
    "Project listing only. Handover, room inventory, PV and meter boundaries unverified.", "Delhi 2025", status="table excerpt reviewed")
add("dsm", "An Optimal Energy Management System for University Campus Using the Hybrid Firefly Lion Algorithm (FLA)",
    "H. Ullah, M. Khan, I. Hussain, I. Ullah, P. Uthansakul and N. Khan", "2021-09-22",
    "10.3390/en14196028", "Abstract and section 1", "Separate shiftable and protected loads",
    "Our task windows do not reproduce their pricing signal, waiting-time objective or hybrid algorithm.")
add("sam", "Technoeconomic Modeling of Battery Energy Storage in SAM", "DiOrio, Dobos, Janzou, Nelson and Lundstrom", "2015",
    "https://docs.nlr.gov/docs/fy15osti/64641.pdf", "Sections 2.2–2.3, equations 14–16",
    "Thermal balance and trapezoidal integration comparison in scripts/thermal46.mjs",
    "Geo-Smart uses fixed-forcing exponential updates and throughput ageing instead of rainflow. No SAM execution.",
    version="NREL/TP-6A20-64641", doi="10.2172/1225314")
for key,title,org,url in [
    ("planning","Energy Planning Policy","IITGN","https://csd.iitgn.ac.in/wp/wp-content/uploads/2021/11/Energy_Planning_Policy_IITGN.pdf"),
    ("cea-index","Baseline index","CEA","https://cea.nic.in/cdm-co2-baseline-view?lang=en&mappingId=234"),
    ("gerc-index","Tariff orders","GERC","https://www.gercin.org/orders/tariff_orders")]:
    add(key,title,org,None,url,None,"None","No readable text retrieved from this URL",status="blocked")
files = sorted(p for folder in ("data/weather","configs","artifacts","frontend/plant") for p in Path(folder).glob("*")
               if p.suffix in {".json",".parquet",".joblib",".gz"})
hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
for p in files:
    key = "local-" + p.stem
    add(key,p.name,"Team Strategos • local snapshot",None,
        "https://github.com/shubhamFoT/Geo-Smart-BESS/blob/main/" + p.as_posix() if p.name=="synthetic_grid.parquet" else
        "https://github.com/shubhamFoT/Geo-Smart-BESS/blob/2724050/" + str(p),
        str(p), "Reproduction input or retained output", "Distributed original synthetic training grid; checksum verifies retained bytes" if p.name=="synthetic_grid.parquet" else "Checksum verifies bytes only",
        "India • baseline", version="2724050",status="local fingerprint")
    sources[-1]["sha256"]=hashes[str(p)]
assert len({s['id'] for s in sources}) == len(sources)
(out/"sources.json").write_text(json.dumps(sources,ensure_ascii=False,indent=2)+"\n")
Path("reports/v4_6/SHA256SUMS").write_text("".join(f"{v}  {k}\n" for k,v in hashes.items()))

bib, ieee = [], []
for s in sources:
    if s["status"] in ("blocked", "local fingerprint"):
        continue
    fields = dict(author="{"+s["publisher"]+"}", title="{"+s["title"]+"}",
                  year=(s["publication"] or "")[:4], url=s["url"], doi=s["doi"],
                  note=s["section"]+", accessed "+s["accessed"])
    bib.append("@misc{"+s["id"]+",\n"+",\n".join("  "+k+" = {"+v+"}" for k,v in fields.items() if v)+"\n}\n")
    ieee.append(f'[{len(ieee)+1}] {s["publisher"]}, “{s["title"]},” {s["publication"] or "n.d."}, {s["section"]}. '
                + ("doi: "+s["doi"]+". " if s["doi"] else "")+f'[Online]. Available: {s["url"]}. Accessed: {s["accessed"]}.')
for p in (Path("REFERENCES.bib"),out/"references.bib"):
    p.write_text("\n".join(bib))
(out/"ieee.txt").write_text("\n\n".join(ieee)+"\n")
