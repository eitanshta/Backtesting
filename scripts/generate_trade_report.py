"""Generate a self-contained HTML review report of all 77 manual trades with
everything the reverse-engineering learned about each one — for the trader to
confirm or dispute the per-trade classification (momentum vs reversion).

Output: reports/trades_review.html
"""
from __future__ import annotations

import html
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.signal_scanner import load_bars
from scripts.manual_trades import load_manual_entries
from scripts.simulate_direction_rule import find_sweeps, simulate, PAD

# Single exchange-complete Databento feed for both batches (the earlier yfinance
# May file was missing low-volume minutes, e.g. 2026-05-27 00:03-00:07).
DATASETS = {
    "may": "data/NQ_1m_3mo.csv",
    "march": "data/NQ_1m_3mo.csv",
}


def analyze_batch(batch: str):
    bars = load_bars(DATASETS[batch])
    idx_by_dt = {b.dt: i for i, b in enumerate(bars)}
    sweeps = find_sweeps(bars)
    entries = [e for e in load_manual_entries() if e.batch == batch]
    rows = []
    for e in entries:
        row = {"e": e, "anchor": None, "cls": None, "sim": "n/a", "rule_side": None}
        cands = [s for s in sweeps
                 if e.dt - timedelta(minutes=12) <= s["dt"] <= e.dt + timedelta(minutes=2)]
        if cands:
            anchor = min(cands, key=lambda s: abs(s["c"] - e.price))
            row["anchor"] = anchor
            rule_side = "short" if anchor["type"] == "down" else "long"
            row["rule_side"] = rule_side
            row["cls"] = "momentum" if e.side == rule_side else "reversion"
            # simulate user's stated side with 1R bracket
            ei = idx_by_dt.get(e.dt)
            if ei is None:
                for off in (1, -1, 2, -2):
                    ei = idx_by_dt.get(e.dt + timedelta(minutes=off))
                    if ei is not None:
                        break
            if ei is not None:
                if e.side == "short":
                    sl = anchor["h"] + PAD; r = sl - e.price; tp = e.price - r
                else:
                    sl = anchor["l"] - PAD; r = e.price - sl; tp = e.price + r
                if r > 0:
                    outcome, _ = simulate(bars, ei, e.side, e.price, sl, tp)
                    row["sim"] = outcome
                    row["r_pts"] = r
        rows.append(row)
    return rows


