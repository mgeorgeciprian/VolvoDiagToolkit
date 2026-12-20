"""Phone-shaped dashboard, served at /app.

A separate page over the same JSON endpoints as the desktop dashboard (/meta,
/params, /select, /data, /dtc, /config, /bus): a home screen, gauges, a live
parameter list, trouble codes and the car's identity/configuration, with a
bottom navigation bar. Read-only: it has no "clear codes" control.
"""

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Volvo Diag</title>
<style>
:root{
  color-scheme:dark;
  --bg:#0e1317; --card:#182028; --card2:#131a21; --line:#2a3540;
  --text:#e8eef2; --muted:#93a1ad; --dim:#62707c;
  --accent:#3d8bfd; --accent-soft:rgba(61,139,253,.16);
  --ok:#4fbf7a; --warn:#e0a13c; --bad:#ff8a80;
  --mono:ui-monospace,"Roboto Mono",Menlo,Consolas,monospace;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;height:100%}
body{background:var(--bg);color:var(--text);
  font:15px/1.45 system-ui,-apple-system,Roboto,"Segoe UI",sans-serif;
  -webkit-font-smoothing:antialiased;overscroll-behavior:none}
#app{max-width:640px;margin:0 auto;min-height:100%;
  padding:0 16px calc(84px + env(safe-area-inset-bottom))}
header{position:sticky;top:0;z-index:5;background:var(--bg);
  padding:calc(14px + env(safe-area-inset-top)) 0 12px;display:flex;align-items:center;gap:10px}
header h1{font-size:20px;font-weight:700;margin:0;flex:1;min-width:0;
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.chip{font-size:12px;font-weight:600;color:var(--muted);border:1px solid var(--line);
  border-radius:999px;padding:4px 10px;white-space:nowrap}
.chip.demo{color:var(--warn);border-color:var(--warn)}
.screen{display:none}
.screen.on{display:block}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px}
.card+.card,.card+.grid,.grid+.card,.card+.btn,.btn+.card{margin-top:12px}
.lbl{font-size:12px;font-weight:700;letter-spacing:.08em;color:var(--muted);text-transform:uppercase}
.muted{color:var(--muted)}
.small{font-size:13px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}
/* home */
.status{display:flex;align-items:center;gap:12px}
.dot{width:12px;height:12px;border-radius:50%;background:var(--ok);flex:none}
.dot.off{background:var(--bad)}
.status .t{font-weight:600}
.tile{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;
  min-height:112px;display:flex;flex-direction:column;justify-content:space-between;
  color:var(--text);text-align:left;font:inherit;cursor:pointer}
.tile:active{background:var(--card2)}
.tile svg{width:30px;height:30px;stroke:var(--accent);fill:none;stroke-width:1.8;
  stroke-linecap:round;stroke-linejoin:round}
.tile b{display:block;font-size:16px}
.tile span{font-size:13px;color:var(--muted)}
/* gauges */
.gauge{background:var(--card);border:1px solid var(--line);border-radius:16px;
  padding:12px 10px 12px;text-align:center}
