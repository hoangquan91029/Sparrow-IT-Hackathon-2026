"use strict";

(() => {
  const S = window.Sparrow;
  const V = window.SparrowViewer;
  const { t, error } = window.SparrowI18n;
  const $ = id => document.getElementById(id);
  const picker = $("sample-dialog");
  const pickerMotion = new window.SamplePickerMotion(picker);
  const viewer = new V.Viewer($("fabric"), selectPiece);
  const errors = {
    busy: "An FT run is already in progress.",
    "invalid-sample": "This sample is unavailable.",
    "invalid-request": "The live request was rejected.",
    "not-found": "This sample is unavailable.",
    "solver-failed": "The FT run failed.",
    timeout: "The FT run exceeded its time budget.",
    "invalid-output": "The FT result could not be verified.",
  };

  let sample;
  let model;
  let result;
  let arrangement;
  let selectedSet;
  let selectedPiece;
  let mode = "Ready";
  let notice = { key: "Select a sample to start a live run." };
  let running = false;
  let loading = false;
  let elapsed = 0;
  let pollTimer;
  let source;
  let filenames;
  let pickerVersion = 0;

  const renderMode = () => {
    $("mode").textContent = t(mode);
    $("hero-status").textContent = t(running ? "Running" : result ? "Live FT result" : "Ready for a live run");
    $("start-run").disabled = !model || running || loading;
    document.querySelectorAll("[data-source]").forEach(button => { button.disabled = running || location.protocol === "file:"; });
    $("run-timer").hidden = !running;
    $("clock").textContent = `${S.format(Math.floor(elapsed), 0)} s`;
  };

  function showMessage() {
    const { key, failure, detail } = notice;
    const text = key instanceof Error ? (key.translation ? t(...key.translation) : key.message) : t(key);
    $("message").textContent = detail ? `${text} ${detail}` : text;
    $("message").dataset.error = Boolean(failure);
  }

  function message(key, failure = false, detail) {
    notice = { key, failure, detail };
    showMessage();
  }

  function entries(node, rows) {
    node.replaceChildren(...rows.map(([label, value]) => {
      const item = document.createElement("div");
      const dt = document.createElement("dt");
      const dd = document.createElement("dd");
      dt.textContent = t(label);
      dd.textContent = value;
      item.append(dt, dd);
      return item;
    }));
  }

  async function api(path, options) {
    if (location.protocol === "file:") throw error("Launch Sparrow with python3 main_web.py to run FT.");
    let response;
    try {
      response = await fetch(path, { signal: AbortSignal.timeout(8000), ...options });
    } catch {
      throw error("Could not connect to the Sparrow server.");
    }
    const payload = await response.json();
    if (!response.ok) throw error(errors[payload.code] || "The live request failed.");
    return payload;
  }

  function renderConfiguration() {
    $("chosen-file").textContent = sample ? `data/${sample.group}/${sample.name}` : t("No sample selected");
    $("case-label").textContent = sample?.name || t("FABRIC VIEW");
    $("layout-title").textContent = t("Fabric layout");
    entries($("config"), [
      ["Strategy", t("FT · K1–K3")],
      ["Fabric", model ? `${S.format(model.data.L)} × ${S.format(model.data.W)} mm` : "—"],
      ["Cutting gap rule", "1 mm"],
      ["Required pieces / set", model ? S.format([...model.shapes.values()].reduce((n, p) => n + p.quantity, 0), 0) : "—"],
      ["Seed / workers", "2026 / 3"],
      ["Soft / hard", "115 / 120 s"],
    ]);
  }

  function renderHero() {
    const heroModel = result ? model : { data: { L: 6000, W: 1500 }, shapes: new Map() };
    $("hero-fabric").setAttribute("viewBox", `0 0 ${heroModel.data.L} ${heroModel.data.W}`);
    V.paint($("hero-fabric"), heroModel, result ? arrangement : null, { hero: true });
    $("hero-length").textContent = `← ${S.format(heroModel.data.L)} MM →`;
    $("hero-width").textContent = t("{width} mm wide", { width: S.format(heroModel.data.W) });
    const metrics = result ? S.metrics(model, arrangement, { local: true }) : {};
    entries($("hero-metrics"), [["Complete sets", metrics.count ?? "—"], ["Fabric used", S.percent(metrics.utilization)],
      ["Waste area", S.squareMeters(metrics.waste)]]);
  }

  function renderMetrics() {
    const metrics = model ? S.metrics(model, arrangement, { local: Boolean(result) }) : {};
    const rows = [["Complete sets", metrics.count ?? "—"], ["Fabric utilization", S.percent(metrics.utilization)],
      ["Waste area", S.squareMeters(metrics.waste)], ["Theoretical area bound", metrics.upper ?? "—"],
      ["Gap to area bound", metrics.gap ?? "—"], ["Elapsed runtime", S.seconds(result?.metrics.seconds)],
      ["Validation", result ? t("Locally checked") : "—"]];
    entries($("metrics"), rows);
    const validation = $("metrics").lastElementChild;
    validation.className = "validation";
    if (result) validation.dataset.state = "local";
    $("output-path").textContent = result ? t("Output file: {path}", { path: result.path }) : "";
    for (const id of ["save-json", "save-svg", "save-png"]) $(id).disabled = !arrangement;
  }

  function renderBlocks() {
    $("block-results").hidden = !result;
    $("blocks").replaceChildren(...(result?.blocks || []).map(block => {
      const card = document.createElement("article");
      const selected = block.k === result.metrics.selected_k;
      card.className = `block-card${selected ? " is-selected" : ""}`;
      const head = document.createElement("div");
      head.className = "block-head";
      const heading = document.createElement("h4");
      heading.textContent = `K${block.k}`;
      head.append(heading);
      if (selected) {
        const badge = document.createElement("span");
        badge.className = "mode-label";
        badge.textContent = t("Selected by FT");
        head.append(badge);
      }
      card.append(head);
      if (block.error || !block.layout) {
        const note = document.createElement("p");
        note.className = "fine";
        note.textContent = t("No feasible block was returned.");
        if (block.error) note.title = block.error;
        card.append(note);
        return card;
      }
      const svg = V.element("svg", {
        viewBox: `0 0 ${block.length} ${block.height}`, role: "img",
        "aria-label": t("Block K{count} with {count} complete sets", { count: block.k }),
      });
      V.paint(svg, { ...model, data: { L: block.length, W: block.height } }, block.layout, { block: true, exported: true });
      card.append(svg);
      const stats = document.createElement("dl");
      stats.className = "config";
      entries(stats, [["Length × height", `${S.format(block.length)} × ${S.format(block.height)} mm`],
        ["Length / set", `${S.format(block.lengthPerSet)} mm`]]);
      card.append(stats);
      return card;
    }));
  }

  function selectPiece(index) {
    const placement = index == null ? null : arrangement?.placements[index];
    selectedPiece = placement ? index : null;
    if (placement) selectedSet = placement.set_id;
    renderSelection();
  }

  function renderSelection() {
    const items = arrangement?.placements || [];
    const counts = new Map();
    for (const item of items) counts.set(item.set_id, (counts.get(item.set_id) || 0) + 1);
    $("set-select").replaceChildren(new Option(t("All complete sets"), ""),
      ...[...counts.keys()].map(id => new Option(t("Set {id}", { id }), id)));
    $("set-select").value = selectedSet ?? "";
    $("set-select").disabled = !items.length;
    const filtered = items.flatMap((piece, index) => selectedSet == null || piece.set_id === selectedSet
      ? [new Option(t("Set {id} · {piece}", { id: piece.set_id, piece: piece.piece_id }), index)] : []);
    $("piece-select").replaceChildren(new Option(t("Choose a placement"), ""), ...filtered);
    $("piece-select").value = selectedPiece ?? "";
    $("piece-select").disabled = !filtered.length;
    entries($("set-details"), selectedSet == null ? []
      : [["Set ID", selectedSet], ["Pieces in set", counts.get(selectedSet)]]);
    const placement = selectedPiece == null ? null : items[selectedPiece];
    entries($("piece-details"), placement ? [
      ["Piece ID", placement.piece_id], ["Original area", `${S.format(model.shapes.get(placement.piece_id).area)} mm²`],
      ...(placement.center ? [["Center", `${placement.center.map(value => S.format(value)).join("; ")} mm`]]
        : [["Vertices", placement.vertices.length]]),
    ] : []);
    if (placement) $("piece-details").closest("details").open = true;
    if (model) viewer.show(model, arrangement, { grid: true, selected: selectedSet });
  }

  function renderResults() {
    renderMode();
    renderConfiguration();
    renderHero();
    renderMetrics();
    renderBlocks();
    renderSelection();
  }

  function renderSamples() {
    $("sample-title").textContent = t(source === "input" ? "Choose an input sample" : "Choose a training sample");
    if (!filenames) {
      $("sample-count").textContent = t("Loading sample list…");
      $("sample-list").replaceChildren();
      return;
    }
    const keyword = $("sample-search").value.trim().toLowerCase();
    const matching = filenames.filter(name => name.toLowerCase().includes(keyword));
    $("sample-count").textContent = matching.length
      ? t("{count} files", { count: S.format(matching.length, 0) }) : t("No matching files.");
    $("sample-list").replaceChildren(...matching.map(name => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.name = name;
      button.textContent = name;
      item.append(button);
      return item;
    }));
  }

  async function openPicker(group, button) {
    const version = ++pickerVersion;
    source = group;
    picker.dataset.samplePending = group;
    filenames = null;
    $("sample-search").value = "";
    renderSamples();
    pickerMotion.open(button);
    try {
      const names = await api(`/api/samples?group=${group}`);
      if (version !== pickerVersion) return;
      filenames = names;
      renderSamples();
    } catch (failure) {
      if (version === pickerVersion) $("sample-count").textContent = failure.message;
    } finally {
      if (version === pickerVersion) delete picker.dataset.samplePending;
    }
  }

  async function selectSample(group, name) {
    loading = true;
    renderMode();
    try {
      const data = await api(`/api/input?${new URLSearchParams({ group, name })}`);
      model = S.input(data.input);
      sample = { group, name };
      arrangement = result = selectedSet = selectedPiece = null;
      mode = "Ready";
      message("Sample loaded. Start FT when ready.");
    } catch (failure) {
      message(failure, true);
    } finally {
      loading = false;
      renderResults();
    }
  }

  function showCompleted(status) {
    const finished = status.result;
    const input = S.input(finished.input);
    const layout = S.layout(finished.output, input);
    model = input;
    sample = status.selection;
    arrangement = layout;
    result = finished;
    selectedSet = selectedPiece = null;
    mode = "Completed";
    message("FT finished. The output file contains this run’s checked layout.");
    renderResults();
  }

  async function poll() {
    clearTimeout(pollTimer);
    try {
      const status = await api("/api/status");
      if (status.state === "running") {
        if (!sample) sample = status.selection;
        running = true;
        mode = "Running";
        elapsed = status.elapsed;
        renderConfiguration();
        renderMode();
        pollTimer = setTimeout(poll, 700);
        return;
      }
      running = false;
      if (status.state === "done") showCompleted(status);
      else if (status.state === "error") {
        mode = "Run failed";
        message(errors[status.code] || "The live request failed.", true, status.detail);
      }
    } catch (failure) {
      running = false;
      mode = "Ready";
      message(failure, true);
    }
    renderMode();
  }

  async function start() {
    if (!model || !sample || running || loading) return;
    running = true;
    elapsed = 0;
    mode = "Running";
    result = arrangement = selectedSet = selectedPiece = null;
    message("FT is running. The timer tracks this live run.");
    renderResults();
    try {
      await api("/api/run", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(sample),
      });
      poll();
    } catch (failure) {
      running = false;
      mode = "Ready";
      message(failure, true);
      renderMode();
    }
  }

  document.querySelectorAll("[data-source]").forEach(button => button.addEventListener("click", () => {
    openPicker(button.dataset.source, button);
  }));
  picker.addEventListener("close", () => {
    if (picker.open) return; // A queued close event can arrive after reopening.
    pickerVersion++;
    delete picker.dataset.samplePending;
  });
  $("sample-search").addEventListener("input", renderSamples);
  $("sample-list").addEventListener("click", event => {
    const button = event.target.closest("[data-name]");
    if (!button) return;
    pickerMotion.close();
    selectSample(source, button.dataset.name);
  });
  $("start-run").addEventListener("click", start);
  $("zoom-in").addEventListener("click", () => viewer.zoom(1.25));
  $("zoom-out").addEventListener("click", () => viewer.zoom(.8));
  $("set-select").addEventListener("change", event => {
    selectedSet = event.target.value === "" ? null : Number(event.target.value);
    selectedPiece = null;
    renderSelection();
  });
  $("piece-select").addEventListener("change", event => selectPiece(event.target.value === "" ? null : Number(event.target.value)));
  $("save-json").addEventListener("click", () => S.download(result.output, "application/json", "output_web.json"));
  $("save-svg").addEventListener("click", () => S.download(S.svgSource(viewer.snapshot()), "image/svg+xml", "output_web.svg"));
  $("save-png").addEventListener("click", () => S.png(viewer.snapshot(), "output_web.png").catch(failure => message(failure, true)));

  const settingsLabel = () => {
    $("settings-toggle").textContent = t($("setup-fields").classList.contains("is-collapsed") ? "Show settings" : "Hide settings");
  };
  $("settings-toggle").addEventListener("click", event => {
    const collapsed = $("setup-fields").classList.toggle("is-collapsed");
    event.currentTarget.setAttribute("aria-expanded", String(!collapsed));
    settingsLabel();
  });
  $("menu").addEventListener("click", () => {
    const expanded = $("navigation").classList.toggle("is-open");
    $("menu").setAttribute("aria-expanded", String(expanded));
    if (expanded) $("navigation").querySelector("a").focus();
  });
  $("navigation").addEventListener("click", event => {
    if (!event.target.closest("a")) return;
    $("navigation").classList.remove("is-open");
    $("menu").setAttribute("aria-expanded", "false");
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && $("navigation").classList.contains("is-open")) {
      $("navigation").classList.remove("is-open");
      $("menu").setAttribute("aria-expanded", "false");
      $("menu").focus();
    }
  });
  document.addEventListener("sparrow:language", () => {
    settingsLabel();
    showMessage();
    renderResults();
    if (model) viewer.apply();
    if (picker.open) renderSamples();
  });

  renderResults();
  if (location.protocol === "file:") {
    message("Launch Sparrow with python3 main_web.py to run FT.", true);
  } else poll();
})();
