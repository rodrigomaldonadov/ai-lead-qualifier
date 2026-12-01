"""Self-contained HTML dashboard: no build step, no JS framework, no CDN."""

DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Lead Qualifier · Dashboard</title>
<style>
  :root {
    --bg: #0b0f14; --panel: #121821; --line: #1f2a37; --text: #e6edf3;
    --muted: #8b98a5; --hot: #ff6b81; --warm: #f0b429; --cold: #58a6ff;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--text);
         font: 15px/1.5 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }
  header { padding: 28px 32px 8px; display: flex; align-items: baseline; gap: 12px; }
  h1 { font-size: 20px; margin: 0; letter-spacing: -0.01em; }
  .sub { color: var(--muted); font-size: 13px; }
  main { padding: 16px 32px 48px; }
  .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
           gap: 12px; margin-bottom: 24px; }
  .card { background: var(--panel); border: 1px solid var(--line);
          border-radius: 12px; padding: 16px; }
  .card .label { color: var(--muted); font-size: 12px; text-transform: uppercase;
                 letter-spacing: 0.08em; }
  .card .value { font-size: 28px; font-weight: 650; margin-top: 6px;
                 font-variant-numeric: tabular-nums; }
  table { width: 100%; border-collapse: collapse; background: var(--panel);
          border: 1px solid var(--line); border-radius: 12px; overflow: hidden; }
  th, td { text-align: left; padding: 12px 14px; border-bottom: 1px solid var(--line);
           vertical-align: top; }
  th { color: var(--muted); font-size: 11px; text-transform: uppercase;
       letter-spacing: 0.08em; font-weight: 600; }
  tr:last-child td { border-bottom: none; }
  .score { font-variant-numeric: tabular-nums; font-weight: 650; }
  .badge { display: inline-block; padding: 2px 9px; border-radius: 999px;
           font-size: 11px; font-weight: 650; letter-spacing: 0.04em; }
  .hot  { background: rgba(255,107,129,.14); color: var(--hot); }
  .warm { background: rgba(240,180,41,.14); color: var(--warm); }
  .cold { background: rgba(88,166,255,.14); color: var(--cold); }
  .muted { color: var(--muted); font-size: 13px; }
  .empty { padding: 48px; text-align: center; color: var(--muted); }
  footer { padding: 0 32px 32px; color: var(--muted); font-size: 12px; }
</style>
</head>
<body>
<header>
  <h1>Lead Qualifier</h1>
  <span class="sub">live · refreshes every 15s</span>
</header>
<main>
  <section class="cards" id="cards"></section>
  <table>
    <thead>
      <tr><th>Score</th><th>Tier</th><th>Lead</th><th>Message</th><th>Next action</th></tr>
    </thead>
    <tbody id="rows"><tr><td colspan="5" class="empty">Loading…</td></tr></tbody>
  </table>
</main>
<footer>Deterministic rule engine + optional LLM enrichment.</footer>
<script>
const esc = (t) => String(t ?? "");
async function refresh() {
  const [leadsRes, statsRes] = await Promise.all([fetch("/leads?limit=50"), fetch("/stats")]);
  const leads = await leadsRes.json();
  const s = await statsRes.json();

  const cards = [
    ["Total", s.total], ["Hot", s.hot], ["Warm", s.warm],
    ["Cold", s.cold], ["Avg score", s.avg_score], ["Last 24h", s.last_24h],
  ];
  document.getElementById("cards").replaceChildren(...cards.map(([label, value]) => {
    const el = document.createElement("div");
    el.className = "card";
    const l = document.createElement("div"); l.className = "label"; l.textContent = label;
    const v = document.createElement("div"); v.className = "value"; v.textContent = value;
    el.append(l, v); return el;
  }));

  const rows = document.getElementById("rows");
  if (!leads.length) {
    rows.innerHTML = '<tr><td colspan="5" class="empty">No leads yet — POST one to /webhooks/lead</td></tr>';
    return;
  }
  rows.replaceChildren(...leads.map((lead) => {
    const tr = document.createElement("tr");
    const td = (content) => { const c = document.createElement("td"); c.append(content); return c; };

    const score = document.createElement("span"); score.className = "score";
    score.textContent = lead.score;
    const badge = document.createElement("span");
    badge.className = "badge " + lead.tier; badge.textContent = lead.tier.toUpperCase();

    const who = document.createElement("div");
    who.innerHTML = `<strong></strong><div class="muted"></div>`;
    who.querySelector("strong").textContent = lead.name;
    who.querySelector(".muted").textContent = lead.email;

    const msg = document.createElement("div"); msg.textContent = lead.summary || lead.message;

    tr.append(td(score), td(badge), td(who), td(msg), td(document.createTextNode(lead.next_action)));
    return tr;
  }));
}
refresh();
setInterval(refresh, 15000);
</script>
</body>
</html>
"""
