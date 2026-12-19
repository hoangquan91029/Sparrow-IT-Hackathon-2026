"use strict";

(() => {
  const openSpring = { mass: 1, stiffness: 180, damping: 27 };
  const closeSpring = { mass: 1, stiffness: 230, damping: 30 };
  const positionTolerance = .0001;
  const velocityTolerance = .001;
  const clamp = (value, low = 0, high = 1) => Math.min(high, Math.max(low, value));
  const lerp = (a, b, p) => a + (b - a) * p;

  function smoothstep(start, end, value) {
    const p = clamp((value - start) / (end - start));
    return p * p * (3 - 2 * p);
  }

  function spring(state, target, h, { mass, stiffness, damping }) {
    const force = -stiffness * (state.position - target) - damping * state.velocity;
    state.velocity += force / mass * h;
    state.position += state.velocity * h;
  }

  const motionKeys = ["cx", "cy", "width", "height"];
  const number = text => Number.parseFloat(text) || 0;
  function bounds(node) {
    const { left, top, width, height } = node.getBoundingClientRect();
    return { cx: left + width / 2, cy: top + height / 2, width, height };
  }

  function color(value) {
    const numbers = value.match(/[\d.]+/g)?.map(Number) || [];
    return numbers.length >= 3 ? [numbers[0], numbers[1], numbers[2], numbers[3] ?? 1] : [0, 0, 0, 0];
  }

  function mixColor(from, to, p) {
    const [r, g, b, a] = from.map((channel, i) => lerp(channel, to[i], p));
    return `rgba(${r}, ${g}, ${b}, ${a})`;
  }

  function shadow(value) {
    const ink = value.match(/rgba?\([^)]+\)/)?.[0] || "transparent";
    const dimensions = value.replace(ink, "").match(/-?[\d.]+px/g)?.map(number) || [];
    return { dimensions: [0, 1, 2, 3].map(i => dimensions[i] || 0), ink: color(ink) };
  }

  function surface(node) {
    const style = getComputedStyle(node);
    return {
      ...bounds(node), radius: number(style.borderTopLeftRadius),
      fill: color(style.backgroundColor), edge: color(style.borderTopColor), shadow: shadow(style.boxShadow),
    };
  }

  function inside(rect, x, y) {
    return Math.abs(x - rect.cx) <= rect.width / 2 && Math.abs(y - rect.cy) <= rect.height / 2;
  }

  class DialogMotion {
    constructor(dialog, content, closeButton) {
      this.content = content;
      this.closeButton = closeButton;
      this.dialog = dialog;
      this.shell = document.createElement("div");
      this.shell.className = "dialog-morph-shell";
      this.shell.setAttribute("aria-hidden", "true");
      this.reduced = matchMedia("(prefers-reduced-motion: reduce)");
      this.blur = !navigator.hardwareConcurrency || navigator.hardwareConcurrency > 4 ? 3 : 0;
      this.state = { position: 0, velocity: 0 };
      this.offsets = motionKeys.map(() => ({ position: 0, velocity: 0 }));
      this.target = 0;
      this.frame = 0;
      this.previous = undefined;
      this.rows = [];
      this.tick = timestamp => this.update(timestamp);
      this.resize = new ResizeObserver(() => this.remeasure());
      window.addEventListener("resize", () => this.remeasure());
      window.addEventListener("scroll", () => {
        if (this.frame && !this.target) this.settle();
      }, { passive: true });
      dialog.addEventListener("cancel", event => {
        event.preventDefault();
        this.close();
      });
      dialog.addEventListener("keydown", event => {
        if (event.key !== "Escape") return;
        event.preventDefault();
        this.close();
      });
      this.closeButton.addEventListener("click", () => this.close());
      dialog.addEventListener("click", event => {
        if (event.target !== dialog) return;
        if (this.frame && this.target === 0 && this.trigger?.isConnected &&
            inside(this.from, event.clientX, event.clientY)) {
          this.needsFocus = true;
          this.target = 1;
        } else if (!this.frame || !inside(this.drawn, event.clientX, event.clientY)) {
          this.close();
        }
      });
      this.reduced.addEventListener("change", () => {
        if (!dialog.open) return;
        dialog.style.setProperty("--dialog-max-blur", this.reduced.matches ? "0px" : `${this.blur}px`);
        if (this.frame && this.reduced.matches) this.settle();
      });
    }

    open(trigger) {
      if (this.dialog.open) {
        this.target = 1;
        if (!this.reduced.matches) this.wake();
        return;
      }
      this.trigger = trigger;
      this.from = surface(trigger);
      this.fallback = false;
      this.target = 1;
      this.needsFocus = true;
      this.dialog.classList.add("dialog-spring");
      this.dialog.style.setProperty("--dialog-max-blur", this.reduced.matches ? "0px" : `${this.blur}px`);
      this.prepare(trigger);
      this.dialog.showModal();
      this.to = surface(this.dialog);
      this.contentBox = bounds(this.content);
      this.resize.observe(this.dialog);
      if (this.reduced.matches) return this.settle();
      this.beginLayer();
      this.draw();
      this.wake();
    }

    close() {
      if (!this.dialog.open || this.target === 0) return;
      this.target = 0;
      if (this.reduced.matches) {
        this.settle();
        return;
      }
      this.remeasure();
      this.beginLayer();
      this.draw();
      this.wake();
    }

    beginLayer() {
      if (!this.target || this.state.position < 1) this.lock?.(true);
      if (this.shell.isConnected) return;
      this.prepareLayer();
      this.trigger?.classList.add("dialog-morph-source");
      this.dialog.dataset.dialogMorph = "";
      this.dialog.prepend(this.shell);
    }

    remeasure() {
      if (!this.dialog.open || !this.to || this.reduced.matches) return;
      const old = this.rectangle();
      const next = bounds(this.dialog);
      this.measure?.();
      this.contentBox = bounds(this.content);
      this.contentBox.cx -= this.dx || 0;
      this.contentBox.cy -= this.dy || 0;
      const rect = this.trigger?.isConnected && this.trigger.getClientRects().length
        ? this.trigger.getBoundingClientRect() : null;
      const visible = rect && rect.bottom > 0 && rect.top < innerHeight && rect.right > 0 && rect.left < innerWidth;
      if (visible) {
        // Keep the opening press geometry until its effect is out of view.
        if (this.target === 0) Object.assign(this.from, surface(this.trigger));
        else if (this.state.position > .28) Object.assign(this.from, bounds(this.trigger));
      } else {
        const center = { cx: next.cx, cy: next.cy, width: next.width * .88, height: next.height * .88 };
        this.fallback = true;
        this.from = { ...this.to, ...center };
      }
      const changed = motionKeys.some(key => Math.abs(this.to[key] - next[key]) > .01);
      Object.assign(this.to, next);
      const current = this.rectangle();
      motionKeys.forEach((key, i) => { this.offsets[i].position += old[key] - current[key]; });
      if (changed || this.frame) {
        this.beginLayer();
        this.draw();
        this.wake();
      }
    }

    rectangle() {
      const { from, to } = this;
      const p = clamp(this.state.position);
      const progress = [p, p, 1 - (1 - p) ** 1.12, p ** 1.08];
      return Object.fromEntries(motionKeys.map((key, i) => [
        key, lerp(from[key], to[key], progress[i]) + this.offsets[i].position
      ]));
    }

    draw() {
      const p = clamp(this.state.position);
      const rect = this.drawn = this.rectangle();
      const { cx, cy, width, height } = rect;
      const left = cx - width / 2;
      const top = cy - height / 2;
      const radius = lerp(this.from.radius, this.to.radius, smoothstep(0, 1, p));
      const box = this.shell.style;
      box.transform = `translate3d(${left}px, ${top}px, 0)`;
      box.width = `${width}px`;
      box.height = `${height}px`;
      box.borderRadius = `${radius}px`;
      box.backgroundColor = mixColor(this.from.fill, this.to.fill, p);
      box.borderColor = mixColor(this.from.edge, this.to.edge, p);
      const dims = this.from.shadow.dimensions.map((value, i) => `${lerp(value, this.to.shadow.dimensions[i], p)}px`);
      const ink = mixColor(this.from.shadow.ink, this.to.shadow.ink, p);
      box.boxShadow = `${dims.join(" ")} ${ink}, 0 12px 28px rgba(49, 33, 19, ${.14 * Math.sin(Math.PI * p)})`;
      box.opacity = this.fallback ? smoothstep(0, .75, p) : 1;
      this.drawSource(p);

      const inner = this.contentBox;
      // Keep text at its natural size and carry it with the moving surface.
      this.dx = left - (this.to.cx - this.to.width / 2);
      this.dy = top - (this.to.cy - this.to.height / 2);
      this.content.style.transform = `translate3d(${this.dx}px, ${this.dy}px, 0)`;
      const inset = [
        Math.max(0, top - (inner.cy + this.dy - inner.height / 2)),
        Math.max(0, inner.cx + this.dx + inner.width / 2 - left - width),
        Math.max(0, inner.cy + this.dy + inner.height / 2 - top - height),
        Math.max(0, left - (inner.cx + this.dx - inner.width / 2)),
      ];
      this.content.style.clipPath = `inset(${inset.map(value => `${value}px`).join(" ")} round ${radius}px)`;
      for (const [node, start, end] of this.fading) {
        const opacity = smoothstep(start, end, p);
        node.style.opacity = opacity;
        const x = node === this.closeButton ? width - this.to.width : 0;
        node.style.transform = `translate3d(${x}px, ${12 * (1 - opacity)}px, 0)`;
      }
      this.rows.forEach((row, i) => {
        const reveal = smoothstep(.68 + i * .023, .89 + i * .025, p);
        row.style.opacity = reveal;
        row.style.transform = `translateY(${7 * (1 - reveal)}px)`;
      });
      const depth = smoothstep(.05, .85, p);
      this.dialog.style.setProperty("--dialog-shade", String(depth * 128 / 255));
      this.dialog.style.setProperty("--dialog-blur", `${depth * this.blur}px`);
      this.closeButton.inert = p < .56;
    }

    wake() {
      if (!this.frame) this.frame = requestAnimationFrame(this.tick);
    }

    update(timestamp) {
      this.frame = 0;
      const dt = this.previous == null ? 0 : clamp((timestamp - this.previous) / 1000, 0, .033);
      this.previous = timestamp;
      for (let step = 0; step < 4; step++) {
        spring(this.state, this.target, dt / 4, this.target ? openSpring : closeSpring);
        this.offsets.forEach(offset => spring(offset, 0, dt / 4, openSpring));
      }
      const travel = Math.max(1, Math.abs(this.from.cx - this.to.cx) + Math.abs(this.from.width - this.to.width),
        Math.abs(this.from.cy - this.to.cy) + Math.abs(this.from.height - this.to.height));
      const settled = Math.abs(this.state.position - this.target) < Math.min(positionTolerance, .04 / travel) &&
        Math.abs(this.state.velocity) < velocityTolerance &&
        this.offsets.every(offset => Math.abs(offset.position) < .035 && Math.abs(offset.velocity) < .25);
      if (settled) this.settle();
      else {
        this.draw();
        this.wake();
      }
    }

    settle() {
      if (this.frame) cancelAnimationFrame(this.frame);
      this.frame = 0;
      this.previous = undefined;
      this.state = { position: this.target, velocity: 0 };
      this.offsets.forEach(offset => { offset.position = offset.velocity = 0; });
      delete this.dialog.dataset.dialogMorph;
      this.shell.remove();
      this.dx = this.dy = 0;
      this.content.style.transform = this.content.style.clipPath = "";
      [...this.fading.map(([node]) => node), ...this.rows].forEach(node => {
        node.style.opacity = node.style.transform = "";
      });
      this.lock?.(false);
      this.closeButton.inert = false;
      for (const name of ["--dialog-shade", "--dialog-blur"]) this.dialog.style.removeProperty(name);
      if (this.target === 1) {
        if (this.needsFocus) this.focusTarget.focus({ preventScroll: true });
        this.needsFocus = false;
      } else {
        this.resize.disconnect();
        this.children?.disconnect();
        this.trigger?.classList.remove("dialog-morph-source");
        this.dialog.close();
        this.trigger?.focus({ preventScroll: true });
      }
    }
  }

  class SamplePickerMotion extends DialogMotion {
    constructor(dialog) {
      super(dialog, dialog.querySelector(".sample-dialog-inner"), dialog.querySelector("#sample-close"));
      this.search = dialog.querySelector("#sample-search");
      this.list = dialog.querySelector("#sample-list");
      this.count = dialog.querySelector("#sample-count");
      this.title = dialog.querySelector("#sample-title");
      this.searchLabel = dialog.querySelector('label[for="sample-search"]');
      this.label = document.createElement("span");
      this.label.className = "sample-morph-label";
      this.shell.append(this.label);
      this.fading = [
        [this.title, .52, .80], [this.closeButton, .52, .82],
        [this.searchLabel, .60, .88], [this.search, .60, .88],
        [this.count, .66, .92], [this.list, .68, .95],
      ];
      this.children = new MutationObserver(() => {
        if (this.frame) this.rows = Array.prototype.slice.call(this.list.children, 0, 5);
      });
      this.focusTarget = this.search;
    }

    lock(inert) {
      this.search.inert = this.list.inert = inert;
    }

    prepare(trigger) {
      const style = getComputedStyle(trigger);
      this.label.textContent = trigger.textContent.trim();
      this.label.style.font = style.font;
      this.label.style.letterSpacing = style.letterSpacing;
      this.label.style.color = style.color;
      this.label.style.transform = style.transform === "none" ? "" : `scale(${new DOMMatrix(style.transform).a})`;
      this.lock(true);
      this.children.observe(this.list, { childList: true });
    }

    prepareLayer() {
      this.rows = Array.prototype.slice.call(this.list.children, 0, 5);
    }

    drawSource(p) {
      this.label.style.opacity = this.fallback ? 0 : 1 - smoothstep(.10, .30, p);
    }
  }

  window.DialogMotion = DialogMotion;
  window.SamplePickerMotion = SamplePickerMotion;
})();
