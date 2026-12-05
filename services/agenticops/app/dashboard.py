from __future__ import annotations


DASHBOARD_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Idea Validator AgenticOps</title>
<style>
:root{font-family:Inter,system-ui,sans-serif;color:#17211b;background:#f2f6f3}*{box-sizing:border-box}
body{margin:0}.bar{background:#155b3b;color:white;padding:22px max(24px,5vw)}main{max-width:1200px;margin:auto;padding:32px 24px}
h1{margin:0;font-size:1.55rem}h2{font-size:1.05rem;margin:28px 0 12px}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.card,table{background:white;border:1px solid #dce4de;border-radius:12px}.card{padding:18px}.card span{display:block;color:#637068;font-size:.75rem;text-transform:uppercase}.card strong{font-size:1.55rem}
table{width:100%;border-collapse:separate;border-spacing:0;overflow:hidden}th,td{text-align:left;padding:11px 13px;border-bottom:1px solid #e7ece8;font-size:.85rem}th{background:#e8f0ea}.ok{color:#247751}.bad{color:#a83b32}
@media(max-width:760px){.grid{grid-template-columns:repeat(2,1fr)}table{display:block;overflow-x:auto}}
</style></head><body><header class="bar"><h1>Idea Validator AgenticOps</h1></header><main>
<div class="grid" id="metrics"></div><h2>Active alerts</h2><div id="alerts"></div>
<h2>Recent runs</h2><table><thead><tr><th>Run</th><th>Service</th><th>Status</th><th>Steps</th><th>Cost</th><th>Latency</th></tr></thead><tbody id="runs"></tbody></table>
<h2>Model evaluations</h2><table><thead><tr><th>Evaluation</th><th>Model</th><th>Dataset</th><th>Passed</th></tr></thead><tbody id="evals"></tbody></table>
</main><script>
const esc=v=>String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function load(){const [m,a,r,e]=await Promise.all(['/metrics.json','/alerts','/runs?limit=20','/evaluations?limit=20'].map(x=>fetch(x).then(y=>y.json())));
const cards=[['Runs',m.runs_total],['Events',m.events_total],['Errors',m.errors_total],['Cost','$'+Number(m.cost_usd_total).toFixed(4)],['Tool calls',m.tool_calls_total],['Approvals',m.approvals_total],['Cache hits',m.cache_hits_total],['Retries',m.retries_total],['Scorer fallbacks',m.scorer_fallbacks_total]];
document.querySelector('#metrics').innerHTML=cards.map(x=>`<div class="card"><span>${esc(x[0])}</span><strong>${esc(x[1])}</strong></div>`).join('');
document.querySelector('#alerts').innerHTML=a.length?a.map(x=>`<p class="bad">${esc(x.code)}: ${esc(x.message)}</p>`).join(''):'<p class="ok">No active threshold alerts.</p>';
document.querySelector('#runs').innerHTML=r.map(x=>`<tr><td>${esc(x.run_id)}</td><td>${esc(x.service)}</td><td class="${x.status==='completed'?'ok':'bad'}">${esc(x.status)}</td><td>${x.steps}</td><td>$${Number(x.cost_usd).toFixed(4)}</td><td>${x.latency_ms} ms</td></tr>`).join('');
document.querySelector('#evals').innerHTML=e.map(x=>`<tr><td>${esc(x.evaluation_id)}</td><td>${esc(x.model)}</td><td>${esc(x.dataset_version)}</td><td class="${x.passed?'ok':'bad'}">${x.passed?'yes':'no'}</td></tr>`).join('');}
load().catch(e=>document.querySelector('#alerts').innerHTML=`<p class="bad">${esc(e.message)}</p>`);
</script></body></html>"""
