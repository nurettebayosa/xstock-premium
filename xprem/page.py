PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>xStock Premium: tokenized stocks vs the real thing</title>
<meta name="description" content="Live premium and discount of Solana xStocks against the US stock, corrected for the onchain dividend multiplier.">
<style>
:root{--bg:#0e1013;--panel:#161a1f;--line:#252b33;--text:#e7e9ec;--mute:#8b939e;--up:#4cc38a;--down:#ef6b5b;--accent:#e2b35a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1080px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:26px;margin:0 0 6px;letter-spacing:-.01em}.lede{color:var(--mute);margin:0 0 22px;max-width:70ch}
.bar{display:flex;gap:14px;flex-wrap:wrap;align-items:center;color:var(--mute);font-size:13px;margin-bottom:12px}
.pill{border:1px solid var(--line);border-radius:999px;padding:2px 10px}
.wrap{overflow-x:auto;border:1px solid var(--line);border-radius:10px;background:var(--panel)}
table{border-collapse:collapse;width:100%;min-width:820px}th,td{padding:10px 12px;text-align:right;white-space:nowrap}
th{font-size:12px;font-weight:600;color:var(--mute);border-bottom:1px solid var(--line);text-transform:uppercase;letter-spacing:.04em}
td:first-child,th:first-child{text-align:left}tbody tr{border-top:1px solid var(--line);cursor:pointer}tbody tr:hover,tbody tr.sel{background:#1c2128}
.tk{display:flex;gap:10px;align-items:center}.tk img{width:24px;height:24px;border-radius:50%}.tk small{color:var(--mute);display:block;font-size:12px}
.up{color:var(--up)}.down{color:var(--down)}.naive{color:var(--mute);text-decoration:line-through}.sig{color:var(--mute);font-size:13px;text-align:left;white-space:normal;min-width:220px}
.num{font-variant-numeric:tabular-nums}.prem{font-weight:600}td small{color:var(--mute);display:block;font-size:11px}
section{margin-top:28px}h2{font-size:17px;margin:0 0 8px}
.chart{border:1px solid var(--line);border-radius:10px;background:var(--panel);padding:14px}
svg{width:100%;height:240px;display:block}.legend{display:flex;gap:16px;color:var(--mute);font-size:12px;margin-top:6px}
.sw{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:-1px}
.note{color:var(--mute);font-size:14px;max-width:75ch}.note b{color:var(--text)}code{background:#1f242b;padding:1px 5px;border-radius:4px;font-size:13px}
a{color:var(--accent)}footer{margin-top:36px;color:var(--mute);font-size:13px}
</style></head><body><main>
<h1>xStock Premium</h1>
<p class="lede">How far each tokenized stock on Solana trades from the share it stands for. Prices are corrected for the
dividend multiplier stored onchain in the token itself, so the premium you see is the real one.</p>
<div class="bar"><span class="pill" id="sess">loading</span><span id="upd"></span><span id="src"></span></div>
<div class="wrap"><table><thead><tr><th>Token</th><th>Premium</th><th>Onchain</th><th>Fair value</th><th>Stock</th><th>Multiplier</th>
<th>Naive</th><th>Pool liquidity</th><th class="sig">What it means</th></tr></thead><tbody id="rows"></tbody></table></div>
<section><h2 id="htitle">Premium over the last 7 days</h2><div class="chart"><svg id="chart" viewBox="0 0 1000 240" preserveAspectRatio="none"></svg>
<div class="legend"><span><i class="sw" style="background:var(--accent)"></i>stock trading (regular, pre or post market)</span>
<span><i class="sw" style="background:#5a6470"></i>stock closed: drift from the last close</span></div></div></section>
<section><h2>Why the multiplier matters</h2><p class="note">xStocks reinvest dividends by raising a
<code>scaledUiAmountConfig</code> multiplier on the Token-2022 mint, so one token unit is worth slightly more than one share
and the gap grows each time a dividend is paid. Comparing the token price to the share price directly shows a premium that
is not there: SPYx can look close to <b>1% rich</b> that way, but against <b>share price × multiplier</b> it sits within a few
basis points. The multiplier also changes on a schedule (<code>newMultiplier</code> takes over at
<code>newMultiplierEffectiveTimestamp</code>), and this page switches to the new value at that exact second.</p>
<p class="note">Sources: onchain prices and hourly pool candles from the CoinGecko onchain API, multipliers read straight from
the mint accounts over Solana RPC, US stock prices including pre and post market from Yahoo Finance. JSON at
<a href="/api/premiums">/api/premiums</a> and <a href="/api/history/SPYx">/api/history/SPYx</a>. Not financial advice.</p></section>
<footer>Open source: <a href="https://github.com/nurettebayosa/xstock-premium">github.com/nurettebayosa/xstock-premium</a></footer>
</main><script>
const $=s=>document.querySelector(s);let sel="SPYx";
const usd=(v,d=2)=>v==null?"–":"$"+Number(v).toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});
const pct=v=>v==null?"–":(v>0?"+":"")+v.toFixed(2)+"%";
const big=v=>v>=1e6?"$"+(v/1e6).toFixed(2)+"M":"$"+Math.round(v/1e3)+"K";
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const SESS={regular:"US market open",pre:"US pre-market",post:"US after-hours",closed:"US market closed",unknown:"stock price unavailable"};
async function load(){
  try{const d=await (await fetch("/api/premiums")).json();
  const s=(d.rows.find(r=>r.session&&r.session!=="unknown")||{}).session||"unknown";
  $("#sess").textContent=SESS[s];$("#upd").textContent="updated "+new Date(d.updated_at*1000).toLocaleTimeString();
  $("#src").textContent="prices: "+d.price_source;
  $("#rows").innerHTML=d.rows.map(r=>{const nx=r.next_multiplier?`<small>next ${r.next_multiplier.multiplier.toFixed(5)} on ${new Date(r.next_multiplier.effective_at*1000).toLocaleDateString()}</small>`:"";
   return `<tr data-s="${esc(r.symbol)}" class="${r.symbol===sel?"sel":""}"><td><div class="tk">${r.image?`<img src="${esc(r.image)}" alt="">`:""}<div>${esc(r.symbol)}<small>${esc(r.ticker)}</small></div></div></td>
   <td class="num prem ${r.premium_pct>0?"up":"down"}">${pct(r.premium_pct)}</td><td class="num">${usd(r.onchain_price)}</td><td class="num">${usd(r.fair_price)}</td>
   <td class="num">${usd(r.ref_price)}</td><td class="num">${r.multiplier.toFixed(5)}${nx}</td>
   <td class="num naive">${r.multiplier!==1?pct(r.naive_premium_pct):""}</td><td class="num">${big(r.liquidity_usd||0)}<small><a href="https://jup.ag/swap/USDC-${esc(r.mint)}" target="_blank" rel="noopener" onclick="event.stopPropagation()">trade on Jupiter</a> · <a href="${esc(r.pool_url)}" target="_blank" rel="noopener" onclick="event.stopPropagation()">pools</a></small></td><td class="sig">${esc(r.signal)}</td></tr>`}).join("");
  document.querySelectorAll("#rows tr").forEach(tr=>tr.onclick=()=>{sel=tr.dataset.s;document.querySelectorAll("#rows tr").forEach(t=>t.classList.toggle("sel",t===tr));chart()});
  }catch(e){$("#sess").textContent="could not load, retrying"}
}
async function chart(){
  $("#htitle").textContent=sel+" premium over the last 7 days";const svg=$("#chart");svg.innerHTML="";
  let d;try{d=await (await fetch("/api/history/"+encodeURIComponent(sel))).json()}catch(e){return}
  const p=d.points||[];if(!p.length)return;const ys=p.map(q=>q.premium_pct);
  let lo=Math.min(...ys,-.5),hi=Math.max(...ys,.5);const W=Math.max(320,Math.round(svg.getBoundingClientRect().width)),H=240,pad=20,L=64;svg.setAttribute("viewBox",`0 0 ${W} ${H}`);
  const x=i=>L+i/(p.length-1)*(W-L-6),y=v=>pad+(hi-v)/(hi-lo)*(H-2*pad);let g="";
  for(const v of [hi,0,lo].map(v=>Math.round(v*100)/100)){g+=`<line x1="${L}" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="#252b33" ${v===0?"":'stroke-dasharray="4 6"'}/><text x="${L-8}" y="${y(v)+4}" text-anchor="end" fill="#8b939e" font-size="12">${v>0?"+":""}${v.toFixed(2)}%</text>`}
  const w=(W-L)/p.length+.5;p.forEach((q,i)=>{const y0=y(0),y1=y(q.premium_pct);g+=`<rect x="${x(i)-w/2}" y="${Math.min(y0,y1)}" width="${w}" height="${Math.max(1,Math.abs(y1-y0))}" fill="${q.live?"#e2b35a":"#5a6470"}"/>`});
  svg.innerHTML=g;
}
load().then(chart);setInterval(load,30000);
</script></body></html>"""
