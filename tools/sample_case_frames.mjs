// Sample deterministic frames from a backend visual-case demo via Chrome CDP.
// No npm dependencies: uses Node 22's built-in WebSocket and HTTP server.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { spawn } from 'node:child_process';

const args = process.argv.slice(2);
const opt = (name, def) => {
  const i = args.indexOf('--' + name);
  return i >= 0 ? args[i + 1] : def;
};
const CASE_ID = opt('case', 'bazbattles-war-parchment');
const OUT = path.resolve(opt('out', 'output/' + CASE_ID));
const ASPECT = opt('aspect', '16:9');
const TIMES = opt('times', '2,7,12,16.8,21.5').split(',').map(Number);
const ROOT = path.resolve(import.meta.dirname, '..');
const LIB = path.resolve(opt('lib', path.join(ROOT, '../todo-product-studio/backend/art-direction-library/visual-cases')));
const CHROME = process.env.CHROME_BIN || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const PORT = 9237;
const W = ASPECT === '9:16' ? 720 : 1280;
const H = ASPECT === '9:16' ? 1280 : 720;

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
               '.mjs': 'text/javascript; charset=utf-8', '.json': 'application/json' };
const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://127.0.0.1');
  let file = null;
  if (url.pathname === '/index.html') file = path.join(LIB, 'cases', CASE_ID, 'demo/index.html');
  else if (url.pathname.startsWith('/core/runtime/')) file = path.join(LIB, 'explainer/runtime', path.basename(url.pathname));
  else if (url.pathname === '/node_modules/three/build/three.module.js' || url.pathname.startsWith('/docs/vendor/'))
    file = path.join(LIB, 'explainer/vendor', path.basename(url.pathname));
  if (!file || !fs.existsSync(file)) {
    res.writeHead(404).end('not found: ' + url.pathname);
    return;
  }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream' });
  fs.createReadStream(file).pipe(res);
});

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'case-shot-'));
const chrome = spawn(CHROME, [
  '--headless=new', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage',
  `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  `--window-size=${W},${H}`, '--force-device-scale-factor=1', 'about:blank',
], { stdio: 'ignore' });

class CDP {
  constructor(ws) { this.ws = ws; this.id = 0; this.pending = new Map(); this.errors = [];
    ws.addEventListener('message', (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        msg.error ? reject(new Error(msg.error.message)) : resolve(msg.result);
      } else if (msg.method === 'Runtime.exceptionThrown') {
        this.errors.push(msg.params.exceptionDetails?.text || 'exception');
      }
    });
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  async eval(expression) {
    const r = await this.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.text + ' ' + (r.exceptionDetails.exception?.description || ''));
    return r.result?.value;
  }
}

async function main() {
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const url = `http://127.0.0.1:${server.address().port}/index.html?aspect=${ASPECT.replace(':', 'x')}&hud=0`;
  let list = null;
  for (let i = 0; i < 60; i++) {
    try {
      list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
      if (list.some((t) => t.type === 'page' && t.webSocketDebuggerUrl)) break;
    } catch {}
    await sleep(200);
  }
  const target = list?.find((t) => t.type === 'page' && t.webSocketDebuggerUrl);
  if (!target) throw new Error('Chrome CDP target unavailable');
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.addEventListener('open', r, { once: true }); ws.addEventListener('error', j, { once: true }); });
  const cdp = new CDP(ws);
  await cdp.send('Page.enable');
  await cdp.send('Runtime.enable');
  await cdp.send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await cdp.send('Page.navigate', { url });
  let ready = false;
  for (let i = 0; i < 100; i++) {
    ready = await cdp.eval('!!(window.READY && typeof window.seekTo === "function")');
    if (ready) break;
    await sleep(200);
  }
  if (!ready) throw new Error('Demo did not become READY; errors: ' + cdp.errors.join(' | '));
  const duration = await cdp.eval('window.DUR');
  fs.mkdirSync(OUT, { recursive: true });
  for (const [i, t] of TIMES.entries()) {
    const stamp = Math.min(duration - 0.01, t);
    await cdp.eval(`window.seekTo(${stamp})`);
    await sleep(120);
    const shot = await cdp.send('Page.captureScreenshot', { format: 'png', fromSurface: true });
    const file = path.join(OUT, `frame-${String(i + 1).padStart(2, '0')}-${stamp.toFixed(1)}s.png`);
    fs.writeFileSync(file, Buffer.from(shot.data, 'base64'));
    console.log('saved', file);
  }
  if (cdp.errors.length) console.log('page errors:', cdp.errors.slice(0, 5));
  ws.close();
}

main().catch((e) => { console.error(e); process.exitCode = 1; }).finally(() => {
  chrome.kill();
  server.close();
});
