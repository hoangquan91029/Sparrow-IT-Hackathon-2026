"use strict";

window.Sparrow = (() => {
  const { t, error, locale } = window.SparrowI18n;
  const required = (condition, key, values) => { if (!condition) throw error(key, values); };
  const finite = value => typeof value === "number" && Number.isFinite(value);
  const point = value => Array.isArray(value) && value.length === 2 && value.every(finite);
  const object = value => value && typeof value === "object" && !Array.isArray(value);
  const id = value => (typeof value === "string" && value.length > 0) || Number.isSafeInteger(value);
  const mm2 = 1_000_000;
  const formats = new Map();
  function format(value, digits = 2, minimum = 0) {
    if (value == null) return "—";
    const key = `${locale()}:${digits}:${minimum}`;
    if (!formats.has(key)) formats.set(key, new Intl.NumberFormat(locale(), {
      maximumFractionDigits: digits, minimumFractionDigits: minimum
    }));
    return formats.get(key).format(value);
  }
  const squareMeters = value => value == null ? "—" : `${format(value / mm2)} m²`;
  const seconds = value => value == null ? "—" : `${format(value, 2, 2)} s`;
  const percent = value => value == null ? "—" : `${format(value * 100)}%`;
  const polygonArea = vertices => Math.abs(vertices.reduce((sum, p, i) => {
    const q = vertices[(i + 1) % vertices.length];
    return sum + p[0] * q[1] - q[0] * p[1];
  }, 0)) / 2;
  const area = shape => "radius" in shape ? Math.PI * shape.radius ** 2 : polygonArea(shape.vertices);

  function read(raw, label) {
    try { return JSON.parse(raw); } catch { throw error("{label} is not valid JSON.", { label }); }
  }

  function input(raw) {
    const data = read(raw, () => t("Input"));
    required(object(data) && finite(data.L) && data.L > 0 && finite(data.W) && data.W > 0
      && finite(data.L * data.W), "Input requires finite positive L and W in millimeters.");
    required(Array.isArray(data.pieces) && data.pieces.length > 0, "Input requires a nonempty pieces array.");
    const shapes = new Map();
    let setArea = 0;
    data.pieces.forEach((piece, i) => {
      const label = () => t("Input piece {index}", { index: i + 1 });
      required(object(piece) && id(piece.id) && !shapes.has(piece.id), "{label} needs a unique piece ID.", { label });
      required(Number.isSafeInteger(piece.quantity) && piece.quantity > 0, "{label} needs a positive integer quantity.", { label });
      required(("radius" in piece) !== ("vertices" in piece), "{label} needs either radius or vertices.", { label });
      const valid = "radius" in piece ? finite(piece.radius) && piece.radius > 0
        : Array.isArray(piece.vertices) && piece.vertices.length >= 3 && piece.vertices.every(point);
      required(valid, "{label} has an invalid radius or polygon coordinate.", { label });
      const originalArea = area(piece);
      required(finite(originalArea) && originalArea > 0, "{label} has zero or non-finite area.", { label });
      shapes.set(piece.id, { ...piece, area: originalArea });
      setArea += originalArea * piece.quantity;
    });
    required(finite(setArea) && setArea > 0 && Number.isSafeInteger(Math.floor(data.L * data.W / setArea)),
      "The complete-set area is outside the supported numeric range.");
    return { raw, data, shapes, setArea, fabricArea: data.L * data.W, competition: data.L === 6000 && data.W === 1500 };
  }

  function layout(raw, model) {
    const result = read(raw, () => t("Placements"));
    required(object(result) && Array.isArray(result.placements), "Placements JSON needs a placements array.");
    const groups = new Map();
    result.placements.forEach((placement, i) => {
      const label = () => t("Placement {index}", { index: i + 1 });
      required(object(placement) && Number.isSafeInteger(placement.set_id), "{label} needs an integer set_id.", { label });
      const shape = model.shapes.get(placement.piece_id);
      required(shape, "{label} references an unknown piece_id.", { label });
      const valid = "radius" in shape ? point(placement.center) && !("vertices" in placement)
        : !("center" in placement) && Array.isArray(placement.vertices)
          && placement.vertices.length === shape.vertices.length && placement.vertices.every(point);
      required(valid, "{label} needs the original vertex count or a finite circle center.", { label });
      if (!groups.has(placement.set_id)) groups.set(placement.set_id, new Map());
      const quantities = groups.get(placement.set_id);
      quantities.set(placement.piece_id, (quantities.get(placement.piece_id) || 0) + 1);
    });
    const complete = [...groups.values()].filter(group =>
      group.size === model.shapes.size && [...model.shapes].every(([key, shape]) => group.get(key) === shape.quantity)
    ).length;
    return { raw, placements: result.placements, complete, incomplete: groups.size - complete };
  }

  function metrics(model, arrangement, context = {}) {
    const state = context.timeout ? "timeout" : context.invalid ? "invalid"
      : context.local ? "local" : "unverified";
    const count = ["timeout", "invalid"].includes(state) ? 0 : arrangement?.complete ?? null;
    const covered = count == null ? null : model.setArea * count;
    const upper = Math.floor(model.fabricArea / model.setArea);
    return { state, count, upper, covered, gap: count == null ? null : upper - count,
      waste: covered == null ? null : model.fabricArea - covered,
      utilization: covered == null ? null : covered / model.fabricArea };
  }

  const names = { E: "E · Adaptive baseline", F: "F · Rust scheduler" };
  const states = { local: "Locally checked", unverified: "Unverified", invalid: "Invalid · reported",
    timeout: "Time-limit violation · reported" };

  function download(data, type, name) {
    const url = URL.createObjectURL(data instanceof Blob ? data : new Blob([data], { type }));
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function svgSource(svg) {
    const clone = svg.cloneNode(true);
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    return new XMLSerializer().serializeToString(clone);
  }

  async function png(svg, name) {
    const view = svg.viewBox.baseVal;
    const scale = 1800 / view.width;
    const canvas = document.createElement("canvas");
    canvas.width = 1800;
    canvas.height = Math.ceil(view.height * scale);
    const photo = new Image();
    const url = URL.createObjectURL(new Blob([svgSource(svg)], { type: "image/svg+xml;charset=utf-8" }));
    try {
      photo.src = url;
      await photo.decode();
      const context = canvas.getContext("2d");
      context.fillStyle = "white";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(photo, 0, 0, canvas.width, canvas.height);
      const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
      if (!blob) throw error("PNG export is unavailable in this browser.");
      download(blob, "image/png", name);
    } finally { URL.revokeObjectURL(url); }
  }

  return { input, layout, metrics, format, percent, seconds, squareMeters, names, states,
    download, svgSource, png, mm2 };
})();
