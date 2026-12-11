#!/usr/bin/env node
// Load every page of the site in headless Edge or Chrome and check what the browser actually does.
//
//   * serves site/ from a local server (optionally under a base path, like a github.io project site);
//   * opens each page at a desktop (1280x800) and a mobile (390x844) viewport, plus the home page
//     (desktop and mobile) and the Automations page (mobile) in dark mode;
//   * records every network request the page makes and fails on any request to another host,
//     any failed or non-2xx subresource, console errors, uncaught exceptions and horizontal overflow;
//   * saves a full-page screenshot of each view to --out.
//
// Usage: node tools/audit_pages.mjs [--out DIR] [--base-path /Jigfinch-Site/] [--browser PATH] [--only home,alarm/]
// Needs Node 22+ (global WebSocket) and Microsoft Edge or Google Chrome. No npm packages.

import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, extname, join, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const SITE = join(ROOT, "site");

const args = process.argv.slice(2);
const opt = (name, fallback) => {
  const i = args.indexOf(name);
  return i >= 0 && args[i + 1] ? args[i + 1] : fallback;
};
const OUT = resolve(opt("--out", join(ROOT, "build", "audit")));
let BASE = opt("--base-path", "/");
if (!BASE.startsWith("/")) BASE = "/" + BASE;
if (!BASE.endsWith("/")) BASE += "/";

const ALL_PAGES = ["", "alarm/", "fourge/", "automations/", "consulting/", "consulting/resume/", "privacy/alarm/", "privacy/fourge/", "privacy/website/", "test/"];
const EXTRA_PAGES = (opt("--pages", "") || "").split(",").map((s) => s.trim()).filter(Boolean);
// --only a/,b/ audits just those pages (no dark-mode or missing-page views); "home" stands for the home page.
const ONLY = (opt("--only", "") || "").split(",").map((s) => s.trim()).filter(Boolean).map((s) => (s === "home" ? "" : s));
const PAGES = ONLY.length ? ONLY : ALL_PAGES;
const VIEWS = [
  { name: "desktop", width: 1280, height: 800, mobile: false },
  { name: "mobile", width: 390, height: 844, mobile: true },
];

const BROWSERS = [
  opt("--browser", ""),
  process.env.EDGE_PATH,
  process.env.CHROME_PATH,
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "/usr/bin/microsoft-edge",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
].filter(Boolean);

const TYPES = {
  ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
  ".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".ico": "image/x-icon", ".mp4": "video/mp4",
  ".txt": "text/plain; charset=utf-8", ".xml": "application/xml", ".json": "application/json", ".webmanifest": "application/manifest+json",
};

function serveFile(res, file, status = 200) {
  res.writeHead(status, { "content-type": TYPES[extname(file).toLowerCase()] || "application/octet-stream" });
  res.end(readFileSync(file));
}

