"""Live trade view — a lean, browser-based dashboard for a RUNNING paper trader.

Reads the trader's append-only logs READ-ONLY (never touches the trading path),
so it's safe to launch against a live session. Serves a single self-contained
HTML page (TradingView lightweight-charts via CDN) that auto-refreshes:

  * candlestick chart of the tracked index (last X candles)
  * order dots ON the chart:
        white  = order sent / resting in backlog   (armed -> entry @ line)
        green  = order filled                       (FILL/OPEN @ entry)
        blue   = position closed                    (EXIT/TRADE @ exit_px)
  * live positions table below: side / entry / stop / tp / status / PnL (R)
  * session header: cumulative R, # trades, win-rate, vol24

Works for BOTH traders (same JSONL event vocabulary):
  * paper_bot  -> runs/paper      (DEFAULT)   candles parsed from `bar` events
  * paper_sim  -> runs/paper_sim              candles from bars-YYYYMMDD.csv

Usage:
  .venv/bin/python scripts/live_view.py                      # watch runs/paper
  .venv/bin/python scripts/live_view.py --dir runs/paper_sim # watch the sim
  .venv/bin/python scripts/live_view.py --candles 240 --port 8799
"""
from __future__ import annotations

import argparse
import bisect
import csv
import glob
import json
import re
import threading
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")

# setup=amber (watching a breakout), white=order, green=filled, blue=closed.
DOT_COLORS = {"setup": "#e3b341", "new": "#f4f4f4",
              "filled": "#26d07c", "closed": "#3b9bff"}

_BAR_RE = re.compile(r"O=([-\d.]+)\s+H=([-\d.]+)\s+L=([-\d.]+)\s+C=([-\d.]+)")
_HHMM_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})")
_SYM_RE = re.compile(r"—\s*([A-Z0-9]{2,12})")


# --------------------------------------------------------------- time helpers
def _wall_epoch(dt_naive_et: datetime) -> int:
    """ET wall-clock -> epoch seconds, encoded so the chart's UTC axis DISPLAYS
    the ET wall time. (We treat the naive ET datetime as if it were UTC.)"""
    return int(dt_naive_et.replace(tzinfo=timezone.utc).timestamp())


def _ts_to_et_naive(iso: str) -> datetime | None:
    try:
        d = datetime.fromisoformat(iso)
    except Exception:
        return None
    if d.tzinfo is not None:
        d = d.astimezone(ET).replace(tzinfo=None)
    return d


# ------------------------------------------------------------------- file I/O
def _latest(d: Path, pattern: str) -> Path | None:
    files = sorted(d.glob(pattern))
    return files[-1] if files else None


def _read_events(path: Path | None) -> list[dict]:
    if not path or not path.exists():
        return []
    out = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:                       # skip a half-written final line gracefully
                out.append(json.loads(line))
            except Exception:
                continue
    return out


def _candles_from_csv(path: Path) -> list[dict]:
    out = []
    with path.open(newline="") as f:
        r = csv.reader(f)
        header = next(r, None)
        for row in r:
            if len(row) < 5:
                continue
            try:
                dt = datetime.fromisoformat(row[0])
                o, h, l, c = float(row[1]), float(row[2]), float(row[3]), float(row[4])
            except Exception:
                continue
            out.append({"time": _wall_epoch(dt), "open": o, "high": h,
                        "low": l, "close": c})
    return out


def _candles_from_events(events: list[dict]) -> list[dict]:
    """paper_bot has no bars CSV — reconstruct candles from its `bar` events.
    The bar's minute lives in the msg (HH:MM); the date comes from the event ts."""
    out = []
    for e in events:
        if e.get("kind") != "bar":
            continue
        msg = e.get("msg", "")
        m = _BAR_RE.search(msg)
        hm = _HHMM_RE.match(msg)
        ets = _ts_to_et_naive(e.get("ts", ""))
        if not (m and hm and ets):
            continue
        dt = ets.replace(hour=int(hm.group(1)), minute=int(hm.group(2)),
                         second=0, microsecond=0)
        o, h, l, c = (float(m.group(1)), float(m.group(2)),
                      float(m.group(3)), float(m.group(4)))
        out.append({"time": _wall_epoch(dt), "open": o, "high": h,
                    "low": l, "close": c})
    return out


