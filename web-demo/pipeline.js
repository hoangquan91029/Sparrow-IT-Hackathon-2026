"use strict";

(() => {
  const $ = id => document.getElementById(id);
  const { t } = window.SparrowI18n;
  const { element } = window.SparrowViewer;
  const stages = [
    { title: "Input analysis", short: "Measure the original shapes and estimate how many complete sets the fabric could hold.",
      detail: "Sparrow reads the fabric dimensions, polygon vertices, true circles and required quantities. It computes the area of one complete set and the theoretical area bound. Irregular edges and the cutting gap can make that bound unattainable.",
      input: "Fabric dimensions and piece quantities", output: "Set area and candidate block sizes",
      pieces: [[65,50,0],[170,42,12],[261,54,0]], circles: [[363,84,33]], lines: ["M44 143H427","M44 136V150M427 136V150"] },
    { title: "Sparrow block search", short: "Search for compact, feasible arrangements of a few complete sets.",
      detail: "Candidate blocks start from initial placements, then use Guided Local Search and compression to reduce width while resolving overlaps. The recorded scheduler can restart or change the size of a block within its time budget.",
      input: "Candidate sizes and shapes", output: "Feasible compressed blocks",
      pieces: [[112,56,0],[180,58,180],[245,56,0],[315,58,180]], circles: [],
      lines: ["M76 40V136M387 40V136","M55 85H99M365 85H409","M94 79l6 6-6 6M369 79l-6 6 6 6"] },
    { title: "Block combination", short: "Repeat and combine blocks using the pitch between neighboring layouts.",
      detail: "The geometry service compares useful blocks and calculates separation. Compatible blocks can repeat or alternate with 180° rotation to tuck irregular edges together. The best combination depends on the available candidates and leftover length.",
      input: "Validated blocks and compatible orientations", output: "Repeated or mixed layout",
      pieces: [[84,61,0],[150,60,180],[219,61,0],[285,60,180],[355,61,0]], circles: [],
      lines: ["M49 38H416V139H49Z","M182 43V134M317 43V134"] },
    { title: "Tail packing", short: "Try to fit another complete set into the remaining fabric.",
      detail: "The tail phase searches the remaining space while preserving the boundary and cutting gap. It keeps the previous best layout whenever the additional set cannot be completed.",
      input: "Current arrangement and residual space", output: "A valid improvement or the retained layout",
      pieces: [[81,61,0],[147,60,180],[215,61,0],[280,60,180],[350,60,0]], circles: [[392,110,14]],
      lines: ["M45 40H419V135H45Z","M318 46V130"] },
    { title: "Validation and output", short: "Check every complete set and export coordinates in the submission format.",
      detail: "The project checker verifies quantities, rigid transformations, limits of the fabric and the minimum Euclidean gap. Validated coordinates are written as polygons or circle centers. Official competition judging is separate from local checks.",
      input: "All placed pieces and original input", output: "Placements JSON and validation provenance",
      pieces: [[77,62,0],[145,64,180],[211,62,0],[278,64,180]], circles: [],
      lines: ["M45 40H419V137H45Z","M348 88l12 12 26-30"] },
  ];

  function diagram(stage, index) {
    const svg = element("svg", { viewBox: "0 0 466 180", class: "diagram", "aria-hidden": "true" });
    svg.append(element("rect", { width: 466, height: 180, fill: "#fff4e9" }));
    for (let x = 26; x < 466; x += 24) svg.append(element("path", {
      d: `M${x} 0V180`, stroke: "#f4ddc8", "stroke-width": .6
    }));
    for (let y = 18; y < 180; y += 24) svg.append(element("path", {
      d: `M0 ${y}H466`, stroke: "#f4ddc8", "stroke-width": .6
    }));
    stage.lines.forEach((path, j) => svg.append(element("path", { d: path, fill: "none",
      stroke: index === 4 && j === 1 ? "#b94700" : "#9b775f", "stroke-width": index === 4 && j === 1 ? 5 : 1.5,
      "stroke-dasharray": j === 0 && index >= 2 ? "4 5" : "none", "stroke-linecap": "round" })));
    stage.pieces.forEach(([x, y, angle], i) => {
      const transform = `translate(${x} ${y}) rotate(${angle} 25 25)`;
      const fill = (index === 3 && i === stage.pieces.length - 1) ? "#ff6b00" : ["#ec9a6b", "#ffd0a5", "#f6b684"][i % 3];
      svg.append(element("path", { d: "M0 0h42l10 19-18 11-6 19H0l7-24Z", transform,
        fill, stroke: "#8f512f", "stroke-width": 1.4, "stroke-linejoin": "round" }));
    });
    stage.circles.forEach(([x, y, radius]) => svg.append(element("circle", {
      cx: x, cy: y, r: radius, fill: "#ffd2af", stroke: "#8f512f", "stroke-width": 1.4
    })));
    return svg;
  }

  const ring = $("ring");
  const dialog = $("stage-dialog");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const mobile = matchMedia("(max-width: 767px)");
  const fine = matchMedia("(hover: hover) and (pointer: fine)");
  const lowPower = navigator.hardwareConcurrency > 0 && navigator.hardwareConcurrency <= 4;
  const size = stages.length;
  const wrap = value => ((value % size) + size) % size;
  const distance = (from, to) => wrap(to - from + size / 2) - size / 2;
  const clamp = (x, lower, upper) => Math.max(lower, Math.min(upper, x));
  let current = 0;
  let target = 0;
  let velocity = 0;
  let frame = 0;
  let previous;
  let visible = true;
  let startWidth;
  let drag;
  let suppressUntil = 0;
  let playing = false;
  let autoplay;
  let pointer;
  let cursorPosition;
  let wheelUntil = 0;
  let openStage;
  const cards = [];
  const ticks = [];
  const cursor = document.createElement("span");
  cursor.className = "ring-cursor";
  cursor.setAttribute("aria-hidden", "true");
  cursor.hidden = true;
  ring.append(cursor);

  stages.forEach((stage, index) => {
    const card = document.createElement("button");
    card.className = "ring-card";
    card.type = "button";
    const copy = document.createElement("span");
    copy.className = "card-copy";
    const heading = document.createElement("strong");
    const text = document.createElement("span");
    copy.append(heading, text);
    card.append(diagram(stage, index), copy);
    card.addEventListener("click", () => {
      if (performance.now() < suppressUntil) return;
      if (wrap(Math.round(target)) === index) open(index, card);
      else go(index);
    });
    ring.insertBefore(card, cursor);
    cards.push(card);

    const tick = document.createElement("button");
    tick.type = "button";
    tick.textContent = `0${index + 1}`;
    tick.addEventListener("click", () => go(index));
    $("ring-ticks").append(tick);
    ticks.push(tick);
  });

  function translateCards() {
    stages.forEach((stage, index) => {
      const title = t(stage.title);
      cards[index].setAttribute("aria-label", t("{index} of {total} · {title}", { index: index + 1, total: size, title }));
      cards[index].querySelector(".card-copy strong").textContent = title;
      cards[index].querySelector(".card-copy > span").textContent = t(stage.short);
      ticks[index].setAttribute("aria-label", title);
    });
  }

  function paint() {
    const width = ring.clientWidth;
    const radius = width * (mobile.matches ? .48 : .43);
    const perspective = width * 1.65;
    const active = wrap(Math.round(target));
    cards.forEach((card, index) => {
      const offset = distance(current, index);
      const angle = offset * Math.PI * .32;
      const depth = radius * (1 - Math.cos(angle));
      const scale = perspective / (perspective + depth) * (1 + .04 * Math.max(0, 1 - Math.abs(offset)));
      const x = width / 2 + radius * Math.sin(angle) * scale;
      card.style.transform = `translate3d(${x}px,0,0) translate(-50%,-50%) scale(${scale})`;
      card.style.opacity = clamp((Math.cos(angle) + .38) / .65, 0, 1);
      card.style.zIndex = Math.round(scale * 1000);
      card.style.filter = mobile.matches || reduce.matches || lowPower ? "none"
        : `blur(${Math.min(4, Math.abs(offset) * 1.25)}px)`;
      card.tabIndex = index === active ? 0 : -1;
      card.style.pointerEvents = Math.abs(offset) > 1.7 ? "none" : "auto";
      if (index === active) card.removeAttribute("aria-hidden");
      else card.setAttribute("aria-hidden", "true");
    });
    if (!pointer || !fine.matches || reduce.matches || drag || dialog.open) { cursor.hidden = true; return false; }
    cursor.hidden = false;
    cursorPosition ||= { x: pointer.x, y: pointer.y };
    cursorPosition.x += (pointer.x - cursorPosition.x) * .18;
    cursorPosition.y += (pointer.y - cursorPosition.y) * .18;
    cursor.dataset.small = pointer.over != null && pointer.over !== active;
    cursor.textContent = cursor.dataset.small === "true" ? "" : t(pointer.over === active ? "VIEW" : "DRAG");
    cursor.style.transform = `translate3d(${cursorPosition.x}px,${cursorPosition.y}px,0) translate(-50%,-50%)`;
    return Math.hypot(pointer.x - cursorPosition.x, pointer.y - cursorPosition.y) > .35;
  }

  function animate(now) {
    frame = 0;
    if (!visible || document.hidden || dialog.open) { previous = undefined; return; }
    const dt = previous == null ? 1 / 60 : Math.min(.034, (now - previous) / 1000);
    previous = now;
    if (!drag) {
      const step = dt / 3;
      for (let i = 0; i < 3; i++) {
        velocity += (-95 * (current - target) - 2 * Math.sqrt(95) * velocity) * step;
        current += velocity * step;
      }
    }
    const moving = !drag && (Math.abs(target - current) > .0005 || Math.abs(velocity) > .0005);
    if (!moving && !drag) { current = target; velocity = 0; }
    if (paint() || moving) wake();
    else previous = undefined;
  }

  function wake() {
    if (!frame && visible && !document.hidden) frame = requestAnimationFrame(animate);
  }

  function autoPlan() {
    clearTimeout(autoplay);
    if (playing && visible && !document.hidden && !drag && !dialog.open && !pointer && !ring.contains(document.activeElement)) {
      autoplay = setTimeout(() => go(wrap(target + 1)), 5000);
    }
  }

  function announce(active) {
    $("ring-announcement").textContent = t("Stage {index} of {total}: {title}", {
      index: active + 1, total: size, title: t(stages[active].title)
    });
  }

  function go(index) {
    target = Math.round(target + distance(target, index));
    const active = wrap(target);
    ticks.forEach((tick, i) => tick.setAttribute("aria-current", String(i === active)));
    announce(active);
    if (reduce.matches) { current = target; velocity = 0; paint(); }
    else wake();
    autoPlan();
  }

  function translateDialog(index) {
    const stage = stages[index];
    $("stage-label").textContent = t("Stage {index}", { index: `0${index + 1}` });
    $("stage-title").textContent = t(stage.title);
    $("stage-description").textContent = t(stage.detail);
    $("stage-io").replaceChildren(...[["Input", stage.input], ["Output", stage.output]].map(([name, value]) => {
      const item = document.createElement("div");
      const label = document.createElement("dt");
      const text = document.createElement("dd");
      label.textContent = t(name);
      text.textContent = t(value);
      item.append(label, text);
      return item;
    }));
  }

  class StageMotion extends window.DialogMotion {
    constructor() {
      super(dialog, dialog.querySelector(".dialog-inner"), $("stage-close"));
      this.focusTarget = this.closeButton;
      // Keep the dimming, avoid re-filtering the entire carousel on every frame.
      this.blur = 0;
      this.fading = [
        [this.closeButton, .48, .78], [$("stage-label"), .36, .60],
        [$("stage-title"), .38, .66], [$("stage-description"), .48, .78],
        [$("stage-io"), .60, .91],
      ];
    }

    prepare(card) {
      // Carry one continuous SVG across both layouts. Only the copy crossfades.
      this.art = card.querySelector("svg").cloneNode(true);
      this.summary = document.createElement("div");
      this.summary.className = "stage-summary";
      this.summary.append(card.querySelector(".card-copy").cloneNode(true));
      this.shell.replaceChildren(this.art, this.summary);
    }

    measure() {
      const card = this.trigger;
      if (!card.isConnected) return;
      const scale = new DOMMatrix(getComputedStyle(card).transform).a;
      const svg = card.querySelector("svg").getBoundingClientRect();
      this.summary.style.width = `${svg.width / scale}px`;
      this.summary.style.transform = `scale(${scale})`;
      this.startHeight = svg.height;
      this.endHeight = $("stage-diagram").getBoundingClientRect().height;
      this.scroll = dialog.scrollTop;
      if (!this.shell.isConnected) {
        this.gutter = dialog.offsetWidth - dialog.clientWidth - 2;
        dialog.style.setProperty("--stage-gutter", `${this.gutter}px`);
      }
    }

    prepareLayer() {
      this.measure();
    }

    drawSource(p) {
      const height = this.startHeight + (this.endHeight - this.startHeight) * p;
      this.art.style.width = `calc(100% - ${this.gutter * p}px)`;
      this.art.style.height = `${height}px`;
      this.art.style.backgroundColor = `rgb(255 ${248 - 6*p} ${241 - 11*p})`;
      this.art.style.transform = `translateY(${-this.scroll * p}px)`;
      const blend = clamp((p - .10) / .32, 0, 1);
      this.summary.style.opacity = 1 - blend * blend * (3 - 2 * blend);
    }
  }

  const stageMotion = new StageMotion();
  function open(index, card) {
    openStage = index;
    $("stage-diagram").replaceChildren(diagram(stages[index], index));
    translateDialog(index);
    cursor.hidden = true;
    stageMotion.open(card);
    autoPlan();
  }

  dialog.addEventListener("close", () => { autoPlan(); wake(); });
  $("ring-prev").addEventListener("click", () => go(wrap(target - 1)));
  $("ring-next").addEventListener("click", () => go(wrap(target + 1)));
  $("ring-auto").addEventListener("click", () => {
    playing = !playing;
    $("ring-auto").textContent = t(playing ? "Pause" : "Play");
    $("ring-auto").setAttribute("aria-pressed", String(playing));
    autoPlan();
  });
  ring.addEventListener("keydown", event => {
    if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    const focusedCard = cards.includes(event.target);
    go(wrap(target + (event.key === "ArrowLeft" ? -1 : 1)));
    if (focusedCard) cards[wrap(target)].focus();
  });
  ring.addEventListener("focusin", autoPlan);
  ring.addEventListener("focusout", () => setTimeout(autoPlan, 0));
  ring.addEventListener("pointerdown", event => {
    if (event.button !== 0) return;
    drag = { id: event.pointerId, x: event.clientX, y: event.clientY, start: current,
      target, captured: false, lastX: event.clientX, lastTime: performance.now(), speed: 0 };
    startWidth = ring.clientWidth;
    autoPlan();
  });
  ring.addEventListener("pointermove", event => {
    if (fine.matches && event.pointerType !== "touch") {
      const rect = ring.getBoundingClientRect();
      const over = cards.indexOf(event.target.closest(".ring-card"));
      pointer = { x: event.clientX - rect.left, y: event.clientY - rect.top, over: over < 0 ? null : over };
    }
    if (drag?.id === event.pointerId) {
      const dx = event.clientX - drag.x;
      if (!drag.captured && Math.abs(dx) > 8 && Math.abs(dx) > Math.abs(event.clientY - drag.y)) {
        ring.setPointerCapture(event.pointerId);
        drag.captured = true;
      }
      if (drag.captured) {
        const rate = Math.max(100, startWidth * .37);
        const now = performance.now();
        drag.speed = (event.clientX - drag.lastX) / Math.max(8, now - drag.lastTime);
        drag.lastX = event.clientX;
        drag.lastTime = now;
        current = drag.start - dx / rate;
      }
    }
    autoPlan();
    if (reduce.matches) paint(); else wake();
  });
  function release(event) {
    if (drag?.id !== event.pointerId) return;
    const { captured, x, target: origin, speed, lastTime } = drag;
    drag = undefined;
    if (captured) {
      suppressUntil = performance.now() + 300;
      const dx = event.clientX - x;
      const limit = mobile.matches || event.pointerType === "touch" ? 1 : 2;
      const fling = performance.now() - lastTime < 100 && limit === 2 ? clamp(speed * 135, -170, 170) : 0;
      const movement = Math.round(-(dx + fling) / (Math.max(100, startWidth * .28)));
      const steps = clamp(movement || (Math.abs(dx) > 28 ? -Math.sign(dx) : 0), -limit, limit);
      go(wrap(origin + steps));
    } else { autoPlan(); wake(); }
  }
  window.addEventListener("pointerup", release);
  window.addEventListener("pointercancel", release);
  ring.addEventListener("pointerleave", () => {
    pointer = undefined; cursorPosition = undefined; cursor.hidden = true; autoPlan();
  });
  ring.addEventListener("wheel", event => {
    if (Math.abs(event.deltaX) < 15 || Math.abs(event.deltaX) <= Math.abs(event.deltaY)) return;
    event.preventDefault();
    if (performance.now() < wheelUntil) return;
    wheelUntil = performance.now() + 500;
    go(wrap(target + Math.sign(event.deltaX)));
  }, { passive: false });
  new ResizeObserver(() => paint()).observe(ring);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    autoPlan();
    if (visible && !reduce.matches) wake();
  }).observe(ring);
  const reveal = new IntersectionObserver((entries, observer) => entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    if (!reduce.matches) entry.target.animate([{ opacity: .55, transform: "translateY(10px)" },
      { opacity: 1, transform: "none" }], { duration: 650, easing: "cubic-bezier(.16,1,.3,1)" });
    observer.unobserve(entry.target);
  }), { threshold: .1 });
  document.querySelectorAll(".section-heading").forEach(heading => reveal.observe(heading));
  $("ring-auto").disabled = reduce.matches;
  reduce.addEventListener("change", () => {
    $("ring-auto").disabled = reduce.matches;
    if (reduce.matches) {
      playing = false; $("ring-auto").textContent = t("Play"); $("ring-auto").setAttribute("aria-pressed", "false");
      current = target; velocity = 0;
      if (frame) { cancelAnimationFrame(frame); frame = 0; }
      cursor.hidden = true;
      paint();
    }
    autoPlan();
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && frame) { cancelAnimationFrame(frame); frame = 0; previous = undefined; }
    if (!document.hidden && !reduce.matches) wake();
    autoPlan();
  });
  document.addEventListener("sparrow:language", () => {
    translateCards();
    announce(wrap(target));
    $("ring-auto").textContent = t(playing ? "Pause" : "Play");
    if (dialog.open) translateDialog(openStage);
    paint();
  });
  translateCards();
  go(0);
  paint();
})();