function startServer() {
  const server = createServer((req, res) => {
    const url = new URL(req.url, "http://localhost");
    const notFound = () => serveFile(res, join(SITE, "404.html"), 404);
    if (!url.pathname.startsWith(BASE)) return notFound();
    let rel = decodeURIComponent(url.pathname.slice(BASE.length));
    let file = resolve(SITE, rel);
    if (file !== SITE && !file.startsWith(SITE + sep)) return notFound();
    if (existsSync(file) && statSync(file).isDirectory()) {
      if (!url.pathname.endsWith("/")) {
        res.writeHead(301, { location: url.pathname + "/" });
        return res.end();
      }
      file = join(file, "index.html");
    }
    if (!existsSync(file)) return notFound();
    serveFile(res, file);
  });
  return new Promise((ok) => server.listen(0, "127.0.0.1", () => ok(server)));
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function launchBrowser() {
  const exe = BROWSERS.find((p) => existsSync(p));
  if (!exe) throw new Error("No Edge or Chrome found; pass --browser PATH");
  const profile = mkdtempSync(join(tmpdir(), "jigfinch-audit-"));
  const proc = spawn(exe, [
    "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
    "--disable-extensions", "--disable-sync", "--disable-background-networking", "--disable-component-update",
    "--disable-features=Translate,OptimizationHints,MediaRouter", "--remote-debugging-port=0",
    `--user-data-dir=${profile}`, "about:blank",
  ], { stdio: "ignore" });
  const portFile = join(profile, "DevToolsActivePort");
  for (let i = 0; i < 100 && !existsSync(portFile); i++) await sleep(100);
  if (!existsSync(portFile)) throw new Error("Browser did not open a debugging port");
  const [port, path] = readFileSync(portFile, "utf8").trim().split(/\r?\n/);
  return { proc, profile, ws: `ws://127.0.0.1:${port}${path}` };
}

class Cdp {
  constructor(url) {
    this.ws = new WebSocket(url);
    this.id = 0;
    this.pending = new Map();
    this.handlers = [];
    this.ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { ok, fail } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        msg.error ? fail(new Error(msg.error.message)) : ok(msg.result);
      } else if (msg.method) {
        for (const h of this.handlers) h(msg);
      }
    };
  }
  open() { return new Promise((ok, fail) => { this.ws.onopen = ok; this.ws.onerror = fail; }); }
  send(method, params = {}, sessionId) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params, sessionId }));
    return new Promise((ok, fail) => this.pending.set(id, { ok, fail }));
  }
  wait(method, sessionId, timeout = 15000) {
    return new Promise((ok, fail) => {
      const t = setTimeout(() => fail(new Error(`timeout waiting for ${method}`)), timeout);
      const h = (msg) => {
        if (msg.method === method && msg.sessionId === sessionId) {
          clearTimeout(t);
          this.handlers = this.handlers.filter((x) => x !== h);
          ok(msg.params);
        }
      };
      this.handlers.push(h);
    });
  }
}

