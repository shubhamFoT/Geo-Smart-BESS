import data from "../frontend/plant/data.json" with { type: "json" };
import { profile } from "../frontend/plant/engine.mjs";
for (const [key, d] of [
  ["iitgn", 135],
  ["north", 148],
]) {
  const c = data.sites[key],
    date = new Date(Date.UTC(2025, 0, d + 1)),
    w = data.weather[c.city];
  const rows = Array.from({ length: 24 }, (_, h) =>
    c.nodes.map((b) =>
      profile(
        b,
        c,
        date,
        h,
        w.temp[24 * d + h],
        w.pv[24 * d + h] * (b.existing + b.extra),
        24 * d + h,
        false,
      ),
    ),
  );
  console.log(
    JSON.stringify({
      key,
      c,
      rows,
      date,
      temps: w.temp.slice(24 * d, 24 * d + 24),
      pack: data.pack,
    }),
  );
}
