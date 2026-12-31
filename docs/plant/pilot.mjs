// One proposed building. Reuse circuit templates as zones, never as a survey.
export function pilot(template) {
  const c = structuredClone(template);
  c.nodes = c.nodes.filter(b => ["Academic","Laboratories","Library and administration"].includes(b.kind));
  for (const b of c.nodes) {
    Object.assign(b, {account:1, count:1, name:"FoT / " + b.kind, existing:0,
      extra:b.kind==="Academic" ? 50 : 0, capacity:0, power:0});
  }
  return c;
}
