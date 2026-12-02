"""The single-page UI, rendered server-side so the Lambda is the whole app."""

from __future__ import annotations

import html

from .branding import APP_NAME, TAGLINE

_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__APP__ · __ENV__</title>
<style>
  :root { --bg:#f7f6f2; --ink:#1d1d1b; --muted:#6b6a65; --card:#fff; --line:#e4e2da;
          --accent:#1f6f5c; --badge:#1f6f5c; --badge-ink:#fff; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#161715; --ink:#ecebe6; --muted:#9b9a93; --card:#20211e; --line:#33342f; --accent:#5cc2a6; }
  }
  body.preview { --badge:#c2410c; --accent:#c2410c; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--ink);
         font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; }
  .bar { background:var(--badge); color:var(--badge-ink); padding:10px 16px; font-size:14px;
         display:flex; flex-wrap:wrap; gap:6px 18px; justify-content:center; }
  .bar b { letter-spacing:.04em; text-transform:uppercase; }
  main { max-width:640px; margin:0 auto; padding:32px 16px 64px; }
  h1 { margin:0 0 4px; font-size:32px; }
  .tag { margin:0 0 28px; color:var(--muted); }
  form { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px;
         display:grid; gap:10px; }
  input, textarea { font:inherit; color:inherit; background:transparent; padding:10px 12px;
         border:1px solid var(--line); border-radius:8px; width:100%; }
  button { font:inherit; font-weight:600; padding:10px 16px; border:0; border-radius:8px;
           background:var(--accent); color:#fff; cursor:pointer; justify-self:start; }
  button:disabled { opacity:.6; cursor:wait; }
  #err { color:#b42318; min-height:1.4em; margin:0; font-size:14px; }
  ul { list-style:none; padding:0; margin:28px 0 0; display:grid; gap:10px; }
  li { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px 16px; }
  li small { color:var(--muted); display:block; margin-top:4px; }
  .empty { color:var(--muted); text-align:center; }
</style>
</head>
<body class="__KIND__">
<div class="bar">
  <span><b>__KIND__</b> environment</span>
  <span>stack: <code>__ENV__</code></span>
  <span>version: <code>__SHA__</code></span>
  __PR__
  <span><a href="envs" style="color:inherit">All environments</a></span>
</div>
<main>
  <h1>__APP__</h1>
  <p class="tag">__TAGLINE__</p>
  <form id="f">
    <input id="name" placeholder="Your name" maxlength="40" required>
    <textarea id="message" rows="3" placeholder="Say something" maxlength="280" required></textarea>
    <p id="err" role="alert"></p>
    <button id="go" type="submit">Post note</button>
  </form>
  <ul id="list"><li class="empty">Loading…</li></ul>
</main>
<script>
const list = document.getElementById('list'), err = document.getElementById('err');
const esc = s => s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function load() {
  const r = await fetch('api/entries'); const d = await r.json();
  list.innerHTML = d.entries.length
    ? d.entries.map(e => `<li><b>${esc(e.name)}</b><br>${esc(e.message)}<small>${esc(e.created_at)}</small></li>`).join('')
    : '<li class="empty">No notes yet. Be the first.</li>';
}
document.getElementById('f').addEventListener('submit', async ev => {
  ev.preventDefault(); err.textContent = '';
  const btn = document.getElementById('go'); btn.disabled = true;
  try {
    const r = await fetch('api/entries', { method:'POST', headers:{'content-type':'application/json'},
      body: JSON.stringify({ name: document.getElementById('name').value, message: document.getElementById('message').value }) });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || 'Something went wrong');
    document.getElementById('message').value = ''; await load();
  } catch (e) { err.textContent = e.message; }
  btn.disabled = false;
});
load();
</script>
</body>
</html>
"""


def render_index(env: str, sha: str, pr_number: str | None) -> str:
    """Render the page. `pr_number` is None for the main deployment."""
    kind = "preview" if pr_number else "main"
    pr = f"<span>pull request: <code>#{html.escape(pr_number)}</code></span>" if pr_number else ""
    page = _PAGE
    for key, val in {
        "__APP__": html.escape(APP_NAME),
        "__TAGLINE__": html.escape(TAGLINE),
        "__ENV__": html.escape(env),
        "__SHA__": html.escape(sha[:7]),
        "__KIND__": kind,
        "__PR__": pr,
    }.items():
        page = page.replace(key, val)
    return page
