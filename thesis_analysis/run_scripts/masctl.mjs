// Drive / capture the MAS.exe WebView over CDP (MAS.exe started with WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=9334).
// Usage: node masctl.mjs eval "<js>"   |   node masctl.mjs shot <out.png>
import { writeFileSync } from 'node:fs';
const [cmd, arg] = process.argv.slice(2);
const target = (await (await fetch('http://127.0.0.1:9334/json')).json()).find(t => t.type === 'page');
const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pending = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
if (cmd === 'eval') {
  const r = await send('Runtime.evaluate', { expression: `(async () => { ${arg} })()`, awaitPromise: true, returnByValue: true });
  console.log(JSON.stringify(r.result?.result?.value ?? r.result?.exceptionDetails ?? r, null, 1));
} else if (cmd === 'file') {
  // Same as choosing a file in the Browse… dialog: node masctl.mjs file "<css selector>" <path>
  const doc = await send('DOM.getDocument');
  const node = await send('DOM.querySelector', { nodeId: doc.result.root.nodeId, selector: arg });
  const r = await send('DOM.setFileInputFiles', { nodeId: node.result.nodeId, files: [process.argv[4]] });
  console.log(JSON.stringify(r.error ?? 'files set'));
} else if (cmd === 'shotel') {
  // One element at 2x, also beyond the visible viewport (no resize): node masctl.mjs shotel <out.png> "<js returning the element>"
  const r = await send('Runtime.evaluate', { expression: `(() => { const e = (() => { ${process.argv[4]} })(); const b = e.getBoundingClientRect(); return [b.left + scrollX, b.top + scrollY, b.width, b.height]; })()`, returnByValue: true });
  const [x, y, width, height] = r.result.result.value;
  const shot = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x, y, width, height, scale: 2 } });
  writeFileSync(arg, Buffer.from(shot.result.data, 'base64')); console.log('saved', arg, Math.round(width), 'x', Math.round(height));
} else if (cmd === 'shot') {
  // Viewport for the capture (default 1600x1000); MAS_SHOT_W / MAS_SHOT_H override it (layout checks at other widths).
  // Only an explicit layout check (MAS_SHOT_W set) or a minimized window resizes the page. Every other capture keeps
  // the window's own layout and renders it at 2x: resizing the live MAS.exe page for each capture made the client
  // jump between sizes during runs (Rex, 2026-11-28).
  const view = (await send('Page.getLayoutMetrics')).result.cssLayoutViewport;
  const resize = Boolean(process.env.MAS_SHOT_W) || view.clientWidth < 800;
  if (resize) {
    const w = Number(process.env.MAS_SHOT_W) || 1600, h = Number(process.env.MAS_SHOT_H) || 1000;
    await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 2, mobile: false });
    await new Promise(r => setTimeout(r, 1500));
  }
  // Optional: JS run before the capture (e.g. scrolling to a section).
  if (process.argv[4]) { await send('Runtime.evaluate', { expression: `(async () => { ${process.argv[4]} })()`, awaitPromise: true }); await new Promise(r => setTimeout(r, 1200)); }
  const m = (await send('Page.getLayoutMetrics')).result.cssLayoutViewport;
  const shot = await send('Page.captureScreenshot', resize ? { format: 'png' } :
    { format: 'png', clip: { x: m.pageX, y: m.pageY, width: m.clientWidth, height: m.clientHeight, scale: 2 } });
  if (resize) await send('Emulation.clearDeviceMetricsOverride');
  writeFileSync(arg, Buffer.from(shot.result.data, 'base64')); console.log('saved', arg);
}
ws.close();