async function auditView(cdp, origin, page, view, dark) {
  const { targetId } = await cdp.send("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await cdp.send("Target.attachToTarget", { targetId, flatten: true });
  const s = (m, p) => cdp.send(m, p, sessionId);
  const requests = [];
  const problems = [];
  const expect404 = page.startsWith("missing") ? origin + BASE + page : null;
  const handler = (msg) => {
    if (msg.sessionId !== sessionId) return;
    const p = msg.params;
    if (msg.method === "Network.requestWillBeSent") requests.push({ id: p.requestId, url: p.request.url });
    if (msg.method === "Network.responseReceived") {
      const r = requests.find((x) => x.id === p.requestId);
      if (r) r.status = p.response.status;
    }
    if (msg.method === "Network.loadingFailed" && !p.canceled) problems.push(`request failed: ${p.errorText} (${requests.find((x) => x.id === p.requestId)?.url})`);
    if (msg.method === "Runtime.exceptionThrown") problems.push(`exception: ${p.exceptionDetails.exception?.description || p.exceptionDetails.text}`);
    if (msg.method === "Runtime.consoleAPICalled" && (p.type === "error" || p.type === "warning")) problems.push(`console.${p.type}: ${p.args.map((a) => a.value ?? a.description).join(" ")}`);
    if (msg.method === "Log.entryAdded" && p.entry.level === "error" && !(expect404 && p.entry.url === expect404)) problems.push(`log: ${p.entry.text} ${p.entry.url || ""}`.trim());
  };
  cdp.handlers.push(handler);
  await s("Network.enable");
  await s("Network.setCacheDisabled", { cacheDisabled: true });
  await s("Runtime.enable");
  await s("Log.enable");
  await s("Page.enable");
  await s("Emulation.setDeviceMetricsOverride", { width: view.width, height: view.height, deviceScaleFactor: 1, mobile: view.mobile });
  await s("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: dark ? "dark" : "light" }] });
  const url = origin + BASE + page;
  const loaded = cdp.wait("Page.loadEventFired", sessionId);
  await s("Page.navigate", { url });
  await loaded;
  await sleep(400);
  const metrics = await s("Runtime.evaluate", {
    returnByValue: true,
    expression: `({w: document.documentElement.scrollWidth, vw: window.innerWidth, h: document.documentElement.scrollHeight,
      title: document.title, broken: [...document.images].filter(i => !i.complete || i.naturalWidth === 0).map(i => i.getAttribute('src'))})`,
  });
  const m = metrics.result.value;
  if (m.w > m.vw + 1) problems.push(`horizontal overflow: content ${m.w}px wide in a ${m.vw}px viewport`);
  for (const src of m.broken) problems.push(`image did not load: ${src}`);
  await s("Emulation.setDeviceMetricsOverride", { width: view.width, height: Math.max(view.height, m.h), deviceScaleFactor: 1, mobile: view.mobile });
  await sleep(250);
  const shot = await s("Page.captureScreenshot", { format: "png" });
  const name = `${(page.replace(/\/$/, "").replace(/\//g, "-") || "home")}-${view.name}${dark ? "-dark" : ""}.png`;
  writeFileSync(join(OUT, name), Buffer.from(shot.data, "base64"));
  cdp.handlers = cdp.handlers.filter((x) => x !== handler);
  await cdp.send("Target.closeTarget", { targetId });
  const host = new URL(origin).host;
  for (const r of requests) {
    const u = new URL(r.url);
    if (u.protocol === "data:") continue;
    if (u.host !== host) problems.push(`request to another host: ${r.url}`);
    else if (r.status && (r.status < 200 || r.status >= 400) && r.url !== expect404) problems.push(`HTTP ${r.status}: ${r.url}`);
  }
  return { page: page || "(home)", view: view.name + (dark ? "-dark" : ""), url, title: m.title, height: m.h, requests: requests.map((r) => `${r.status ?? "-"} ${r.url.replace(origin, "")}`), problems, screenshot: name };
}

async function main() {
  mkdirSync(OUT, { recursive: true });
  const server = await startServer();
  const origin = `http://127.0.0.1:${server.address().port}`;
  const browser = await launchBrowser();
  const results = [];
  try {
    const cdp = new Cdp(browser.ws);
    await cdp.open();
    for (const page of [...PAGES, ...EXTRA_PAGES]) for (const view of VIEWS) results.push(await auditView(cdp, origin, page, view, false));
    if (!ONLY.length) {
      results.push(await auditView(cdp, origin, "", VIEWS[0], true));
      results.push(await auditView(cdp, origin, "", VIEWS[1], true));
      results.push(await auditView(cdp, origin, "automations/", VIEWS[1], true));
      results.push(await auditView(cdp, origin, "missing-page/", VIEWS[1], false));
      const res404 = await fetch(origin + BASE + "missing-page/");
      if (res404.status !== 404) results.at(-1).problems.push(`missing page returned HTTP ${res404.status}, expected 404`);
    }
    cdp.ws.close();
  } finally {
    browser.proc.kill();
    server.close();
    await sleep(500);
    try { rmSync(browser.profile, { recursive: true, force: true }); } catch { /* profile still locked; temp dir */ }
  }
  writeFileSync(join(OUT, "audit.json"), JSON.stringify({ base: BASE, results }, null, 2));
  let failed = 0;
  for (const r of results) {
    const status = r.problems.length ? "FAIL" : "ok  ";
    if (r.problems.length) failed++;
    console.log(`${status} ${r.view.padEnd(12)} ${BASE}${r.page === "(home)" ? "" : r.page}  ${r.requests.length} requests, ${r.height}px tall`);
    for (const p of r.problems) console.log(`       ${p}`);
  }
  const hosts = new Set(results.flatMap((r) => r.requests.map((x) => x.split(" ")[1]).filter((u) => /^[a-z]+:\/\//.test(u))));
  console.log(`External hosts requested: ${hosts.size ? [...hosts].join(", ") : "none"}`);
  console.log(`Screenshots and audit.json: ${OUT}`);
  console.log(`RESULT: ${failed ? `FAIL (${failed} view(s))` : "PASS"}`);
  process.exit(failed ? 1 : 0);
}

main().catch((e) => { console.error(e); process.exit(2); });