def _dedupe_sorted(candles: list[dict]) -> list[dict]:
    by_t = {c["time"]: c for c in candles}      # last write wins per minute
    return [by_t[t] for t in sorted(by_t)]


# --------------------------------------------------------------- state builder
def _instrument(events: list[dict], fallback: str) -> str:
    for e in reversed(events):
        if e.get("kind") == "startup":
            m = _SYM_RE.search(e.get("msg", ""))
            if m:
                return m.group(1)
    return fallback


def _snap(epoch: int, candle_epochs: list[int]) -> int | None:
    """Snap a dot's time to the nearest candle so the marker lands on a bar."""
    if not candle_epochs:
        return None
    i = bisect.bisect_left(candle_epochs, epoch)
    if i == 0:
        return candle_epochs[0]
    if i >= len(candle_epochs):
        return candle_epochs[-1]
    lo, hi = candle_epochs[i - 1], candle_epochs[i]
    return lo if (epoch - lo) <= (hi - epoch) else hi


def build_state(directory: Path, n: int) -> dict:
    events_all = _read_events(_latest(directory, "events-*.jsonl"))

    # Scope to the CURRENT run. The runner appends to one file per day, so a
    # restart (or a different instrument) leaves stale setups/positions from the
    # prior run in the same file. The last "sim loop started" marks this run's
    # start; reconnects don't re-emit it, so a mid-session reconnect is kept.
    events = events_all
    for i in range(len(events_all) - 1, -1, -1):
        ev = events_all[i]
        if ev.get("kind") == "run" and "sim loop started" in ev.get("msg", ""):
            events = events_all[i:]
            break

    bars_csv = _latest(directory, "bars-*.csv")
    candles = _candles_from_csv(bars_csv) if bars_csv else []
    if not candles:
        candles = _candles_from_events(events)
    candles = _dedupe_sorted(candles)[-n:]
    candle_epochs = [c["time"] for c in candles]
    window_lo = candle_epochs[0] if candle_epochs else None
    last_close = candles[-1]["close"] if candles else None

    # Walk events chronologically: dots, the live position, closed trades.
    dots: list[dict] = []
    plan: dict | None = None          # last armed plan (carries stop/tp/r to a fill)
    pos: dict | None = None
    pending_setup: dict | None = None  # a sweep we're tracking, pre-breakout
    trades: list[dict] = []
    vol24 = None
    last_ts = None

    def add_dot(ts, price, typ, text, detail=None):
        ets = _ts_to_et_naive(ts)
        if ets is None or price is None:
            return
        det = {"_color": DOT_COLORS.get(typ, "#ccc"),
               "time": ets.strftime("%m-%d %H:%M"), **(detail or {})}
        dots.append({"epoch": _wall_epoch(ets), "price": float(price),
                     "type": typ, "text": text, "detail": det})

    def hm(s):                              # dt-string -> "HH:MM" (ET), or None
        d = _ts_to_et_naive(s or "")
        return d.strftime("%H:%M") if d else None

    for e in events:
        kind = e.get("kind")
        ts = e.get("ts", "")
        if ts:
            last_ts = ts
        if e.get("vol24") is not None:
            vol24 = e["vol24"]

        # Place markers at the BAR time the event belongs to (dt/fill_dt/exit_dt),
        # NOT the wall-clock log time `ts`. On a delayed/polled feed `ts` can lag
        # the bar by many minutes, which would snap the marker onto the wrong
        # (latest) candle. Fall back to `ts` only if no bar time was recorded.
        bt = lambda *ks: next((e[k] for k in ks if e.get(k)), ts)

        if kind == "setup":
            line = e.get("line")
            pending_setup = {"side": e.get("side"), "line": line,
                             "ext": e.get("ext"), "since": bt("dt")}
            add_dot(bt("dt"), line, "setup", f"setup {e.get('side','')}",
                    {"kind": "Setup — tracking breakout", "side": e.get("side"),
                     "level": line, "ext": e.get("ext")})

        elif kind in ("armed", "order"):
            line = e.get("line")
            if e.get("stop") is not None:
                plan = {"side": e.get("side"), "line": line, "stop": e.get("stop"),
                        "tp": e.get("tp"), "r": e.get("r"),
                        "setup_dt": e.get("setup_dt"), "breakout_dt": e.get("breakout_dt"),
                        "stop_dt": e.get("stop_dt")}
            pending_setup = None          # breakout fired -> order placed
            if kind == "armed" and line is not None:
                add_dot(bt("dt"), line, "new", f"order {e.get('side','')} @ {line}",
                        {"kind": "Order placed (resting)", "side": e.get("side"),
                         "level": line, "stop": e.get("stop"), "tp": e.get("tp"),
                         "r": e.get("r")})

        elif kind in ("FILL", "OPEN"):
            entry = e.get("fill_px", e.get("entry"))
            side = e.get("side") or (plan or {}).get("side")
            src = plan or {}
            pos = {"side": side, "entry": entry,
                   "stop": e.get("stop", src.get("stop")),
                   "tp": e.get("tp", src.get("tp")),
                   "r": e.get("r", src.get("r")), "fill_ts": bt("fill_dt", "dt"),
                   "setup_dt": e.get("setup_dt") or src.get("setup_dt"),
                   "breakout_dt": e.get("breakout_dt") or src.get("breakout_dt"),
                   "stop_dt": e.get("stop_dt") or src.get("stop_dt")}
            pending_setup = None
            add_dot(bt("fill_dt", "dt"), entry, "filled", f"fill {side or ''} @ {entry}",
                    {"kind": "Filled — position open", "side": side, "entry": entry,
                     "stop": pos["stop"], "tp": pos["tp"], "r": pos["r"]})

        elif kind in ("EXIT", "TRADE"):
            exit_px = e.get("exit_px")
            xkind = e.get("exit_kind", "")
            rr = e.get("rr", e.get("realized_r"))
            base = pos or {}
            trades.append({
                "side": base.get("side") or e.get("side"),
                "entry": base.get("entry") or e.get("entry"),
                "stop": base.get("stop") or e.get("stop"),
                "tp": base.get("tp") or e.get("tp"),
                "exit_px": exit_px, "exit_kind": xkind,
                "rr": rr, "outcome": e.get("outcome", ""), "ts": ts,
                "setup_dt": e.get("setup_dt") or base.get("setup_dt"),
                "breakout_dt": e.get("breakout_dt") or base.get("breakout_dt"),
                "stop_dt": e.get("stop_dt") or base.get("stop_dt"),
                "fill_dt": e.get("fill_dt") or base.get("fill_ts"),
                "exit_dt": e.get("exit_dt")})
            add_dot(bt("exit_dt", "dt"), exit_px, "closed",
                    f"{xkind} {rr:+.2f}R".strip() if isinstance(rr, (int, float))
                    else f"{xkind}",
                    {"kind": "Closed", "side": base.get("side") or e.get("side"),
                     "exit_kind": xkind, "exit_px": exit_px, "rr": rr,
                     "outcome": e.get("outcome", "")})
            pos = None
            pending_setup = None

        elif kind == "flatten":
            pos = None
            pending_setup = None

        elif kind in ("reset", "pending_replaced", "replaced", "skipped",
                      "gated", "rejected"):
            pending_setup = None          # no longer tracking that breakout

    # Live position: unrealized R off the latest close + bars held.
    position = None
    if pos and pos.get("entry") is not None:
        sgn = 1 if pos.get("side") == "long" else -1
        r = pos.get("r") or 0
        unreal = (sgn * (last_close - pos["entry"]) / r) if (r and last_close) else None
        held = None
        fts = _ts_to_et_naive(pos.get("fill_ts", ""))
        if fts and candle_epochs:
            held = sum(1 for ep in candle_epochs if ep >= _wall_epoch(fts))
        position = {**pos, "unreal_r": unreal, "bars_held": held,
                    "last_close": last_close,
                    "setup_t": hm(pos.get("setup_dt")),
                    "break_t": hm(pos.get("breakout_dt")),
                    "swing_t": hm(pos.get("stop_dt")),
                    "fill_t": hm(pos.get("fill_ts"))}

    # Active breakout we're currently tracking (sweep seen, not yet armed/filled).
    active_setup = None
    if pending_setup and pos is None and pending_setup.get("line") is not None:
        sdt = _ts_to_et_naive(pending_setup.get("since", ""))
        sep = _wall_epoch(sdt) if sdt else None
        if window_lo is None or (sep is not None and sep >= window_lo - 3600):
            active_setup = {"side": pending_setup["side"],
                            "line": pending_setup["line"],
                            "ext": pending_setup.get("ext"),
                            "since": sdt.strftime("%H:%M") if sdt else None,
                            "setup_t": sdt.strftime("%H:%M") if sdt else None}

    # Markers: snap each dot onto a candle, drop dots before the visible window.
    SHAPE = {"setup": "square"}                  # others default to circle
    ABOVE = {"setup", "new"}                     # placed above the bar
    markers = []
    for d in dots:
        if window_lo is not None and d["epoch"] < window_lo - 90:
            continue
        t = _snap(d["epoch"], candle_epochs)
        if t is None:
            continue
        markers.append({
            "time": t,
            "position": "aboveBar" if d["type"] in ABOVE else "belowBar",
            "shape": SHAPE.get(d["type"], "circle"),
            "color": DOT_COLORS[d["type"]],
            "text": d["text"],
            "detail": d["detail"],
        })
    markers.sort(key=lambda m: (m["time"], m["position"]))

    # Session roll-up.
    rs = [t["rr"] for t in trades if isinstance(t.get("rr"), (int, float))]
    wins = sum(1 for v in rs if v > 0)
    decided = sum(1 for v in rs if v != 0)
    session = {
        "realized_r": round(sum(rs), 2) if rs else 0.0,
        "n_trades": len(trades),
        "win_rate": round(wins / decided * 100) if decided else None,
        "vol24": vol24,
    }

    # Staleness (real clock vs last event) — flags a stopped/hung bot.
    stale = None
    if last_ts:
        d = datetime.fromisoformat(last_ts)
        now = datetime.now(d.tzinfo) if d.tzinfo else datetime.now()
        stale = int((now - d).total_seconds())

    return {
        "instrument": _instrument(events_all, directory.name),
        "dir": str(directory),
        "candles": candles,
        "markers": markers,
        "active_setup": active_setup,
        "position": position,
        "trades": [{**t, "setup_t": hm(t.get("setup_dt")),
                    "break_t": hm(t.get("breakout_dt")),
                    "swing_t": hm(t.get("stop_dt")),
                    "fill_t": hm(t.get("fill_dt")),
                    "exit_t": hm(t.get("exit_dt"))}
                   for t in trades[-30:][::-1]],   # most-recent first
        "session": session,
        "stale_seconds": stale,
        "generated_at": datetime.now(ET).strftime("%H:%M:%S ET"),
        "n": n,
    }


