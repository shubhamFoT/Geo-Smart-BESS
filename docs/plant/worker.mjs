import { compare } from "./engine.mjs";
const data = fetch("./data.json").then((r) => r.json());
onmessage = async ({ data: { c, day } }) => {
  try {
    postMessage({ result: compare(await data, c, day) });
  } catch (e) {
    postMessage({ error: e.message });
  }
};
