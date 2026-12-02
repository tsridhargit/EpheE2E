"""Dashboard page: live list of environments (main + PR previews), polled from /api/environments."""

from __future__ import annotations

import html

from .branding import APP_NAME

_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Environments · __APP__</title>
<style>
  :root { --bg:#f7f6f2; --ink:#1d1d1b; --muted:#6b6a65; --card:#fff; --line:#e4e2da; --accent:#1f6f5c;
          --ok:#1f6f5c; --busy:#b45309; --bad:#b42318; --gone:#6b6a65; --pv:#c2410c; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#161715; --ink:#ecebe6; --muted:#9b9a93; --card:#20211e; --line:#33342f; --accent:#5cc2a6;
            --ok:#5cc2a6; --busy:#f5a524; --bad:#f97066; --gone:#9b9a93; --pv:#fb923c; }
  }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--ink); font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; }
  .bar { background:var(--accent); color:#fff; padding:10px 16px; font-size:14px; display:flex; gap:6px 18px;
         flex-wrap:wrap; justify-content:center; }
  .bar a { color:#fff; }
  main { max-width:880px; margin:0 auto; padding:28px 16px 64px; }
  h1 { margin:0 0 4px; font-size:30px; }
  .sub { color:var(--muted); margin:0 0 20px; }
  .stats { display:flex; gap:12px; flex-wrap:wrap; margin-bottom:18px; }
  .stat { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:10px 16px; min-width:120px; }
  .stat b { display:block; font-size:26px; line-height:1.1; }
  .stat span { color:var(--muted); font-size:13px; }
  .row { background:var(--card); border:1px solid var(--line); border-left:5px solid var(--line);
         border-radius:12px; padding:14px 16px; margin-bottom:10px; display:grid; gap:4px 16px;
         grid-template-columns:1fr auto; align-items:center; }
  .row.main { border-left-color:var(--ok); } .row.preview { border-left-color:var(--pv); }
  .row.gone { opacity:.6; }
  .row.here { box-shadow:0 0 0 2px var(--accent) inset; }
  .name { font-weight:700; font-family:ui-monospace,Menlo,Consolas,monospace; }
  .meta { color:var(--muted); font-size:13px; grid-column:1; }
  .pill { font-size:12px; font-weight:700; letter-spacing:.04em; text-transform:uppercase; padding:3px 10px;
          border-radius:999px; color:#fff; justify-self:end; }
  .pill.ok { background:var(--ok); } .pill.busy { background:var(--busy); } .pill.bad { background:var(--bad); }
  .pill.gone { background:var(--gone); }
  .pill.busy::before { content:""; display:inline-block; width:8px; height:8px; margin-right:6px; border-radius:50%;
          background:#fff; animation:p 1s infinite; }
  @keyframes p { 50% { opacity:.25; } }
  .links { grid-column:2; justify-self:end; font-size:14px; }
  .links a { color:var(--accent); margin-left:12px; }
  .empty { text-align:center; color:var(--muted); padding:28px; }
  #err { color:var(--bad); }
</style>
</head>
<body>
<div class="bar">
  <span><b>Environments</b> live from CloudFormation</span>
  <span>served by: <code>__ENV__</code></span>
  <span><a href="./">Back to __APP__</a></span>
</div>
<main>
  <h1>Ephemeral environments</h1>
  <p class="sub">One stack per pull request. They appear when a PR opens and disappear when it closes.
     <span id="upd"></span> <span id="err"></span></p>
  <div class="stats">
    <div class="stat"><b id="n-prev">0</b><span>PR previews live</span></div>
    <div class="stat"><b id="n-busy">0</b><span>in progress</span></div>
    <div class="stat"><b id="n-gone">0</b><span>cleaned up</span></div>
  </div>
  <div id="list"><div class="empty">Loading…</div></div>
</main>
<script>
const HERE = "__ENV__";
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function ago(iso) {
  if (!iso) return '';
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return Math.round(s) + 's ago';
  if (s < 3600) return Math.round(s / 60) + ' min ago';
  if (s < 86400) return Math.round(s / 3600) + ' h ago';
  return Math.round(s / 86400) + ' d ago';
}
function row(e) {
  const when = e.tone === 'gone' ? 'deleted ' + ago(e.deleted) : 'created ' + ago(e.created);
  const links = [];
  if (e.url) links.push(`<a href="${esc(e.url)}" target="_blank" rel="noreferrer">Open app ↗</a>`);
  if (e.pr_url) links.push(`<a href="${esc(e.pr_url)}" target="_blank" rel="noreferrer">Pull request #${esc(e.pr)} ↗</a>`);
  const sha = e.sha ? ' · commit ' + esc(e.sha) : '';
  return `<div class="row ${e.kind} ${e.tone === 'gone' ? 'gone' : ''} ${e.name === HERE ? 'here' : ''}">
    <span class="name">${esc(e.name)}</span><span class="pill ${esc(e.tone)}">${esc(e.label)}</span>
    <span class="meta">${e.kind === 'main' ? 'main branch' : 'PR #' + esc(e.pr)} · ${when}${sha}${e.name === HERE ? ' · serving this page' : ''}</span>
    <span class="links">${links.join('')}</span></div>`;
}
async function load() {
  try {
    const r = await fetch('api/environments'); const d = await r.json();
    if (!r.ok) throw new Error(d.error || 'request failed');
    const envs = d.environments;
    $('list').innerHTML = envs.length ? envs.map(row).join('') : '<div class="empty">No environments yet.</div>';
    $('n-prev').textContent = envs.filter(e => e.kind === 'preview' && e.tone !== 'gone').length;
    $('n-busy').textContent = envs.filter(e => e.tone === 'busy').length;
    $('n-gone').textContent = envs.filter(e => e.tone === 'gone').length;
    $('upd').textContent = 'Updated ' + new Date().toLocaleTimeString() + '.'; $('err').textContent = d.note || '';
  } catch (e) { $('err').textContent = e.message; }
}
load(); setInterval(load, 4000);
</script>
</body>
</html>
"""


def render_envs(env: str) -> str:
    return _PAGE.replace("__APP__", html.escape(APP_NAME)).replace("__ENV__", html.escape(env))
