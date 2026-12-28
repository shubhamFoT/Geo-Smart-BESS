import { study, design, price } from "./design.mjs";
const data = fetch("./data.json").then((r) => r.json());
onmessage = async ({ data: { c, placement, mode } }) => {
  try {
    const source = await data;
    const variants = [
      ["Existing", "A", {}],
      ["PV only", "C", {}],
      ["Half PV", "C", { pv: 0.5 }],
      [
        mode === "O" ? "Independent" : "Local routing",
        { P: "V", G: "L", Q: "U", O: "B" }[mode],
        {},
      ],
      ["Legacy", "D", {}],
      ["Half pack", mode, { storage: 0.5 }],
      ["As entered", mode, {}],
      ["Lower inverter", mode, { inverter: 0.5 }],
      ["Half PV + pack", mode, { pv: 0.5 }],
      ["Double pack", mode, { storage: 2 }],
    ];
    const rows = [];
    for (const [name, m, opts] of variants) {
      const cfg = design(c, { ...opts, central: placement === "central" });
      const r = study(source, cfg, m);
      price(r, rows[0] ?? r);
      rows.push({
        ...r,
        name,
        kwp: cfg.nodes.reduce(
          (s, b) => s + b.existing + (m === "A" ? 0 : b.extra),
          0,
        ),
        kwh: "AC".includes(m)
          ? 0
          : cfg.nodes.reduce((s, b) => s + b.capacity, 0),
      });
      postMessage({ progress: rows.length });
    }
    postMessage({ rows });
  } catch (e) {
    postMessage({ error: e.message });
  }
};
