"use strict";

(() => {
  const $ = id => document.getElementById(id);
  const S = window.Sparrow;
  const { t, locale } = window.SparrowI18n;
  const { element } = window.SparrowViewer;
  const rows = window.sparrowCatalog.rows;
  const colors = { E: "#5f5a53", F: "#b94700" };
  const area = 6000 * 1500;
  const text = (tag, value) => {
    const node = document.createElement(tag);
    node.textContent = value;
    return node;
  };
  const sum = (values, fn) => values.reduce((total, value) => total + fn(value), 0);
  const group = values => ["E", "F"].map(variant => values.filter(row => row.variant === variant)).filter(list => list.length);
  let sortKey = "case";
  let sortOrder = 1;

  function label(x, y, value, options = {}) {
    return element("text", { x, y, fill: "#5a5550", "font-size": 12,
      "font-family": "system-ui, sans-serif", ...options }, value);
  }

  function frame(svg, xmax, ymax, xLabel, yLabel, xf, yf) {
    const plot = { x: 59, y: 32, w: 533, h: 174 };
    svg.replaceChildren(element("rect", { width: 620, height: 264, fill: "#fff" }));
    for (let i = 0; i <= 4; i++) {
      const y = plot.y + plot.h - plot.h * i / 4;
      const x = plot.x + plot.w * i / 4;
      svg.append(element("path", { d: `M${plot.x} ${y}h${plot.w}`, stroke: "#e6e3e0", fill: "none" }),
        label(plot.x - 7, y + 4, yf(ymax * i / 4), { "text-anchor": "end" }),
        label(x, plot.y + plot.h + 18, xf(xmax * i / 4), { "text-anchor": "middle" }));
    }
    svg.append(label(plot.x, 15, yLabel), label(plot.x + plot.w, 250, xLabel, { "text-anchor": "end" }));
    return plot;
  }

  function waste(svg, runs) {
    const grouped = group(runs);
    const duration = Math.max(1, ...runs.map(run => run.duration), ...runs.flatMap(run => run.steps.map(step => step[0])));
    const maxTime = Math.max(120, Math.ceil(duration / 30) * 30);
    const maxWaste = Math.max(1, ...grouped.map(list => sum(list, run => run.area) / S.mm2));
    const plot = frame(svg, maxTime, maxWaste, t("Recorded time (s)"), t("Waste area (m²)"),
      value => S.format(value, 0), value => S.format(value, 1));
    grouped.forEach((list, i) => {
      const variant = list[0].variant;
      const times = [...new Set([0, ...list.flatMap(run => run.steps.map(step => step[0])), duration])].sort((a, b) => a - b);
      const values = times.map(time => sum(list, run => {
        const count = run.steps.findLast(step => step[0] <= time)?.[1] ?? 0;
        return Math.max(0, run.area - count * run.setArea) / S.mm2;
      }));
      const y = value => plot.y + plot.h - plot.h * value / maxWaste;
      const x = time => plot.x + plot.w * time / maxTime;
      const route = times.reduce((path, time, j) => j === 0 ? `M${x(time)} ${y(values[j])}`
        : `${path}H${x(time)}V${y(values[j])}`, "");
      const dash = variant === "E" ? "6 4" : "none";
      svg.append(element("path", { d: route, fill: "none", stroke: colors[variant], "stroke-width": 2.5,
        "stroke-dasharray": dash, "stroke-linejoin": "round" }));
      const start = plot.x + 135 * i;
      svg.append(element("path", { d: `M${start} 244h20`, stroke: colors[variant], "stroke-width": 2,
        "stroke-dasharray": dash }), label(start + 24, 248, variant === "F" ? "F · Rust" : t("E · Baseline")));
    });
    if (!runs.length) svg.append(label(325, 118, t("No recorded runs match the filters."), { "text-anchor": "middle" }));
  }
  window.SparrowCharts = { waste };

  function distribution(list) {
    const svg = $("util-chart");
    const x = value => 62 + value * 520;
    svg.replaceChildren(element("rect", { width: 620, height: 264, fill: "#fff" }));
    for (let i = 0; i <= 4; i++) {
      const position = x(i / 4);
      svg.append(element("path", { d: `M${position} 39V213`, stroke: "#e6e3e0" }),
        label(position, 232, `${25 * i}%`, { "text-anchor": "middle" }));
    }
    for (const [index, variants] of group(list).entries()) {
      const y = 92 + index * 77;
      const variant = variants[0].variant;
      svg.append(label(x(0), y - 24, t(S.names[variant])));
      variants.forEach((row, i) => {
        const xPos = x(row.utilization);
        const d = ((i % 4) - 1.5) * 9;
        const mark = variant === "E" ? element("rect", { x: xPos - 4, y: y + d - 4, width: 8, height: 8, fill: colors.E })
          : element("circle", { cx: xPos, cy: y + d, r: 4.5, fill: colors.F });
        mark.append(element("title", {}, `${row.case}: ${S.percent(row.utilization)}`));
        svg.append(mark);
      });
    }
    if (!list.length) svg.append(label(325, 118, t("No matching results."), { "text-anchor": "middle" }));
  }

  const measures = [
    ["Total waste", "m²", run => sum(run, r => r.waste) / S.mm2],
    ["Complete sets", "sets", run => sum(run, r => r.count)],
    ["Average runtime", "s", run => sum(run, r => r.wall) / run.length],
    ["Average utilization", "%", run => 100 * sum(run, r => r.utilization) / run.length, 100],
    ["Locally checked", "%", run => 100 * run.filter(r => r.local).length / run.length, 100],
  ];

  function cards(list) {
    const grouped = group(list);
    $("bench-cards").replaceChildren(...measures.map(([title, unit, calculate, fixedMax]) => {
      const card = document.createElement("article");
      card.className = "bench-card";
      card.append(text("h3", t(title)));
      const max = fixedMax ?? Math.max(1, ...grouped.map(calculate));
      for (const runs of grouped) {
        const variant = runs[0].variant;
        const amount = calculate(runs);
        const row = document.createElement("div");
        row.className = "bar-row";
        row.dataset.variant = variant;
        const bar = document.createElement("span");
        bar.className = "bar";
        bar.setAttribute("aria-hidden", "true");
        const progress = document.createElement("span");
        progress.style.width = `${amount / max * 100}%`;
        bar.append(progress);
        row.append(text("span", variant), bar, text("span", `${S.format(amount)} ${t(unit)}`));
        card.append(row);
      }
      if (!grouped.length) card.append(text("p", t("Unavailable")));
      return card;
    }));
  }

  function render() {
    const test = $("bench-case").value;
    const strategy = $("bench-strategy").value;
    const validation = $("bench-validation").value;
    const filtered = rows.filter(row => (!test || test === row.case) && (!strategy || strategy === row.variant)
      && (!validation || row[validation]));
    cards(filtered);
    const cases = new Set(filtered.map(row => row.case)).size;
    $("chart-note").textContent = cases
      ? t("Best saved counts across {cases} {units}. Final counts carry forward after each run ends.", {
        cases, units: cases === 1 ? "input" : "inputs"
      })
      : t("No recorded runs match these filters.");
    waste($("wa-chart"), filtered.map(row => ({ ...row, area, setArea: (area - row.waste) / row.count })));
    distribution(filtered);
    $("save-chart").disabled = !filtered.length;
    filtered.sort((a, b) => sortOrder * (typeof a[sortKey] === "number" ? a[sortKey] - b[sortKey]
      : a[sortKey].localeCompare(b[sortKey], locale())));
    $("bench-table").replaceChildren(...filtered.map(row => {
      const tr = document.createElement("tr");
      tr.append(...[row.case, t(S.names[row.variant]), S.format(row.count), S.format(row.waste / S.mm2),
        S.percent(row.utilization), S.format(row.wall), t(row.independent ? "Local + independent" : "Locally checked")].map(value => text("td", value)));
      return tr;
    }));
  }

  $("bench-case").replaceChildren(new Option(t("All 12 tests"), ""),
    ...[...new Set(rows.map(row => row.case))].sort().map(key => new Option(key, key)));
  for (const id of ["bench-case", "bench-strategy", "bench-validation"]) $(id).addEventListener("change", render);
  for (const button of document.querySelectorAll("[data-sort]")) button.addEventListener("click", () => {
    sortOrder = sortKey === button.dataset.sort ? -sortOrder : 1;
    sortKey = button.dataset.sort;
    document.querySelectorAll("th[aria-sort]").forEach(th => th.removeAttribute("aria-sort"));
    button.closest("th").setAttribute("aria-sort", sortOrder === 1 ? "ascending" : "descending");
    render();
  });
  $("save-chart").addEventListener("click", () => S.png($("wa-chart"), "WA-time.png").catch(error => {
    $("chart-note").textContent = error.message;
  }));
  document.addEventListener("sparrow:language", () => {
    $("bench-case").options[0].textContent = t("All 12 tests");
    render();
  });
  render();
})();