.gauge svg{width:100%;max-width:150px;height:auto;display:block;margin:0 auto}
.gauge .track{stroke:var(--line)}
.gauge .arc{stroke:var(--accent);transition:stroke-dashoffset .35s ease}
.gauge.stale .arc{stroke:var(--dim)}
.gauge .v{font:700 26px var(--mono);fill:var(--text)}
.gauge .u{font:500 12px system-ui,sans-serif;fill:var(--muted)}
.gauge .n{font-size:13px;color:var(--muted);margin-top:2px;
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.chips{display:flex;gap:8px;overflow-x:auto;margin:0 -16px 12px;padding:0 16px 2px;scrollbar-width:none}
.chips::-webkit-scrollbar{display:none}
.chips button{flex:none;border:1px solid var(--line);background:var(--card);color:var(--muted);
  border-radius:999px;padding:9px 15px;font:600 14px system-ui,sans-serif;cursor:pointer;white-space:nowrap}
.chips button.on{background:var(--accent-soft);border-color:var(--accent);color:var(--text)}
.vt{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:12px 14px 10px;min-width:0}
.vt .n{font-size:13px;color:var(--muted);line-height:1.3;min-height:34px;
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.vt .v{font:700 24px var(--mono);margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vt .v small{font:500 12px system-ui,sans-serif;color:var(--muted);margin-left:5px}
.vt .v.none{font:400 14px/1.3 system-ui,sans-serif;color:var(--dim);white-space:normal;min-height:30px}
.vt .v.old{opacity:.4}
.vt svg{display:block;width:100%;height:26px;margin-top:6px}
.vt polyline{fill:none;stroke:var(--accent);stroke-width:1.6;vector-effect:non-scaling-stroke}
.vt .tag{display:inline-block;font:700 10px system-ui,sans-serif;letter-spacing:.06em;color:var(--warn);
  border:1px solid var(--warn);border-radius:6px;padding:1px 5px;margin-top:6px}
/* live list */
input[type=search]{width:100%;background:var(--card);color:var(--text);
  border:1px solid var(--line);border-radius:12px;padding:12px 14px;font:inherit;font-size:16px}
input[type=search]:focus{outline:none;border-color:var(--accent)}
.group{margin-top:12px;background:var(--card);border:1px solid var(--line);
  border-radius:16px;overflow:hidden}
.ghead{display:flex;align-items:center;gap:10px;padding:14px 16px;cursor:pointer}
.ghead .gn{flex:1;font-weight:600}
.ghead .cnt{font-size:12px;color:var(--muted)}
.ghead .chev{color:var(--muted);transition:transform .15s}
.group.open .chev{transform:rotate(90deg)}
.gbody{display:none;border-top:1px solid var(--line)}
.group.open .gbody{display:block}
.row{display:flex;align-items:center;gap:12px;padding:13px 16px;cursor:pointer;
  border-top:1px solid var(--line)}
.row:first-child{border-top:0}
.row .box{width:20px;height:20px;border-radius:6px;border:2px solid var(--dim);flex:none}
.row.sel .box{background:var(--accent);border-color:var(--accent)}
.row .nm{flex:1;min-width:0}
.row .val{font:600 15px var(--mono);color:var(--text);white-space:nowrap}
.row .val small{font:400 12px system-ui,sans-serif;color:var(--muted);margin-left:4px}
.row .val.bad{color:var(--dim);font-weight:400}
/* codes */
.btn{display:block;width:100%;border:0;border-radius:14px;background:var(--accent);color:#fff;
  font:700 16px system-ui,sans-serif;padding:15px;cursor:pointer}
.btn:disabled{opacity:.5}
.btn.ghost{background:transparent;border:1px solid var(--line);color:var(--text)}
.dtc{display:flex;gap:14px;align-items:flex-start}
.dtc .code{font:700 17px var(--mono);color:var(--bad)}
.dtc .ecu{font-size:12px;font-weight:700;color:var(--muted);letter-spacing:.06em}
.dtc .txt{flex:1;min-width:0}
.center{text-align:center;padding:28px 12px}
.center .big{font-size:17px;font-weight:600;margin-bottom:4px}
.okc{color:var(--ok)} .badc{color:var(--bad)}
/* car */
.kv{display:flex;justify-content:space-between;gap:14px;padding:11px 0;border-top:1px solid var(--line)}
.kv:first-of-type{border-top:0}
.kv .k{color:var(--muted)}
.kv .v{font-family:var(--mono);text-align:right;word-break:break-word}
.seg{display:flex;flex-direction:column;gap:8px;margin-top:10px}
.seg button{border:1px solid var(--line);background:var(--card2);color:var(--text);
  border-radius:12px;padding:12px 14px;font:inherit;text-align:left;cursor:pointer}
.seg button.on{border-color:var(--accent);background:var(--accent-soft);font-weight:600}
/* nav */
nav{position:fixed;left:0;right:0;bottom:0;z-index:10;background:#11181e;
  border-top:1px solid var(--line);display:flex;justify-content:center;
  padding-bottom:env(safe-area-inset-bottom)}
nav .in{display:flex;width:100%;max-width:640px}
nav button{flex:1;background:none;border:0;color:var(--muted);padding:9px 2px 8px;
  font:600 11px system-ui,sans-serif;cursor:pointer;display:flex;flex-direction:column;
  align-items:center;gap:3px}
nav svg{width:24px;height:24px;stroke:currentColor;fill:none;stroke-width:1.8;
  stroke-linecap:round;stroke-linejoin:round}
nav button.on{color:var(--accent)}
.rec{border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:999px;
  padding:7px 13px;font:600 13px system-ui,sans-serif;cursor:pointer;white-space:nowrap;
  display:flex;align-items:center;gap:7px}
.rec i{width:10px;height:10px;border-radius:50%;background:var(--bad);display:block}
.rec.on{border-color:var(--bad);color:var(--bad)}
.rec.on i{border-radius:2px}
#toast{position:fixed;left:16px;right:16px;bottom:calc(92px + env(safe-area-inset-bottom));z-index:20;
  max-width:608px;margin:0 auto;background:#223040;border:1px solid var(--line);border-radius:14px;
  padding:13px 16px;font-size:14px;box-shadow:0 10px 30px -12px #000;word-break:break-word}
.bar{height:8px;border-radius:4px;background:var(--line);margin-top:10px;overflow:hidden}
.bar i{display:block;height:100%;width:0;background:var(--accent);transition:width .2s}
.vt .tag.ok,#sheet .row .tag.ok{color:var(--ok);border-color:var(--ok)}
.vt .tag.no,#sheet .row .tag.no{color:var(--muted);border-color:var(--dim)}
#sheet{position:fixed;inset:0;z-index:30;background:var(--bg);display:flex;flex-direction:column}
#sheet .top{padding:calc(14px + env(safe-area-inset-top)) 16px 12px;border-bottom:1px solid var(--line)}
#sheet .top h2{margin:0 0 4px;font-size:19px}
#sheet .pair{display:flex;align-items:center;gap:8px;margin-top:10px}
#sheet .pair button{border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:999px;
  padding:8px 14px;font:600 13px system-ui,sans-serif;cursor:pointer}
#sheet .pair span{margin-left:auto}
#sheet .list{flex:1;overflow-y:auto;padding:0 0 12px;-webkit-overflow-scrolling:touch}
#sheet .sec{padding:16px 16px 6px;position:sticky;top:0;background:var(--bg)}
#sheet .row{border-top:0;border-bottom:1px solid var(--line)}
#sheet .row .tag{font:700 10px system-ui,sans-serif;letter-spacing:.06em;color:var(--warn);
  border:1px solid var(--warn);border-radius:6px;padding:1px 5px;white-space:nowrap}
#sheet .bottom{padding:12px 16px calc(12px + env(safe-area-inset-bottom));border-top:1px solid var(--line)}
.hide{display:none!important}
@media (prefers-reduced-motion:reduce){.gauge .arc{transition:none}}
</style></head>
<body>
<div id="app">
  <header><h1 id="title">Volvo Diag</h1><button class="rec hide" id="recBtn"><i></i><span id="recTxt">Record</span></button><span class="chip" id="busChip"></span></header>

  <section class="screen on" id="s-home">
    <div class="card status"><span class="dot" id="connDot"></span>
      <div><div class="t" id="connTitle">Connecting…</div>
      <div class="muted small" id="connSub"></div></div></div>
    <div class="grid" style="margin-top:12px">
      <button class="tile" data-go="dash" data-panel="main"><svg viewBox="0 0 24 24"><path d="M4 16a8 8 0 1 1 16 0"/><path d="M12 16l4-5"/></svg>
        <div><b>Dashboard</b><span>Gauges for the essentials</span></div></button>
      <button class="tile" data-go="dash" data-panel="dpf"><svg viewBox="0 0 24 24"><rect x="3" y="8" width="18" height="8" rx="2"/><path d="M8 8v8M12 8v8M16 8v8"/></svg>
        <div><b>DPF</b><span>Pressure, temperatures</span></div></button>
      <button class="tile" data-go="dash" data-panel="turbo"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/><path d="M12 5c2 2 2 3 0 5M19 12c-2 2-3 2-5 0M12 19c-2-2-2-3 0-5M5 12c2-2 3-2 5 0"/></svg>
        <div><b>Turbo &amp; EGR</b><span>Boost, valves, air</span></div></button>
      <button class="tile" data-go="live"><svg viewBox="0 0 24 24"><path d="M3 12h4l2-6 4 12 2-6h6"/></svg>
        <div><b>Live data</b><span id="tileLive">All sensors</span></div></button>
      <button class="tile" data-go="codes"><svg viewBox="0 0 24 24"><path d="M12 3l9 16H3z"/><path d="M12 10v4M12 17v.5"/></svg>
        <div><b>Fault codes</b><span>Scan the modules</span></div></button>
      <button class="tile" data-go="car"><svg viewBox="0 0 24 24"><path d="M4 16l1.5-5a2 2 0 0 1 2-1.5h9a2 2 0 0 1 2 1.5L20 16v3h-2v-2H6v2H4z"/><path d="M7.5 14h.5M16 14h.5"/></svg>
        <div><b>Car info</b><span>VIN and configuration</span></div></button>
    </div>
    <p class="muted small" style="margin:16px 4px 0">Read-only. Do not use while driving.</p>
  </section>

  <section class="screen" id="s-dash">
    <div class="chips" id="panelChips"></div>
    <div class="grid" id="gauges"></div>
    <div class="grid hide" id="tiles"></div>
    <button class="btn ghost hide" id="pickBtn" style="margin-top:12px">Choose sensors</button>
    <p class="muted small hide" id="panelNote" style="margin:12px 4px 0"></p>
    <div class="card center hide" id="dashEmpty"><div class="big">No gauges on this bus</div>
      <div class="muted">Switch to the 500k bus under Car info.</div></div>
  </section>

  <section class="screen" id="s-live">
    <input type="search" id="filter" placeholder="Search sensors" autocomplete="off">
    <div id="groups"></div>
  </section>

  <section class="screen" id="s-codes">
    <button class="btn" id="scanBtn">Scan for fault codes</button>
    <div id="codesOut" style="margin-top:12px"></div>
  </section>

  <section class="screen" id="s-car">
    <div class="card"><div class="lbl">Connection</div>
      <div id="carConn" style="margin-top:8px"></div>
      <div class="seg" id="busSeg"></div></div>
    <div class="card"><div class="lbl">Identity</div><div id="ident" style="margin-top:6px"></div></div>
    <div class="card"><div class="lbl">Configuration</div><div id="conf" style="margin-top:6px"></div></div>
    <button class="btn ghost" id="cfgBtn">Read again</button>
    <div class="card"><div class="lbl">Sensor check</div>
      <div class="small muted" style="margin-top:8px">Reads every sensor the toolkit knows for this bus
        once and notes which ones this car answers. Read-only. Engine running, car parked;
        it takes a few minutes.</div>
      <div id="chkState" class="small" style="margin-top:10px"></div>
      <div class="bar hide" id="chkBar"><i></i></div>
      <button class="btn" id="chkBtn" style="margin-top:12px">Check all sensors</button>
      <button class="btn ghost hide" id="chkSave" style="margin-top:10px">Save the report again</button></div>
  </section>
</div>

<div id="sheet" class="hide" role="dialog" aria-modal="true">
  <div class="top"><h2 id="sheetTitle"></h2>
    <div class="muted small" id="sheetSub"></div>
    <input type="search" id="sheetFilter" placeholder="Search sensors" autocomplete="off" style="margin-top:12px">
    <div class="pair"><button id="sheetAll">Select all</button><button id="sheetNone">Clear</button>
      <span class="muted small" id="sheetCount"></span></div></div>
  <div class="list" id="sheetList"></div>
  <div class="bottom"><button class="btn" id="sheetDone">Done</button></div>
</div>
<div id="toast" class="hide" role="status"></div>
<nav><div class="in">
  <button data-go="home" class="on"><svg viewBox="0 0 24 24"><path d="M4 11l8-7 8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z"/></svg>Home</button>
  <button data-go="dash"><svg viewBox="0 0 24 24"><path d="M4 16a8 8 0 1 1 16 0"/><path d="M12 16l4-5"/></svg>Dashboard</button>
  <button data-go="live"><svg viewBox="0 0 24 24"><path d="M3 12h4l2-6 4 12 2-6h6"/></svg>Live</button>
  <button data-go="codes"><svg viewBox="0 0 24 24"><path d="M12 3l9 16H3z"/><path d="M12 10v4M12 17v.5"/></svg>Codes</button>
  <button data-go="car"><svg viewBox="0 0 24 24"><path d="M4 16l1.5-5a2 2 0 0 1 2-1.5h9a2 2 0 0 1 2 1.5L20 16v3h-2v-2H6v2H4z"/></svg>Car</button>
</div></nav>

<script>
"use strict";
const $ = id => document.getElementById(id);
const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g,
  c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const TITLES = {home:"Volvo Diag", dash:"Dashboard", live:"Live data", codes:"Fault codes", car:"Car info"};

// Preferred gauges: [candidate keys, short name, min, max]. The first key the
// current bus offers wins; anything missing is simply left out.
const GAUGES = [
  [["rpm"], "Engine speed", 0, 5000],
  [["coolant_temperature","clt"], "Coolant", -20, 130],
  [["boost_actual","boost"], "Boost", 80, 260],
  [["battery_voltage","battery_voltage_to_control_module"], "Battery", 10, 16],
  [["intake_air_temperature","iat"], "Intake air", -20, 80],
  [["exhaust_temperature","egt","dpf_temperature_upstream"], "Exhaust / DPF", 0, 800],
];

let meta = {buses:[], current_bus:"", description:""};
let params = [];
let screen = "home";
let dash = [];                 // [{key,name,min,max}]
let watched = new Set();
let openGroups = new Set();
let latest = {};               // key -> row
let pollTimer = null, pollGen = 0;
let cfgLoaded = false;
// Themed pages of the Dashboard. A page takes the engine module's sensors whose
// category (the part after "ECM \u00b7 ") is listed, plus any extra keys.
const PANELS = [
  {id:"main",   name:"Essentials"},
  {id:"mine",   name:"My sensors",   any:true},
  {id:"dpf",    name:"DPF",          cats:["DPF & exhaust"]},
  {id:"turbo",  name:"Turbo & EGR",  cats:["Boost","EGR"], keys:["maf","air_mass_desired","air_mass_per_stroke"]},
  {id:"engine", name:"Engine & oil", cats:["Engine","Temperatures"]},
  {id:"fuel",   name:"Fuel",         cats:["Fuel & injection","Fuel system"]},
  {id:"elec",   name:"Electrical",   cats:["Electrical","Glow & start"]},
];
let panel = "main";
let picked = {};               // page id -> chosen sensor keys (absent: the verified ones)
try { picked = JSON.parse(localStorage.getItem("vd.picked") || "{}") || {}; } catch (e) { picked = {}; }
// What the sensor check found on this car: bus id -> {when, rows:[...]}.
// Kept on the phone, so later versions of the app still know it.
let checked = {};
// ("vd.checked" from 0.7.0 is ignored: that sweep lost every second answer.)
try { checked = JSON.parse(localStorage.getItem("vd.checked2") || "{}") || {}; } catch (e) { checked = {}; }
// Verdicts of a reference car shipped with the definitions: used until this
// phone has run its own check on the current bus.
let baseline = [];
function verdictRows(){
  const c = checked[meta.current_bus];
  return c ? c.rows : baseline;
}
function verdictOf(key){
  const row = verdictRows().find(r => r.key === key);
  return row ? row.verdict : "";
}
/* Sensors found silent, not fitted or unreadable are not polled at all. */
function seedDead(){
  for (const r of verdictRows())
    if (r.verdict !== "answered") dead.add(r.key);
}
function verdictTag(p){
  const v = verdictOf(p.key);
  if (v === "answered") return verified(p) ? "" : '<span class="tag ok">ANSWERS</span>';
  if (v === "absent") return '<span class="tag no">NOT FITTED</span>';
  if (v === "no-answer") return '<span class="tag no">NO ANSWER</span>';
  if (v === "error") return '<span class="tag no">UNREADABLE</span>';
  return verified(p) ? "" : '<span class="tag">UNVERIFIED</span>';
}
function savePicked(){ try { localStorage.setItem("vd.picked", JSON.stringify(picked)); } catch (e) {} }
let misses = {};               // key -> consecutive polls without an answer
let dead = new Set();          // sensors this car does not answer; no longer polled
let hist = {};                 // key -> recent numbers, for the small trend line
const DEAD_AFTER = 4, HIST_MAX = 90;
let rec = null;                // {start, cols: Map key -> header, rows: [[ms, {key: value}]]}
const REC_MAX = 20000;         // samples; about two hours at three per second

async function getJSON(path){
  const r = await fetch(path, {cache:"no-store"});
  return r.json();
}
async function postJSON(path, body){
  const r = await fetch(path, {method:"POST", headers:{"Content-Type":"application/json"},
                               body:JSON.stringify(body)});
  return r.json();
}

function setConn(ok, title, sub){
  $("connDot").className = "dot" + (ok ? "" : " off");
  $("connTitle").textContent = title;
  $("connSub").textContent = sub || "";
}

async function loadMeta(){
  meta = await getJSON("/meta");
  const bus = meta.buses.find(b => b.id === meta.current_bus);
  const demo = /^FAKE/i.test(meta.description);
  const chip = $("busChip");
  chip.textContent = demo ? "Demo data" : (bus ? Math.round(bus.baudrate/1000) + "k bus" : "");
  chip.className = "chip" + (demo ? " demo" : "");
  setConn(true, demo ? "Demo mode" : "Connected",
          demo ? "Synthetic values, not from a car" : meta.description);
  $("carConn").textContent = meta.description;
  $("busSeg").innerHTML = meta.buses.map(b =>
    `<button data-bus="${esc(b.id)}" class="${b.id === meta.current_bus ? "on" : ""}">${esc(b.label)}</button>`
  ).join("");
}

async function loadParams(){
  const res = await getJSON("/params");
  params = res.params || [];
  try { baseline = (await getJSON("/observed")).rows || []; } catch (e) { baseline = []; }
  const have = new Set(params.map(p => p.key));
  dash = [];
  for (const [keys, name, min, max] of GAUGES){
    const key = keys.find(k => have.has(k));
    if (key) dash.push({key, name, min, max});
  }
  watched = new Set([...watched].filter(k => have.has(k)));
  $("tileLive").textContent = params.length + " sensors on this bus";
  seedDead();
  buildGauges();
  buildPanel();
  buildLive();
  paintCheck();
}

/* ---------- themed dashboard pages ---------- */
const verified = p => /^(verified|experimental)/.test(p.status || "");
const panelDef = () => PANELS.find(x => x.id === panel);
/* Every sensor a page may show (all=true), or the ones chosen for it. */
function panelParams(all){
  const def = panelDef();
  if (!def || def.id === "main") return [];
  const list = def.any ? params.slice() : params.filter(p => {
    const cat = String(p.category).split(" \u00b7 ").pop();
    return (p.ecu === "ECM" && def.cats.includes(cat)) || (def.keys || []).includes(p.key);
  });
  const rank = p => verified(p) ? 0 : verdictOf(p.key) === "answered" ? 1
                  : (verdictOf(p.key) ? 3 : 2);
  if (!def.any) list.sort((a, b) => rank(a) - rank(b));
  if (all) return list;
  const chosen = picked[def.id];
  return chosen ? list.filter(p => chosen.includes(p.key))
                : (def.any ? [] : list.filter(verified));
}
function buildPanel(){
  $("panelChips").innerHTML = PANELS.map(x =>
    `<button data-panel="${x.id}" class="${x.id === panel ? "on" : ""}">${esc(x.name)}</button>`).join("");
  const main = panel === "main";
  $("gauges").classList.toggle("hide", !main);
  $("dashEmpty").classList.toggle("hide", !main || dash.length > 0);
  $("tiles").classList.toggle("hide", main);
  const btn = $("pickBtn"), note = $("panelNote");
  btn.classList.toggle("hide", main);
  if (main){ note.classList.add("hide"); return; }
  const all = panelParams(true), list = panelParams(false);
  btn.textContent = "Choose sensors (" + list.length + " of " + all.length + ")";
  note.classList.toggle("hide", list.length > 0);
  note.textContent = !all.length ? "No sensors for this page on the current bus."
    : panelDef().any ? "Your own page: tap Choose sensors and pick anything the car offers."
    : "No sensors chosen for this page.";
  $("tiles").innerHTML = list.map(p => `
    <div class="vt" id="t-${esc(p.key)}"><div class="n">${esc(p.name)}</div>
      <div class="v none">…</div>
      <svg viewBox="0 0 100 26" preserveAspectRatio="none"><polyline points=""/></svg>
      ${verdictTag(p)}</div>`).join("");
  paintTiles();
}

/* ---------- sensor picker for the current page ---------- */
function openSheet(){
  const def = panelDef();
  $("sheetTitle").textContent = def.name + ": choose sensors";
  $("sheetSub").textContent = "Unverified ones may show wrong values. Fewer sensors refresh faster.";
  $("sheetFilter").value = "";
  if (!picked[def.id]) picked[def.id] = panelParams(false).map(p => p.key);
  buildSheet();
  $("sheet").classList.remove("hide");
  pollGen++; clearTimeout(pollTimer);          // no polling behind the picker
}
function buildSheet(){
  const def = panelDef(), chosen = picked[def.id] || [];
  const q = $("sheetFilter").value.trim().toLowerCase();
  let html = "", lastCat = null;
  for (const p of panelParams(true)){
    if (q && !(p.name.toLowerCase().includes(q) || p.key.toLowerCase().includes(q))) continue;
    if (p.category !== lastCat){ lastCat = p.category; html += `<div class="sec lbl">${esc(p.category)}</div>`; }
    html += `<div class="row${chosen.includes(p.key) ? " sel" : ""}" data-pick="${esc(p.key)}">
      <span class="box"></span><span class="nm">${esc(p.name)}</span>
      ${verdictTag(p)}</div>`;
  }
  $("sheetList").innerHTML = html || `<div class="center muted">No sensor matches.</div>`;
  paintSheetCount();
}
function paintSheetCount(){
  const n = (picked[panelDef().id] || []).length;
  $("sheetCount").textContent = n + " selected" + (n > 12 ? " · slow refresh" : "");
}
/* Select or clear every sensor currently listed (the search narrows the list). */
function sheetBulk(on){
  const def = panelDef(), chosen = new Set(picked[def.id] || []);
  for (const row of document.querySelectorAll("#sheetList [data-pick]")){
    const key = row.dataset.pick;
    if (on){ chosen.add(key); dead.delete(key); misses[key] = 0; } else chosen.delete(key);
    row.classList.toggle("sel", on);
  }
  picked[def.id] = [...chosen];
  paintSheetCount();
}
function closeSheet(){
  $("sheet").classList.add("hide");
  savePicked(); buildPanel(); syncSelection();
}
function paintTiles(){
  for (const p of panelParams(false)){
    const el = $("t-" + p.key); if (!el) continue;
    const v = el.querySelector(".v"), row = latest[p.key];
    if (dead.has(p.key)){ v.className = "v none"; v.textContent = "Not available on this car"; continue; }
    if (!row){ v.className = "v none"; v.textContent = "…"; continue; }
    if (!row.ok){ v.className = "v none"; v.textContent = "No answer"; continue; }
    // A temperature at absolute zero is an input with no sensor behind it.
    if (row.unit === "\u00b0C" && typeof row.num === "number" && row.num < -200){
      v.className = "v none"; v.textContent = "No sensor fitted"; continue;
    }
    v.className = "v" + (row.age > 5 ? " old" : "");
    v.innerHTML = esc(fmt(row.num, row.value)) + (row.unit ? `<small>${esc(row.unit)}</small>` : "");
    const h = hist[p.key];
    if (h && h.length > 1){
      const lo = Math.min(...h), hi = Math.max(...h), span = (hi - lo) || 1;
      el.querySelector("polyline").setAttribute("points", h.map((y, i) =>
        (i * 100 / (h.length - 1)).toFixed(1) + "," + (24 - (y - lo) / span * 22).toFixed(1)).join(" "));
    }
  }
}
function track(rows){
  for (const row of rows){
    if (row.ok){
      misses[row.key] = 0;
      if (typeof row.num === "number" && !(row.age > 0)){
        const h = hist[row.key] || (hist[row.key] = []);
        h.push(row.num); if (h.length > HIST_MAX) h.shift();
      }
    } else if ((misses[row.key] = (misses[row.key] || 0) + 1) === DEAD_AFTER && screen === "dash" && panel !== "main"){
      dead.add(row.key);          // stop asking: every miss costs a full timeout
      syncSelection();
    }
  }
}

/* ---------- gauges ---------- */
const R = 52, C = 2 * Math.PI * R, SWEEP = 0.75;   // 270 degree arc
function buildGauges(){
  $("dashEmpty").classList.toggle("hide", dash.length > 0);
  $("gauges").innerHTML = dash.map(g => `
    <div class="gauge stale" id="g-${esc(g.key)}">
      <svg viewBox="0 0 130 118" role="img" aria-label="${esc(g.name)}">
        <g transform="rotate(135 65 65)" fill="none" stroke-width="10" stroke-linecap="round">
          <circle class="track" cx="65" cy="65" r="${R}" stroke-dasharray="${C*SWEEP} ${C}"/>
          <circle class="arc" cx="65" cy="65" r="${R}" stroke-dasharray="${C*SWEEP} ${C}"
                  stroke-dashoffset="${C*SWEEP}"/>
        </g>
        <text class="v" x="65" y="70" text-anchor="middle">–</text>
        <text class="u" x="65" y="90" text-anchor="middle"></text>
      </svg>
      <div class="n">${esc(g.name)}</div>
    </div>`).join("");
}
function fmt(num, text){
  if (typeof num !== "number") return text == null || text === "" ? "–" : String(text);
  const a = Math.abs(num);
  return a >= 100 ? num.toFixed(0) : a >= 10 ? num.toFixed(1) : num.toFixed(2);
}
function paintGauges(){
  for (const g of dash){
    const el = $("g-" + g.key); if (!el) continue;
    const row = latest[g.key];
    const ok = row && row.ok && typeof row.num === "number";
    el.classList.toggle("stale", !ok || row.age > 5);
    el.querySelector(".v").textContent = ok ? fmt(row.num) : "–";
    el.querySelector(".u").textContent = row ? (row.unit || "") : "";
    const frac = ok ? Math.min(1, Math.max(0, (row.num - g.min) / (g.max - g.min))) : 0;
    el.querySelector(".arc").setAttribute("stroke-dashoffset", C * SWEEP * (1 - frac));
  }
}

/* ---------- live list ---------- */
function buildLive(){
  const q = $("filter").value.trim().toLowerCase();
  const groups = new Map();
  for (const p of params){
    if (q && !(p.name.toLowerCase().includes(q) || p.key.toLowerCase().includes(q))) continue;
    if (!groups.has(p.category)) groups.set(p.category, []);
    groups.get(p.category).push(p);
  }
  if (!groups.size){
    $("groups").innerHTML = `<div class="card center" style="margin-top:12px">
      <div class="muted">${params.length ? "No sensor matches." : "No sensors on this bus."}</div></div>`;
    return;
  }
  let html = "";
  for (const [cat, list] of groups){
    const open = q || openGroups.has(cat);
    const n = list.filter(p => watched.has(p.key)).length;
    html += `<div class="group${open ? " open" : ""}" data-cat="${esc(cat)}">
      <div class="ghead"><span class="chev">›</span><span class="gn">${esc(cat)}</span>
        <span class="cnt">${n ? n + " of " : ""}${list.length}</span></div>
      <div class="gbody">` + list.map(p => `
        <div class="row${watched.has(p.key) ? " sel" : ""}" data-key="${esc(p.key)}">
          <span class="box"></span><span class="nm">${esc(p.name)}</span>
          <span class="val" id="v-${esc(p.key)}"></span></div>`).join("") + `</div></div>`;
  }
  $("groups").innerHTML = html;
  paintLive();
}
function paintLive(){
  for (const key of watched){
    const el = $("v-" + key); if (!el) continue;
    const row = latest[key];
    if (!row){ el.textContent = "…"; el.className = "val bad"; continue; }
    if (!row.ok){ el.textContent = "no answer"; el.className = "val bad"; continue; }
    el.className = "val";
    el.innerHTML = esc(fmt(row.num, row.value)) + (row.unit ? `<small>${esc(row.unit)}</small>` : "");
  }
}

/* ---------- polling: only while a screen that shows values is open ---------- */
function wantedKeys(){
  if (screen === "dash")
    return panel === "main" ? dash.map(g => g.key)
                            : panelParams(false).map(p => p.key).filter(k => !dead.has(k));
  if (screen === "live") return [...watched];
  return [];
}
async function syncSelection(){
  const gen = ++pollGen;
  clearTimeout(pollTimer);
  if (checking) return;                         // the sensor check owns the adapter
  const keys = wantedKeys();
  try { await postJSON("/select", keys); } catch (e) { /* the poll reports it */ }
  if (gen === pollGen && keys.length) poll(gen);
}
async function poll(gen){
  if (gen !== pollGen) return;
  try {
    const d = await getJSON("/data");
    if (gen !== pollGen) return;
    for (const row of d.rows || []) latest[row.key] = row;
    track(d.rows || []);
    if (rec) sample(d.rows || []);
    if (screen === "dash"){ paintGauges(); paintTiles(); } else if (screen === "live") paintLive();
  } catch (e) {
    setConn(false, "Lost the connection", "The app's local server is not answering.");
  }
  pollTimer = setTimeout(() => poll(gen), 350);
}

/* ---------- log: record what is on screen, save it as CSV ---------- */
let toastTimer = null;
function toast(msg){
  const t = $("toast");
  t.textContent = msg; t.classList.remove("hide");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.add("hide"), 7000);
}
function paintRec(){
  const btn = $("recBtn");
  btn.classList.toggle("hide", !(rec || screen === "dash" || screen === "live"));
  btn.classList.toggle("on", !!rec);
  if (!rec){ $("recTxt").textContent = "Record"; return; }
  const s = Math.floor((Date.now() - rec.start) / 1000);
  $("recTxt").textContent = "Stop " + Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
}
function sample(rows){
  const vals = {};
  let any = false;
  for (const row of rows){
    if (!rec.cols.has(row.key))
      rec.cols.set(row.key, row.name + (row.unit ? " (" + row.unit + ")" : ""));
    // Only values read in this cycle: the server also hands back cached ones
    // (with their age) for sensors it did not get to, and those are not samples.
    if (row.ok && !(row.age > 0)){ vals[row.key] = typeof row.num === "number" ? row.num : row.value; any = true; }
  }
  if (any) rec.rows.push([Date.now(), vals]);
  paintRec();
  if (rec.rows.length >= REC_MAX) stopRec();
}
function csvCell(v){
  if (v == null) return "";
  const t = String(v);
  return /[",\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
}
function buildCsv(r){
  const keys = [...r.cols.keys()];
  const lines = [["time", "elapsed_s", ...keys.map(k => r.cols.get(k))].map(csvCell).join(",")];
  for (const [ms, vals] of r.rows){
    lines.push([new Date(ms).toISOString(), ((ms - r.start) / 1000).toFixed(2),
                ...keys.map(k => vals[k])].map(csvCell).join(","));
  }
  return lines.join("\r\n") + "\r\n";
}
function startRec(){
  if (!wantedKeys().length){ toast("Tick the sensors you want to record first."); return; }
  rec = {start: Date.now(), cols: new Map(), rows: []};
  paintRec();
  toast("Recording the values on this screen. Tap Stop to save.");
}
function stopRec(){
  const r = rec; rec = null; paintRec();
  if (!r.rows.length){ toast("Nothing was recorded."); return; }
  const name = "volvo-log-" + stamp(new Date(r.start)) + ".csv";
  const where = saveFile(name, buildCsv(r));
  toast(where ? "Saved " + r.rows.length + " samples to " + where : "Could not save the log.");
}
/* Saves text as a file; returns where it went, or "" on failure. */
function saveFile(name, text){
  if (window.Android && window.Android.saveCsv){        // inside the Android app
    const where = window.Android.saveCsv(name, text);
    return /^ERR/.test(where) ? "" : where;
  }
  const a = document.createElement("a");                // a normal browser: download it
  a.href = URL.createObjectURL(new Blob([text], {type: "text/csv"}));
  a.download = name; document.body.appendChild(a); a.click(); a.remove();
  return name;
}
function stamp(d){
  const p = n => String(n).padStart(2, "0");
  return d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + "-" +
         p(d.getHours()) + p(d.getMinutes()) + p(d.getSeconds());
}

/* ---------- sensor check: which defined sensors does this car answer? ---------- */
let checking = false, stopCheck = false;
function checkCsv(c){
  const cols = ["bus","ecu","group","identifier","status","key","name","unit","verdict","raw","value"];
  return [cols.join(",")].concat(c.rows.map(r =>
    cols.map(k => csvCell(k === "bus" ? c.bus : r[k])).join(","))).join("\r\n") + "\r\n";
}
function saveCheck(){
  const c = checked[meta.current_bus]; if (!c) return;
  const where = saveFile("volvo-sensors-" + c.bus + "-" + stamp(new Date(c.when)) + ".csv", checkCsv(c));
  toast(where ? "Report saved to " + where : "Could not save the report.");
}
function paintCheck(){
  if (checking) return;
  const c = checked[meta.current_bus];
  $("chkSave").classList.toggle("hide", !c);
  $("chkBar").classList.add("hide");
  $("chkBtn").textContent = c ? "Check again" : "Check all sensors";
  if (!c){
    $("chkState").textContent = baseline.length
      ? "Not run on this phone yet. Using the results of a reference 1.6D until you do." : "";
    return;
  }
  const n = v => c.rows.filter(r => r.verdict === v).length;
  const fresh = c.rows.filter(r => r.verdict === "answered" && !/^(verified|experimental)/.test(r.status)).length;
  $("chkState").innerHTML = `Last check ${esc(new Date(c.when).toLocaleString())}: ` +
    `<b class="okc">${n("answered")} answer</b> (${fresh} of them unverified), ` +
    `${n("absent")} not fitted, ${n("no-answer")} silent` + (n("error") ? `, ${n("error")} unreadable` : "") + ".";
}
async function runCheck(){
  if (checking){ stopCheck = true; return; }
  checking = true; stopCheck = false;
  pollGen++; clearTimeout(pollTimer);            // the adapter does one thing at a time
  const bus = meta.current_bus, rows = [];
  $("chkBtn").textContent = "Stop"; $("chkSave").classList.add("hide");
  $("chkBar").classList.remove("hide");
  let total = 0, failed = "";
  try {
    for (let offset = 0; !stopCheck; ){
      const d = await getJSON("/check?offset=" + offset + "&count=4");
      if (d.error){ failed = d.error; break; }
      total = d.total; rows.push(...d.rows); offset += d.rows.length;
      $("chkBar").firstElementChild.style.width = (total ? offset * 100 / total : 100) + "%";
      $("chkState").textContent = "Checking " + offset + " of " + total + "…";
      if (!d.rows.length || offset >= total) break;
    }
  } catch (e) { failed = String(e); }
  checking = false;
  if (failed){ $("chkState").innerHTML = `<span class="badc">Check failed: ${esc(failed)}</span>`;
               $("chkBar").classList.add("hide"); $("chkBtn").textContent = "Check all sensors"; return; }
  if (stopCheck && rows.length < total){ toast("Check stopped; nothing was saved."); paintCheck(); return; }
  checked[bus] = {bus, when: Date.now(), rows};
  try { localStorage.setItem("vd.checked2", JSON.stringify(checked)); } catch (e) {}
  dead = new Set(); misses = {}; seedDead();
  buildPanel(); paintCheck(); saveCheck(); syncSelection();
}

/* ---------- codes ---------- */
async function scanCodes(){
  const btn = $("scanBtn"), out = $("codesOut");
  btn.disabled = true; btn.textContent = "Scanning…";
  out.innerHTML = "";
  try {
    const d = await getJSON("/dtc");
    const bus = meta.buses.find(b => b.id === (d.bus || meta.current_bus));
    const where = bus ? esc(bus.label) : "this bus";
    if (d.error){
      out.innerHTML = `<div class="card center"><div class="big badc">Scan failed</div>
        <div class="muted small">${esc(d.error)}</div></div>`;
    } else if (!(d.dtcs || []).length){
      out.innerHTML = `<div class="card center"><div class="big okc">No fault codes</div>
        <div class="muted small">Scanned: ${where}</div></div>`;
    } else {
      out.innerHTML = `<div class="muted small" style="margin:0 4px 10px">${d.dtcs.length} found · ${where}</div>` +
        d.dtcs.map(c => `<div class="card dtc"><div><div class="ecu">${esc(c.ecu)}</div>
          <div class="code">${esc(c.code)}</div></div>
          <div class="txt">${esc(c.text || "No description for this code")}</div></div>`).join("");
    }
  } catch (e) {
    out.innerHTML = `<div class="card center"><div class="big badc">Scan failed</div>
      <div class="muted small">${esc(e)}</div></div>`;
  }
  btn.disabled = false; btn.textContent = "Scan again";
}

/* ---------- car ---------- */
function kv(list){
  if (!list || !list.length) return `<div class="muted small" style="padding:8px 0">Nothing read.</div>`;
  return list.map(i => `<div class="kv"><span class="k">${esc(i.name)}</span>
    <span class="v">${esc(i.value)}</span></div>`).join("");
}
async function loadConfig(){
  $("ident").innerHTML = $("conf").innerHTML = `<div class="muted small" style="padding:8px 0">Reading…</div>`;
  try {
    const d = await getJSON("/config");
    if (d.error){
      $("ident").innerHTML = `<div class="badc small" style="padding:8px 0">${esc(d.error)}</div>`;
      $("conf").innerHTML = "";
    } else {
      $("ident").innerHTML = kv(d.identity);
      $("conf").innerHTML = kv(d.car_config);
    }
    cfgLoaded = true;
  } catch (e) {
    $("ident").innerHTML = `<div class="badc small" style="padding:8px 0">${esc(e)}</div>`;
    $("conf").innerHTML = "";
  }
}
async function switchBus(id){
  if (id === meta.current_bus) return;
  pollGen++; clearTimeout(pollTimer);
  $("carConn").textContent = "Switching bus…";
  try {
    const res = await postJSON("/bus", {id});
    if (!res.ok) alertInline(res.error || "The bus switch failed.");
  } catch (e) { alertInline(String(e)); }
  latest = {}; cfgLoaded = false; misses = {}; dead = new Set(); hist = {};
  await loadMeta(); await loadParams();
  $("codesOut").innerHTML = ""; $("scanBtn").textContent = "Scan for fault codes";
  if (screen === "car") loadConfig();
}
function alertInline(msg){
  setConn(true, "Bus not switched", msg);
  $("carConn").textContent = msg;
}

/* ---------- navigation ---------- */
function go(name){
  screen = name;
  for (const s of document.querySelectorAll(".screen")) s.classList.toggle("on", s.id === "s-" + name);
  for (const b of document.querySelectorAll("nav button")) b.classList.toggle("on", b.dataset.go === name);
  $("title").textContent = TITLES[name];
  window.scrollTo(0, 0);
  paintRec();
  syncSelection();
  if (name === "car" && !cfgLoaded) loadConfig();
}
document.addEventListener("click", ev => {
  const nav = ev.target.closest("[data-go]");
  if (nav){
    if (nav.dataset.panel){ panel = nav.dataset.panel; buildPanel(); }
    go(nav.dataset.go); return;
  }
  const chip = ev.target.closest("#panelChips [data-panel]");
  if (chip){
    panel = chip.dataset.panel; buildPanel(); syncSelection();
    chip.scrollIntoView({inline:"center", block:"nearest"}); return;
  }
  const bus = ev.target.closest("[data-bus]");
  if (bus){ switchBus(bus.dataset.bus); return; }
  const pick = ev.target.closest("[data-pick]");
  if (pick){
    const def = panelDef(), key = pick.dataset.pick;
    const chosen = picked[def.id] || (picked[def.id] = []);
    const i = chosen.indexOf(key);
    if (i >= 0) chosen.splice(i, 1); else { chosen.push(key); dead.delete(key); misses[key] = 0; }
    pick.classList.toggle("sel", i < 0);
    paintSheetCount();
    return;
  }
  const head = ev.target.closest(".ghead");
  if (head){
    const g = head.parentNode, cat = g.dataset.cat;
    if (g.classList.toggle("open")) openGroups.add(cat); else openGroups.delete(cat);
    return;
  }
  const row = ev.target.closest(".row");
  if (row){
    const key = row.dataset.key;
    if (watched.has(key)){ watched.delete(key); $("v-" + key).textContent = ""; }
    else watched.add(key);
    row.classList.toggle("sel", watched.has(key));
    const g = row.closest(".group"), all = g.querySelectorAll(".row").length;
    const n = g.querySelectorAll(".row.sel").length;
    g.querySelector(".cnt").textContent = (n ? n + " of " : "") + all;
    paintLive(); syncSelection();
  }
});
$("filter").addEventListener("input", buildLive);
$("chkBtn").addEventListener("click", runCheck);
$("chkSave").addEventListener("click", saveCheck);
$("pickBtn").addEventListener("click", openSheet);
$("sheetDone").addEventListener("click", closeSheet);
$("sheetAll").addEventListener("click", () => sheetBulk(true));
$("sheetNone").addEventListener("click", () => sheetBulk(false));
$("sheetFilter").addEventListener("input", buildSheet);
$("recBtn").addEventListener("click", () => rec ? stopRec() : startRec());
$("scanBtn").addEventListener("click", scanCodes);
$("cfgBtn").addEventListener("click", loadConfig);

(async function start(){
  try { await loadMeta(); await loadParams(); }
  catch (e) { setConn(false, "Not connected", String(e)); }
})();
</script>
</body></html>
"""