# ----------------------------------------------------------------- HTTP server
PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Live Trade View</title>
<script src="https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js"></script>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin:0; background:#0d1117; color:#e6edf3; font:14px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace; }
  header { display:flex; align-items:center; gap:18px; padding:10px 16px; border-bottom:1px solid #21262d; flex-wrap:wrap; }
  .sym { font-size:18px; font-weight:700; letter-spacing:.5px; }
  .big { font-size:22px; font-weight:700; }
  .pos { color:#26d07c; } .neg { color:#f0506e; } .muted { color:#7d8590; }
  .pill { padding:2px 8px; border:1px solid #30363d; border-radius:999px; font-size:12px; }
  .live { display:inline-flex; align-items:center; gap:6px; }
  .dot { width:9px;height:9px;border-radius:50%; display:inline-block; }
  .blink { animation: b 1.6s infinite; } @keyframes b { 50%{opacity:.25;} }
  .legend { display:flex; gap:14px; margin-left:auto; font-size:12px; }
  .legend span { display:inline-flex; align-items:center; gap:5px; }
  .sq { border-radius:2px; }
  #chartwrap { position:relative; width:100%; height:58vh; }
  #chart { width:100%; height:100%; }
  #tip { position:absolute; display:none; z-index:5; pointer-events:none;
         max-width:230px; background:#0b0f14ee; border:1px solid #30363d;
         border-radius:6px; padding:8px 10px; font-size:12px;
         box-shadow:0 4px 18px #000a; }
  .tiphead { font-weight:700; margin-bottom:4px; }
  #tip .tk { color:#7d8590; display:inline-block; min-width:62px; }
  .tipsep { height:1px; background:#21262d; margin:6px 0; }
  section { padding:10px 16px; }
  h2 { font-size:12px; text-transform:uppercase; letter-spacing:1px; color:#7d8590; margin:0 0 8px; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th,td { text-align:right; padding:6px 10px; border-bottom:1px solid #1c2128; white-space:nowrap; }
  th:first-child,td:first-child { text-align:left; }
  th { color:#7d8590; font-weight:600; }
  tr.open td { background:#10202a; }
  tr.watch td { background:#211d0c; }
  .sub { color:#7d8590; font-size:11px; line-height:1.15; margin-top:1px; }
  .tag { padding:1px 7px; border-radius:4px; font-size:11px; font-weight:700; }
  .long { background:#0f3d2e; color:#3fd089; } .short { background:#3d1620; color:#ff7a90; }
  .open-tag { background:#143a52; color:#5bc0ff; }
  .watch-tag { background:#3a3413; color:#e3b341; }
  .empty { color:#7d8590; padding:14px 0; }
</style></head>
<body>
<header>
  <span class="sym" id="sym">—</span>
  <span class="big" id="sessionR">—</span>
  <span class="muted" id="sessionMeta"></span>
  <span class="muted" id="vol"></span>
  <span class="legend">
    <span><i class="dot sq" style="background:#e3b341"></i>setup</span>
    <span><i class="dot" style="background:#f4f4f4"></i>order</span>
    <span><i class="dot" style="background:#26d07c"></i>filled</span>
    <span><i class="dot" style="background:#3b9bff"></i>closed</span>
  </span>
  <span class="live">
    <i class="dot blink" id="liveDot" style="background:#26d07c"></i>
    <span class="muted" id="updated"></span>
  </span>
  <select id="nsel" class="pill" style="background:#0d1117;color:#e6edf3;">
    <option value="60">60</option><option value="120" selected>120</option>
    <option value="240">240</option><option value="480">480</option>
  </select>
</header>
<div id="chartwrap"><div id="chart"></div><div id="tip"></div></div>
<section>
  <h2>Positions &amp; Trades</h2>
  <table id="postable">
    <thead><tr><th>Side</th><th>Setup</th><th>Break</th><th>Entry</th>
      <th>SL (swing)</th><th>TP</th><th>Exit</th><th>R</th><th>Status</th></tr></thead>
    <tbody id="posbody"></tbody>
  </table>
  <div class="empty" id="emptymsg" style="display:none">No trades yet this session.</div>
</section>
<script>
const POLL_MS = 5000;
let chart, series, plines = [], firstFit = true;
let N = 120;
let detailsByTime = new Map();

function el(id){ return document.getElementById(id); }
function fnum(x){ return (x===null||x===undefined||isNaN(x)) ? "—" : (+x).toFixed(2); }
function sgnR(x){ return (x===null||x===undefined||isNaN(x)) ? "—" : (x>=0?"+":"")+(+x).toFixed(2)+"R"; }
function cls(x){ return x>0?"pos":(x<0?"neg":"muted"); }

function init(){
  const c = el("chart");
  chart = LightweightCharts.createChart(c, {
    width: c.clientWidth, height: c.clientHeight,
    layout:{ background:{color:"#0d1117"}, textColor:"#9aa4af" },
    grid:{ vertLines:{color:"#161b22"}, horzLines:{color:"#161b22"} },
    rightPriceScale:{ borderColor:"#21262d" },
    timeScale:{ borderColor:"#21262d", timeVisible:true, secondsVisible:false },
    crosshair:{ mode: 0 },
  });
  series = chart.addCandlestickSeries({
    upColor:"#26d07c", downColor:"#f0506e", borderVisible:false,
    wickUpColor:"#26d07c", wickDownColor:"#f0506e",
  });
  new ResizeObserver(()=>chart.applyOptions({width:c.clientWidth,height:c.clientHeight})).observe(c);
  el("nsel").addEventListener("change", e=>{ N=+e.target.value; firstFit=true; refresh(); });

  const tip = el("tip"), wrap = el("chartwrap");
  chart.subscribeCrosshairMove(param=>{
    if (!param.point || param.time===undefined || !detailsByTime.has(param.time)){
      tip.style.display="none"; return;
    }
    tip.innerHTML = detailsByTime.get(param.time).map(fmtDetail).join('<div class="tipsep"></div>');
    tip.style.display="block";
    let x = param.point.x + 14, y = param.point.y + 14;
    if (x + tip.offsetWidth  > wrap.clientWidth)  x = param.point.x - tip.offsetWidth - 14;
    if (y + tip.offsetHeight > wrap.clientHeight) y = wrap.clientHeight - tip.offsetHeight - 6;
    tip.style.left = Math.max(4,x)+"px";
    tip.style.top  = Math.max(4,y)+"px";
  });

  refresh();
  setInterval(refresh, POLL_MS);
}

function fmtDetail(d){
  let rows = "";
  const add=(k,v)=>{ if(v!==undefined&&v!==null&&v!=="")
    rows += `<div><span class="tk">${k}</span>${v}</div>`; };
  add("side",   d.side ? d.side.toUpperCase() : null);
  add("level",  d.level!=null?fnum(d.level):null);
  add("entry",  d.entry!=null?fnum(d.entry):null);
  add("stop",   d.stop!=null?fnum(d.stop):null);
  add("tp",     d.tp!=null?fnum(d.tp):null);
  add("R (pts)",d.r!=null?fnum(d.r):null);
  add("sweep",  d.ext!=null?fnum(d.ext):null);
  add("exit",   d.exit_px!=null?fnum(d.exit_px):null);
  add("via",    d.exit_kind);
  add("result", d.rr!=null?sgnR(d.rr):null);
  add("at",     d.time);
  return `<div class="tiphead" style="color:${d._color||'#e6edf3'}">${d.kind||'event'}</div>${rows}`;
}

async function refresh(){
  let s;
  try { s = await (await fetch("/api/state?n="+N, {cache:"no-store"})).json(); }
  catch(e){ el("liveDot").style.background="#f0506e"; return; }

  series.setData(s.candles);
  detailsByTime = new Map();
  for (const m of s.markers){
    if (!detailsByTime.has(m.time)) detailsByTime.set(m.time, []);
    detailsByTime.get(m.time).push(m.detail);
  }
  series.setMarkers(s.markers.map(({time,position,shape,color,text})=>
    ({time,position,shape,color,text})));

  plines.forEach(p=>series.removePriceLine(p)); plines = [];
  const mk=(price,color,title,style)=> price!=null && plines.push(
    series.createPriceLine({price, color, lineWidth:1, lineStyle:style,
      axisLabelVisible:true, title}));
  if (s.position){
    const p = s.position;
    mk(p.entry, "#c9d1d9", "ENTRY", 0);
    mk(p.stop,  "#f0506e", "STOP", 2);
    mk(p.tp,    "#26d07c", "TP", 2);
  }
  if (s.active_setup){
    mk(s.active_setup.line, "#e3b341",
       "BREAKOUT "+(s.active_setup.side||"").toUpperCase(), 2);
  }
  if (firstFit && s.candles.length){ chart.timeScale().fitContent(); firstFit=false; }

  // header
  el("sym").textContent = s.instrument + "  ·  " + s.dir.split("/").pop();
  const R = s.session.realized_r;
  const re_ = el("sessionR"); re_.textContent = sgnR(R);
  re_.className = "big " + cls(R);
  const wr = s.session.win_rate==null ? "" : "  ·  "+s.session.win_rate+"% W";
  el("sessionMeta").textContent = s.session.n_trades + " trades" + wr;
  el("vol").textContent = s.session.vol24!=null ? "vol24 "+fnum(s.session.vol24) : "";
  el("updated").textContent = "updated "+s.generated_at;
  const stale = s.stale_seconds;
  el("liveDot").style.background = (stale!=null && stale>180) ? "#d29922" : "#26d07c";
  el("liveDot").title = stale!=null ? stale+"s since last event" : "";

  renderPositions(s);
}

function tcell(main, sub){
  return `<td>${main}${sub?`<div class="sub">${sub}</div>`:""}</td>`;
}

function row(t, isOpen){
  const sd = (t.side||"").toLowerCase();
  const sideTag = `<span class="tag ${sd}">${(t.side||"?").toUpperCase()}</span>`;
  let rcell, status, exitMain, exitSub;
  if (isOpen){
    rcell = `<span class="${cls(t.unreal_r)}">${sgnR(t.unreal_r)}</span>`;
    const held = t.bars_held!=null ? ` ${t.bars_held}b` : "";
    status = `<span class="tag open-tag">OPEN${held}</span>`;
    exitMain = fnum(t.last_close); exitSub = "now";
  } else {
    rcell = `<span class="${cls(t.rr)}">${sgnR(t.rr)}</span>`;
    status = t.exit_kind || t.outcome || "closed";
    exitMain = fnum(t.exit_px); exitSub = t.exit_t || "";
  }
  const risk = (t.stop!=null && t.entry!=null && !isNaN(t.stop) && !isNaN(t.entry))
    ? "R "+Math.abs(t.entry-t.stop).toFixed(2)+"pt" : "";
  return `<tr class="${isOpen?'open':''}">
    <td>${sideTag}</td>
    ${tcell(t.setup_t||"—")}
    ${tcell(t.break_t||"—")}
    ${tcell(fnum(t.entry), t.fill_t)}
    ${tcell(fnum(t.stop), t.swing_t)}
    ${tcell(fnum(t.tp), risk)}
    ${tcell(exitMain, exitSub)}
    <td>${rcell}</td><td>${status}</td></tr>`;
}

function watchRow(w){
  const sd = (w.side||"").toLowerCase();
  const sideTag = `<span class="tag ${sd}">${(w.side||"?").toUpperCase()}</span>`;
  return `<tr class="watch">
    <td>${sideTag}</td>
    ${tcell(w.setup_t||w.since||"—")}
    ${tcell("—")}
    ${tcell(fnum(w.line), "level")}
    ${tcell("—")}${tcell("—")}${tcell("—")}
    <td>—</td><td><span class="tag watch-tag">WATCHING</span></td></tr>`;
}

function renderPositions(s){
  const body = el("posbody"); let html = "";
  if (s.active_setup) html += watchRow(s.active_setup);
  if (s.position) html += row(s.position, true);
  for (const t of s.trades) html += row(t, false);
  body.innerHTML = html;
  const any = s.active_setup || s.position || s.trades.length;
  el("emptymsg").style.display = any ? "none" : "block";
}
init();
</script>
</body></html>
"""


class Handler(BaseHTTPRequestHandler):
    directory: Path = Path("runs/paper")
    default_n: int = 120

    def log_message(self, *a):          # keep the console clean
        pass

    def _send(self, code, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        elif parsed.path == "/api/state":
            q = parse_qs(parsed.query)
            try:
                n = max(10, min(2000, int(q.get("n", [self.default_n])[0])))
            except Exception:
                n = self.default_n
            try:
                body = json.dumps(build_state(self.directory, n)).encode()
                self._send(200, body, "application/json")
            except Exception as e:
                self._send(500, json.dumps({"error": str(e)}).encode(),
                           "application/json")
        else:
            self._send(404, b"not found", "text/plain")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default="runs/paper",
                    help="log directory to watch (default: runs/paper). "
                         "Use runs/paper_sim for the self-sim.")
    ap.add_argument("--candles", type=int, default=120,
                    help="default number of candles to show (X)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--no-open", action="store_true", help="don't auto-open a browser")
    args = ap.parse_args()

    directory = Path(args.dir)
    if not directory.exists():
        ap.error(f"--dir {directory} does not exist")

    Handler.directory = directory
    Handler.default_n = args.candles

    url = f"http://{args.host}:{args.port}/"
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Live trade view  →  {url}")
    print(f"  watching: {directory}    (read-only; safe against a live bot)")
    print("  Ctrl-C to stop.")
    if not args.no_open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nbye.")
        srv.shutdown()


if __name__ == "__main__":
    main()