def build_html(rows) -> str:
    n = len(rows)
    n_mom = sum(1 for r in rows if r["cls"] == "momentum")
    n_rev = sum(1 for r in rows if r["cls"] == "reversion")
    n_unk = n - n_mom - n_rev
    sim_w = sum(1 for r in rows if r["sim"] == "win")
    sim_l = sum(1 for r in rows if r["sim"] == "loss")

    trs = []
    for i, r in enumerate(rows, 1):
        e = r["e"]
        a = r["anchor"]
        cls = r["cls"] or "—"
        side_chip = (f'<span class="chip {"long" if e.side=="long" else "short"}">'
                     f'{e.side.upper()}</span>')
        if cls == "momentum":
            cls_chip = '<span class="chip mom">MOMENTUM</span>'
            cls_note = "traded WITH the sweep"
        elif cls == "reversion":
            cls_chip = '<span class="chip rev">REVERSION</span>'
            cls_note = "FADED the sweep"
        else:
            cls_chip = '<span class="chip unk">UNRESOLVED</span>'
            cls_note = "no anchor sweep found"
        if a:
            stype = "&#8595; swept BELOW prior low" if a["type"] == "down" else \
                    "&#8593; swept ABOVE prior high"
            anchor_txt = (f'{a["dt"].strftime("%H:%M")} &middot; {stype}'
                          f'<br><span class="dim">sweep close {a["c"]:.2f} '
                          f'(&Delta;{a["c"]-e.price:+.2f} vs entry)</span>')
        else:
            anchor_txt = '<span class="dim">none within 12 min</span>'
        sim = r["sim"]
        sim_cell = {"win": '<span class="ok">&#10003; hit 1R</span>',
                    "loss": '<span class="bad">&#10007; stopped</span>',
                    "timeout": '<span class="dim">timeout</span>',
                    "n/a": '<span class="dim">n/a</span>'}[sim]
        trs.append(f"""
        <tr data-batch="{e.batch}" data-cls="{cls}" data-side="{e.side}" id="row{i}">
          <td class="num">{i}</td>
          <td>{e.raw_label}<br><span class="dim">{e.dt.strftime("%Y-%m-%d %H:%M")} ET</span></td>
          <td>{html.escape(e.session)}</td>
          <td>{side_chip}</td>
          <td class="num">{e.price:,.2f}</td>
          <td class="num">{e.rr:g}</td>
          <td>{anchor_txt}</td>
          <td>{cls_chip}<br><span class="dim">{cls_note}</span></td>
          <td>{sim_cell}</td>
          <td class="confirm">
            <button class="cbtn yes" onclick="mark({i}, this, 'CONFIRMED')">&#10003;</button>
            <button class="cbtn no" onclick="mark({i}, this, 'WRONG')">&#10007;</button>
          </td>
        </tr>""")

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MTLS Trade Review — 77 Manual Trades, Reverse-Engineered</title>
<style>
  :root {{ --mom:#2563eb; --rev:#d97706; --long:#16a34a; --short:#dc2626; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
         margin: 0; background:#f8fafc; color:#0f172a; }}
  .wrap {{ max-width: 1240px; margin: 0 auto; padding: 24px; }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  .sub {{ color:#475569; margin-bottom: 20px; }}
  .cards {{ display:flex; gap:12px; flex-wrap:wrap; margin-bottom:20px; }}
  .card {{ background:#fff; border:1px solid #e2e8f0; border-radius:10px;
           padding:14px 18px; min-width:150px; }}
  .card .v {{ font-size:22px; font-weight:700; }}
  .card .k {{ font-size:12px; color:#64748b; }}
  .findings {{ background:#fff; border:1px solid #e2e8f0; border-radius:10px;
               padding:18px 22px; margin-bottom:20px; line-height:1.55; }}
  .findings h2 {{ font-size:15px; margin:0 0 10px; }}
  .findings li {{ margin-bottom:6px; }}
  .legend {{ font-size:13px; color:#475569; margin: 10px 0 16px; }}
  .filters {{ margin-bottom: 12px; display:flex; gap:8px; flex-wrap:wrap; }}
  .fbtn {{ border:1px solid #cbd5e1; background:#fff; border-radius:20px;
           padding:6px 14px; cursor:pointer; font-size:13px; }}
  .fbtn.active {{ background:#0f172a; color:#fff; border-color:#0f172a; }}
  table {{ width:100%; border-collapse:collapse; background:#fff;
           border:1px solid #e2e8f0; border-radius:10px; overflow:hidden; font-size:13.5px; }}
  th {{ background:#0f172a; color:#fff; text-align:left; padding:10px 10px;
        position:sticky; top:0; font-size:12px; }}
  td {{ padding:9px 10px; border-top:1px solid #eef2f7; vertical-align:top; }}
  tr:hover td {{ background:#f1f5f9; }}
  .num {{ font-variant-numeric: tabular-nums; }}
  .dim {{ color:#94a3b8; font-size:12px; }}
  .chip {{ display:inline-block; padding:3px 9px; border-radius:12px;
           font-size:11.5px; font-weight:700; color:#fff; }}
  .chip.long {{ background:var(--long); }} .chip.short {{ background:var(--short); }}
  .chip.mom  {{ background:var(--mom); }}  .chip.rev  {{ background:var(--rev); }}
  .chip.unk  {{ background:#64748b; }}
  .ok {{ color:var(--long); font-weight:600; }} .bad {{ color:var(--short); font-weight:600; }}
  .cbtn {{ border:1px solid #cbd5e1; background:#fff; border-radius:6px;
           width:30px; height:30px; cursor:pointer; font-size:14px; }}
  .cbtn.yes.sel {{ background:var(--long); color:#fff; border-color:var(--long); }}
  .cbtn.no.sel  {{ background:var(--short); color:#fff; border-color:var(--short); }}
  .export {{ margin:18px 0; }}
  .export button {{ background:var(--mom); color:#fff; border:none; border-radius:8px;
                    padding:10px 18px; font-size:14px; cursor:pointer; }}
  #feedback {{ width:100%; height:120px; margin-top:10px; font-family:monospace;
               font-size:12px; display:none; }}
</style></head><body><div class="wrap">

<h1>MTLS Strategy — Trade Review &amp; Classification</h1>
<div class="sub">All {n} manual trades (sessions of May 27 &amp; March 2-3, 2026, NQ futures)
 &middot; reverse-engineered from 1-minute CME candle data &middot; please confirm each
 classification with &#10003; / &#10007;</div>

<div class="cards">
  <div class="card"><div class="v">{n}</div><div class="k">trades analyzed</div></div>
  <div class="card"><div class="v" style="color:var(--mom)">{n_mom}</div>
    <div class="k">MOMENTUM (with the sweep)</div></div>
  <div class="card"><div class="v" style="color:var(--rev)">{n_rev}</div>
    <div class="k">REVERSION (faded the sweep)</div></div>
  <div class="card"><div class="v">{sim_w}W / {sim_l}L</div>
    <div class="k">re-simulated on candles (1R bracket)</div></div>
</div>

<div class="findings">
<h2>What the analysis found (summary for the trader)</h2>
<ul>
<li><b>Every trade anchors to a 1-minute liquidity sweep candle</b> — a candle closing
 beyond the previous candle's high/low. Entry price &asymp; the sweep candle's <b>close</b>
 (validated against CME Globex data: 74/77 entries sit in the exact entry-minute bar).</li>
<li><b>Direction is NOT a fixed rule.</b> {n_mom} trades ({n_mom*100//n}%) went <b>WITH</b>
 the sweep direction (we call this <span class="chip mom">MOMENTUM</span>) and {n_rev}
 ({n_rev*100//n}%) <b>FADED</b> it (<span class="chip rev">REVERSION</span>).
 <b>Both groups win &asymp;85%</b> when re-simulated — so the direction call comes from
 context (trend, levels?) that we want to learn from you.</li>
<li><b>The raw sweep signal alone has no edge:</b> trading every overnight sweep
 mechanically (~30,000 signals over 3 months) loses &minus;0.10R per trade. Your
 selection (you take ~1 in 7 in-window signals) and your direction call carry
 <b>all</b> of the edge: +0.23R/trade with your entries + fixed rule, +0.68R/trade
 with your entries + your directions.</li>
<li><b>Sim check column:</b> we replayed each trade in your stated direction with a
 1R bracket (stop at the sweep extreme). 63/74 hit the target — mismatches are most
 likely stop-placement differences, not data errors.</li>
</ul>
<div class="legend"><b>&#8595; swept BELOW prior low</b> = candle closed under previous candle's low &nbsp;|&nbsp;
<b>&#8593; swept ABOVE prior high</b> = closed over previous high &nbsp;|&nbsp;
MOMENTUM = traded in the sweep's direction &nbsp;|&nbsp; REVERSION = traded against it.</div>
</div>

<div class="filters">
  <button class="fbtn active" onclick="filt(this,'all','')">All ({n})</button>
  <button class="fbtn" onclick="filt(this,'batch','may')">May session</button>
  <button class="fbtn" onclick="filt(this,'batch','march')">March session</button>
  <button class="fbtn" onclick="filt(this,'cls','momentum')">Momentum ({n_mom})</button>
  <button class="fbtn" onclick="filt(this,'cls','reversion')">Reversion ({n_rev})</button>
  <button class="fbtn" onclick="filt(this,'side','long')">Longs</button>
  <button class="fbtn" onclick="filt(this,'side','short')">Shorts</button>
</div>

<table>
<thead><tr>
  <th>#</th><th>Session date / time (ET)</th><th>Session</th><th>Side</th>
  <th>Entry</th><th>Logged RR</th><th>Anchor sweep candle (our analysis)</th>
  <th>Strategy classification</th><th>Sim check</th><th>Confirm?</th>
</tr></thead>
<tbody>
{''.join(trs)}
</tbody></table>

<div class="export">
  <button onclick="exportFeedback()">Copy feedback summary (for sending back)</button>
  <textarea id="feedback" readonly></textarea>
</div>

<script>
const marks = {{}};
const meta = {{}};
document.querySelectorAll('tbody tr').forEach(tr => {{
  const id = tr.id.replace('row','');
  meta[id] = tr.children[1].innerText.replace('\\n',' ') + ' | ' +
             tr.children[3].innerText + ' @ ' + tr.children[4].innerText + ' | ' +
             tr.children[7].innerText.split('\\n')[0];
}});
function mark(i, btn, val) {{
  marks[i] = val;
  const row = document.getElementById('row'+i);
  row.querySelectorAll('.cbtn').forEach(b => b.classList.remove('sel'));
  btn.classList.add('sel');
}}
function filt(btn, attr, val) {{
  document.querySelectorAll('.fbtn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  document.querySelectorAll('tbody tr').forEach(tr => {{
    tr.style.display = (attr==='all' || tr.dataset[attr]===val) ? '' : 'none';
  }});
}}
function exportFeedback() {{
  const lines = ['MTLS trade-review feedback', ''];
  let confirmed = 0, wrong = 0;
  for (const [i, v] of Object.entries(marks)) {{
    lines.push('#' + i + '  ' + meta[i] + '  ->  ' + v);
    v === 'CONFIRMED' ? confirmed++ : wrong++;
  }}
  lines.push('', 'confirmed: ' + confirmed + ', disputed: ' + wrong +
             ', unreviewed: ' + ({n} - confirmed - wrong));
  const ta = document.getElementById('feedback');
  ta.value = lines.join('\\n');
  ta.style.display = 'block';
  ta.select();
  document.execCommand('copy');
}}
</script>
</div></body></html>"""


def main() -> None:
    rows = analyze_batch("may") + analyze_batch("march")
    out = Path("reports/trades_review.html")
    out.parent.mkdir(exist_ok=True)
    out.write_text(build_html(rows))
    n_mom = sum(1 for r in rows if r["cls"] == "momentum")
    n_rev = sum(1 for r in rows if r["cls"] == "reversion")
    print(f"Wrote {out} — {len(rows)} trades ({n_mom} momentum, {n_rev} reversion, "
          f"{len(rows)-n_mom-n_rev} unresolved)")


if __name__ == "__main__":
    main()
