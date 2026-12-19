"use strict";

(() => {
  const { t } = window.SparrowI18n;
  const SVG = "http://www.w3.org/2000/svg";
  const palettes = ["#e4ddd1", "#d4c2b0", "#e8b38f", "#d8d9ce", "#e4cbaa", "#c9b8ab"];
  const orange = "#ff6b00";
  const blockColors = ["#f39753", "#79a7b3", "#a5b87a"];
  const outline = "#6a5343";

  function element(tag, attrs, content) {
    const node = document.createElementNS(SVG, tag);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
    if (content != null) node.textContent = content;
    return node;
  }

  function paint(svg, model, arrangement, options = {}) {
    svg.replaceChildren();
    if (!model) return [];
    const { L, W } = model.data;
    const group = element("g", { transform: `translate(0 ${W}) scale(1 -1)` });
    group.append(element("rect", { width: L, height: W, fill: options.hero ? "#ffeadb" : "#fff",
      stroke: "#a15728", "stroke-width": options.hero ? 1.4 : 1, "vector-effect": "non-scaling-stroke" }));
    const grid = element("g", { class: "fabric-grid", stroke: "#e9e6e1", "stroke-width": 1,
      "vector-effect": "non-scaling-stroke", "pointer-events": "none" });
    if (options.grid) {
      const step = L > 2000 ? 500 : Math.max(1, Math.ceil(Math.max(L, W) / 10));
      for (let x = step; x < L && x / step < 100; x += step) grid.append(element("path", {
        d: `M${x} 0V${W}`, "vector-effect": "non-scaling-stroke"
      }));
      for (let y = step; y < W && y / step < 100; y += step) grid.append(element("path", {
        d: `M0 ${y}H${L}`, "vector-effect": "non-scaling-stroke"
      }));
      group.append(grid);
    }
    const pieces = (arrangement?.placements || []).map((placement, i) => {
      const shape = model.shapes.get(placement.piece_id);
      const paletteIndex = Math.abs(placement.set_id) % palettes.length;
      const selected = options.selected === placement.set_id;
      const fill = options.block ? blockColors[placement.set_id - 1]
        : selected ? orange : palettes[paletteIndex];
      const attrs = { fill, stroke: selected ? "#733600" : outline, "stroke-width": selected ? 1.2 : .45,
        "vector-effect": "non-scaling-stroke" };
      const node = "radius" in shape
        ? element("circle", { ...attrs, cx: placement.center[0], cy: placement.center[1], r: shape.radius })
        : element("polygon", { ...attrs, points: placement.vertices.map(point => point.join(",")).join(" ") });
      if (!options.hero && !options.exported) {
        node.dataset.placement = i;
        node.append(element("title", {}, t("Piece {piece}, set {id}", { piece: placement.piece_id, id: placement.set_id })));
      }
      group.append(node);
      return node;
    });
    svg.append(group);
    return pieces;
  }

  class Viewer {
    constructor(svg, select) {
      this.svg = svg;
      this.select = select;
      this.pointer = null;
      svg.addEventListener("pointerdown", event => this.down(event));
      svg.addEventListener("pointermove", event => this.move(event));
      svg.addEventListener("pointerup", event => this.up(event));
      svg.addEventListener("pointercancel", event => this.up(event));
      svg.addEventListener("keydown", event => {
        if (!this.model) return;
        if (["-", "+", "="].includes(event.key)) {
          event.preventDefault();
          this.zoom(event.key === "-" ? .8 : 1.25);
        }
      });
    }

    show(model, arrangement, options) {
      const change = this.model !== model;
      this.model = model;
      this.arrangement = arrangement;
      this.options = options;
      paint(this.svg, model, arrangement, options);
      if (change) this.reset();
    }

    reset() {
      if (!this.model) return;
      const { L, W } = this.model.data;
      const margin = Math.min(L, W) * .09;
      this.base = { x: -margin, y: -margin, w: L + 2 * margin, h: W + 2 * margin };
      this.view = { ...this.base };
      this.apply();
    }

    apply() {
      const { w, h } = this.view;
      const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
      const x = this.view.x = clamp(this.view.x, this.base.x, this.base.x + this.base.w - w);
      const y = this.view.y = clamp(this.view.y, this.base.y, this.base.y + this.base.h - h);
      this.svg.setAttribute("viewBox", `${x} ${y} ${w} ${h}`);
      this.svg.classList.toggle("is-zoomed", this.zoomed);
      document.querySelector("#zoom-out").disabled = !this.zoomed;
      document.querySelector("#zoom-in").disabled = this.base.w / w >= 12;
      const scale = document.querySelector("#scale-label");
      if (scale) scale.textContent = t("{zoom}× zoom · {width} mm fabric width", {
        zoom: window.Sparrow.format(this.base.w / w, 1, 1), width: window.Sparrow.format(this.model.data.W)
      });
    }

    get zoomed() {
      return this.view.w < this.base.w * .999;
    }

    world(x, y) {
      return new DOMPoint(x, y).matrixTransform(this.svg.getScreenCTM().inverse());
    }

    zoom(factor) {
      if (!this.model) return;
      const view = this.view;
      const scale = Math.min(12, Math.max(1, this.base.w / view.w * factor));
      const w = this.base.w / scale;
      const h = this.base.h / scale;
      this.view = { x: view.x + (view.w - w) / 2, y: view.y + (view.h - h) / 2, w, h };
      this.apply();
    }

    down(event) {
      if (!this.model || event.button !== 0 || this.pointer) return;
      const part = event.target.closest("[data-placement]");
      this.pointer = { id: event.pointerId, x: event.clientX, y: event.clientY, part, moved: false };
      this.svg.setPointerCapture(event.pointerId);
    }

    move(event) {
      const last = this.pointer;
      if (!last || last.id !== event.pointerId) return;
      if (!last.moved && Math.hypot(event.clientX - last.x, event.clientY - last.y) < 5) return;
      if (this.zoomed) {
        const prior = this.world(last.x, last.y);
        const next = this.world(event.clientX, event.clientY);
        this.view.x += prior.x - next.x;
        this.view.y += prior.y - next.y;
        this.svg.classList.add("is-panning");
        this.apply();
      }
      Object.assign(last, { x: event.clientX, y: event.clientY, moved: true });
    }

    up(event) {
      const previous = this.pointer;
      if (previous?.id !== event.pointerId) return;
      this.pointer = null;
      this.svg.classList.remove("is-panning");
      if (event.type === "pointerup" && !previous.moved && previous.part) {
        this.select(Number(previous.part.dataset.placement));
      }
    }

    snapshot() {
      const svg = element("svg", { viewBox: `0 0 ${this.model.data.L} ${this.model.data.W}` });
      paint(svg, this.model, this.arrangement, { ...this.options, exported: true, selected: null, grid: false });
      return svg;
    }
  }
  window.SparrowViewer = { Viewer, paint, element };
})();
