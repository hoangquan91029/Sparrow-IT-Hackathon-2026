import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtemp, mkdir, readdir, readFile, rm, stat, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";
import { setTimeout as delay } from "node:timers/promises";

const temp = await mkdtemp(join(tmpdir(), "sparrow-browser-"));
const screenshots = fileURLToPath(new URL("../work/web-demo-check/", import.meta.url));
await mkdir(screenshots, { recursive: true });
const root = fileURLToPath(new URL("../", import.meta.url));
const outputDir = join(root, "results", "output");
const existing = new Set(await readdir(outputDir).catch(() => []));
const previous = await stat(join(outputDir, "output_web.json"), { bigint: true }).catch(() => null);
const server = spawn("python3", ["main_web.py", "--no-browser", "--port", "0"], {
  cwd: root, stdio: ["ignore", "pipe", "pipe"],
});
let serverErrors = "";
server.stderr.on("data", chunk => { serverErrors = (serverErrors + chunk).slice(-8000); });
const serverURL = new Promise((resolve, reject) => {
  let output = "";
  const timeout = setTimeout(() => reject(new Error(`Server startup timed out: ${serverErrors}`)), 5000);
  server.stdout.on("data", chunk => {
    output += chunk;
    const address = output.match(/http:\/\/127\.0\.0\.1:[0-9]+\//)?.[0];
    if (address) { clearTimeout(timeout); resolve(address); }
  });
  server.once("exit", code => {
    clearTimeout(timeout);
    reject(new Error(`Server stopped with code ${code}: ${serverErrors}`));
  });
});
const chrome = spawn(process.env.CHROME || "/usr/bin/google-chrome", [
  "--headless", "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
  "--disable-background-networking", "--remote-debugging-pipe", `--user-data-dir=${temp}`, "about:blank"
], { stdio: ["ignore", "ignore", "pipe", "pipe", "pipe"] });
let stderr = "";
chrome.stderr.on("data", data => { stderr = (stderr + data).slice(-4000); });
chrome.stdio[3].on("error", () => {});
chrome.stdio[4].on("error", () => {});
let sequence = 0;
let inbox = "";
const requests = new Map();
const pageErrors = [];
const remote = [];
chrome.stdio[4].setEncoding("utf8");
chrome.stdio[4].on("data", chunk => {
  inbox += chunk;
  let end;
  while ((end = inbox.indexOf("\0")) >= 0) {
    const response = JSON.parse(inbox.slice(0, end));
    inbox = inbox.slice(end + 1);
    if (response.id != null) {
      const pending = requests.get(response.id);
      if (pending) {
        clearTimeout(pending.timeout);
        requests.delete(response.id);
        if (response.error) pending.reject(new Error(response.error.message));
        else pending.resolve(response.result);
      }
    } else if (response.method === "Runtime.exceptionThrown") {
      pageErrors.push(response.params.exceptionDetails.exception?.description || response.params.exceptionDetails.text);
    } else if (response.method === "Network.requestWillBeSent" && /^https?:/.test(response.params.request.url)) {
      remote.push(response.params.request.url);
    }
  }
});

function command(method, params = {}, sessionId) {
  return new Promise((resolve, reject) => {
    const id = ++sequence;
    const timeout = setTimeout(() => reject(new Error(`Chrome stalled at ${method}\n${stderr}`)), 12000);
    requests.set(id, { resolve, reject, timeout });
    chrome.stdio[3].write(JSON.stringify({ id, method, params, sessionId }) + "\0");
  });
}

browserTest: try {
  const { targetInfos } = await command("Target.getTargets");
  const { sessionId } = await command("Target.attachToTarget", {
    targetId: targetInfos.find(target => target.type === "page").targetId, flatten: true
  });
  const send = (method, params) => command(method, params, sessionId);
  const js = async expression => {
    const { result, exceptionDetails } = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true,
      userGesture: true });
    if (exceptionDetails) throw new Error(exceptionDetails.exception?.description || exceptionDetails.text);
    return result.value;
  };
  const until = async (expression, timeout = 6500) => {
    const deadline = performance.now() + timeout;
    while (performance.now() < deadline) {
      if (await js(expression)) return;
      await delay(timeout > 10000 ? 350 : 50);
    }
    throw new Error(`Timed out waiting for ${expression}\n${pageErrors.join("\n")}`);
  };
  const click = selector => js(`document.querySelector(${JSON.stringify(selector)}).click()`);
  const value = (selector, next) => js(`(() => {
    const node = document.querySelector(${JSON.stringify(selector)});
    node.value = ${JSON.stringify(next)};
    node.dispatchEvent(new Event(node.type === "range" ? "input" : "change", {bubbles:true}));
  })()`);
  const assertFits = async width => {
    const viewport = await js(`(() => ({
      page: document.documentElement.scrollWidth,
      width: innerWidth,
      elements: [...document.querySelectorAll("header *, main > section, footer")].flatMap(node => {
        const rect = node.getBoundingClientRect();
        return rect.right > innerWidth + 1 ? [node.id || node.className.baseVal || node.className || node.tagName] : [];
      }).slice(0, 6)
    }))()`);
    assert(viewport.page <= viewport.width, `Overflow at ${width}px: ${JSON.stringify(viewport)}`);
  };
  const screen = async (name, width, height) => {
    const { data } = await send("Page.captureScreenshot", {
      format: "png", captureBeyondViewport: true, clip: { x: 0, y: 0, width, height, scale: 1 }
    });
    await writeFile(join(screenshots, name), Buffer.from(data, "base64"));
  };

  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  const url = await serverURL;
  await command("Browser.setDownloadBehavior", { behavior: "allow", downloadPath: temp });
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 960, deviceScaleFactor: 1, mobile: false });
  await send("Page.navigate", { url });
  await until("document.querySelector('#bench-table').rows.length === 24");
  assert.equal(await js("document.querySelectorAll('#hero-fabric polygon').length"), 0);
  assert.equal(await js("document.querySelector('#metrics dd').textContent"), "—");
  assert(!await js("document.querySelector('.replay')"));
  assert(!await js("document.querySelector('select#strategy')"));

  await click('[data-source="input"]');
  await until("document.querySelector('#sample-dialog').open && document.querySelector('#sample-list [data-name=\"1.json\"]')");
  await until("document.activeElement.id === 'sample-search'");
  await click('#sample-list [data-name="1.json"]');
  await until("document.querySelector('#chosen-file').textContent === 'data/input/1.json'");
  await until("!document.querySelector('#sample-dialog').open");

  await click('[data-source="train"]');
  await until("document.querySelector('#sample-list').children.length > 0");
  const search = async value => js(`(() => {
    const input = document.querySelector("#sample-search");
    input.value = ${JSON.stringify(value)};
    input.dispatchEvent(new Event("input"));
  })()`);
  await until("document.activeElement.id === 'sample-search'");
  await search("set_000662.json");
  assert.equal(await js("document.querySelector('#sample-list').children.length"), 1);
  await click('#sample-list [data-name="set_000662.json"]');
  await until("document.querySelector('#chosen-file').textContent === 'data/train/set_000662.json'");

  await until("!document.querySelector('#sample-dialog').open");
  if (process.argv.includes("--dialogs-only")) {
    await js("document.querySelector('#ring').scrollIntoView({block:'center',behavior:'instant'})");
    const active = '.ring-card[tabindex="0"]';
    const closed = "!document.querySelector('#stage-dialog').open";
    await click(active);
    assert(await js("!!document.querySelector('#stage-dialog .dialog-morph-shell')"));
    await until("document.querySelector('#stage-dialog[open]:not([data-dialog-morph])')");
    assert.equal(await js("document.activeElement.id"), "stage-close");
    await click("#stage-close");
    assert(!await js(closed));
    await until(closed);
    assert(await js("document.activeElement.matches('.ring-card')"));
    await click(active);
    await delay(130);
    await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
    await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
    await until(closed);
    assert.deepEqual(pageErrors, []);
    console.log("PASS: sample selection and algorithm dialog motion");
    break browserTest;
  }
  if (process.argv.includes("--picker-only")) {
    assert.equal(await js("document.activeElement.dataset.source"), "train");
    await click('[data-source="input"]');
    await delay(130);
    assert(await js("!!document.querySelector('.dialog-morph-shell')"));
    await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
    await send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
    assert(await js("document.querySelector('#sample-dialog').open"));
    await until("!document.querySelector('#sample-dialog').open");
    assert.equal(await js("document.activeElement.dataset.source"), "input");
    assert.deepEqual(pageErrors, []);
    console.log("PASS: sample selection, focus and interrupted expansion");
    break browserTest;
  }
  await click("#start-run");
  await until("!document.querySelector('#run-timer').hidden && parseInt(document.querySelector('#clock').textContent) >= 1");
  await value("#language", "vi");
  assert.equal(await js("document.querySelector('#mode').textContent"), "Đang chạy");
  assert.equal(await js("document.querySelector('#start-run').disabled"), true);
  assert.equal(await js("document.querySelector('#chosen-file').textContent"), "data/train/set_000662.json");
  const conflict = await fetch(new URL("api/run", url), {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ group: "input", name: "1.json" }),
  });
  assert.equal(conflict.status, 409);
  await until("document.querySelector('#mode').textContent === 'Đã hoàn tất'", 145000);

  const state = await (await fetch(new URL("api/status", url))).json();
  assert.equal(state.state, "done");
  assert.equal(state.selection.name, "set_000662.json");
  assert.equal(state.result.path, "results/output/output_web.json");
  const file = await readFile(join(outputDir, "output_web.json"));
  assert.equal(file.toString(), state.result.output);
  if (previous) {
    const updated = await stat(join(outputDir, "output_web.json"), { bigint: true });
    assert(updated.mtimeNs > previous.mtimeNs);
  }
  assert.deepEqual(new Set(await readdir(outputDir)), existing.add("output_web.json"));
  assert.equal(state.result.blocks.length, 3);
  for (const [index, block] of state.result.blocks.entries()) {
    assert.equal(block.k, index + 1);
    assert(block.length > 0 && block.height > 0);
    assert.equal(new Set(block.layout.placements.map(piece => piece.set_id)).size, block.k);
  }
  assert.equal(await js("document.querySelectorAll('#blocks article').length"), 3);
  assert.deepEqual(await js(`[...document.querySelectorAll("#blocks svg")].map(svg =>
    new Set([...svg.querySelectorAll("polygon,circle")].map(piece => piece.getAttribute("fill"))).size)`), [1, 2, 3]);
  assert.equal(await js("document.querySelector('#blocks .is-selected h4').textContent"), `K${state.result.metrics.selected_k}`);
  assert.match(await js("document.querySelector('#output-path').textContent"), /results\/output\/output_web.json/);
  assert.equal(await js("document.querySelector('#metrics dd').textContent"), String(state.result.metrics.n));

  await click("#save-json");
  const saved = async name => {
    for (let i = 0; i < 120; i++) {
      try { return await readFile(join(temp, name)); }
      catch (error) { if (error.code !== "ENOENT") throw error; }
      await delay(75);
    }
    throw new Error(`Download missing: ${name}`);
  };
  assert.deepEqual(await saved("output_web.json"), file);
  await click("#save-svg");
  assert.match((await saved("output_web.svg")).toString(), /viewBox="0 0 6000 1500"/);
  await click("#save-png");
  assert.equal((await saved("output_web.png")).subarray(1, 4).toString(), "PNG");

  await js("document.querySelector('#fabric').scrollIntoView({block:'center',behavior:'instant'})");
  const viewBox = () => js("document.querySelector('#fabric').getAttribute('viewBox').split(' ').map(Number)");
  const fit = await viewBox();
  const position = await js(`(() => {
    const box = document.querySelector("#fabric").getBoundingClientRect();
    return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  })()`);
  const drag = async (dx, dy) => {
    await send("Input.dispatchMouseEvent", { type: "mousePressed", ...position, button: "left", buttons: 1, clickCount: 1 });
    const destination = { x: position.x + dx, y: position.y + dy };
    await send("Input.dispatchMouseEvent", { type: "mouseMoved", ...destination, button: "left", buttons: 1 });
    await send("Input.dispatchMouseEvent", { type: "mouseReleased", ...destination, button: "left", buttons: 0, clickCount: 1 });
  };
  await drag(280, 120);
  assert.deepEqual(await viewBox(), fit);
  await click("#zoom-in");
  assert.notDeepEqual(await viewBox(), fit);
  await drag(280, 120);
  const [x, y, w, h] = await viewBox();
  assert(x >= fit[0] && y >= fit[1] && x + w <= fit[0] + fit[2] + 1e-8 && y + h <= fit[1] + fit[3] + 1e-8);
  await click("#zoom-out");
  assert.deepEqual(await viewBox(), fit);
  await value("#set-select", "1");
  assert.match(await js("document.querySelector('#set-details').textContent"), /Số mảnh trong bộ/);
  assert(await js("document.querySelectorAll('#fabric [fill=\"#ff6b00\"]').length > 0"));

  await value("#bench-case", "set_000853");
  await value("#bench-strategy", "F");
  assert.equal(await js("document.querySelector('#bench-table').rows.length"), 1);
  await value("#language", "en");
  assert.equal(await js("document.querySelector('#bench-table').rows.length"), 1);
  assert.equal(await js("document.querySelector('#mode').textContent"), "Completed");

  for (const language of ["en", "vi"]) {
    await value("#language", language);
    for (const width of [1440, 1024, 768, 375, 320]) {
      await send("Emulation.setDeviceMetricsOverride", { width, height: 960, deviceScaleFactor: 1, mobile: false });
      await js("window.scrollTo({top:0,behavior:'instant'})");
      await delay(100);
      await assertFits(width);
      if (language === "vi" && (width === 1440 || width === 375)) {
        await screen(width === 1440 ? "live-desktop.png" : "live-mobile.png", width, 960);
      }
    }
  }
  assert(!remote.some(address => !address.startsWith(url)));
  assert(!remote.some(address => /^\/web-demo\/set_\d+\.js$/.test(new URL(address).pathname)));
  assert.deepEqual(pageErrors, []);
  console.log(`PASS: browser ran FT in ${state.result.metrics.seconds.toFixed(2)} s; ${state.result.metrics.n} sets, K1–K3, overwrite, bounded zoom and bilingual UI.`);
} finally {
  chrome.kill();
  for (const pending of requests.values()) clearTimeout(pending.timeout);
  if (server.exitCode === null) {
    server.kill("SIGINT");
    await once(server, "exit");
  }
  await delay(400);
  await rm(temp, { recursive: true, force: true });
}
