"use strict";
/* Clipado – interface */
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

const ICONS = {
  folder:'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  search:'<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  file:'<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>',
  fire:'<path d="M12 3s5 4.5 5 10a5 5 0 0 1-10 0c0-2.5 1.5-4 1.5-4s.5 2 2 2c0-3 1.5-5.5 1.5-8z"/>',
  q:'<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5V14M12 17.5v.01"/>',
  spark:'<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/>',
  edit:'<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m14 6 4 4"/>',
  left:'<path d="m15 18-6-6 6-6"/>', right:'<path d="m9 18 6-6-6-6"/>',
  export:'<path d="M12 15V3M7 8l5-5 5 5"/><path d="M5 15v4a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-4"/>',
  cut:'<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.1 15.9M14.5 14.5 20 20M8.1 8.1 12 12"/>',
  frame:'<path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3"/><rect x="8" y="8" width="8" height="8" rx="1"/>',
  text:'<path d="M5 6V4h14v2M12 4v16M9 20h6"/>',
  audio:'<path d="M3 10v4M7 7v10M11 4v16M15 8v8M19 11v2"/>',
  music:'<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>',
  x:'<path d="M18 6 6 18M6 6l12 12"/>',
  back:'<path d="M11 19 4 12l7-7M20 19l-7-7 7-7"/>', fwd:'<path d="m13 5 7 7-7 7M4 5l7 7-7 7"/>',
  play:'<path d="M7 4v16l13-8z" fill="currentColor"/>', pause:'<path d="M7 4h3v16H7zM14 4h3v16h-3z" fill="currentColor"/>',
  trash:'<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  undo:'<path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/>',
  redo:'<path d="m15 14 5-5-5-5"/><path d="M20 9H9a5 5 0 0 0 0 10h3"/>',
  palette:'<path d="M12 3a9 9 0 1 0 0 18c1.2 0 2-.8 2-1.9 0-.5-.2-1-.5-1.3-.3-.4-.5-.8-.5-1.3 0-1 .8-1.9 1.9-1.9H17a4 4 0 0 0 4-4C21 6.4 17 3 12 3z"/><circle cx="7.5" cy="11" r="1"/><circle cx="10" cy="7" r="1"/><circle cx="14.5" cy="7" r="1"/>',
  image:'<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="m21 16-5-5-9 9"/>',
  eye:'<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
};
function icons(root = document) {
  root.querySelectorAll("i[data-i]").forEach(el => {
    if (el.dataset.done !== el.dataset.i) { el.innerHTML = `<svg viewBox="0 0 24 24">${ICONS[el.dataset.i] || ""}</svg>`; el.dataset.done = el.dataset.i; }
  });
}

async function api(path, body) {
  const opt = body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)};
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({error: "Resposta inválida do app"}));
  if (!r.ok || j.error) throw new Error(j.error || r.statusText);
  return j;
}
let toastT;
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("on"); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove("on"), 2600); }
function fmt(t) { t = Math.max(0, t || 0); const m = Math.floor(t / 60), s = t - m * 60; return `${String(m).padStart(2, "0")}:${s.toFixed(1).padStart(4, "0")}`; }
function fmtShort(t) { t = Math.round(t || 0); return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`; }
function hms(t) { t = Math.floor(t || 0); return `${Math.floor(t / 3600)}h${String(Math.floor(t % 3600 / 60)).padStart(2, "0")}m${String(t % 60).padStart(2, "0")}s`; }
function parseT(s) { s = String(s).trim().replace(",", "."); if (!s) return NaN; return s.split(":").reduce((a, p) => a * 60 + parseFloat(p), 0); }
function getP(o, path) { return path.split(".").reduce((a, k) => a?.[k], o); }
function setP(o, path, v) { const ks = path.split("."); const last = ks.pop(); ks.reduce((a, k) => a[k] ??= {}, o)[last] = v; }
async function pickFile(kind) {
  if (window.pywebview?.api?.pick_file) return await window.pywebview.api.pick_file(kind);
  return prompt("Cole o caminho completo do arquivo:") || null;
}
function copyText(t) {
  (navigator.clipboard?.writeText(t) || Promise.reject()).then(() => toast("Copiado!")).catch(() => {
    const ta = document.createElement("textarea"); ta.value = t; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); toast("Copiado!");
  });
}

const S = {tab: "biblioteca", lib: [], filt: {streamer: null, game: null, status: "all", q: ""}, P: null, dirty: false,
  defaults: null, hooks: [], cfg: {}, pane: "corte", groups: [], tasks: {}, jobRunning: false, lmReq: null};
const vid = $("#vid"), mus = $("#mus");

/* ============================== abas ============================== */
function setTab(t) {
  S.tab = t;
  $$(".tabs button").forEach(b => b.classList.toggle("active", b.dataset.tab === t));
  $$(".tab").forEach(s => s.classList.toggle("active", s.id === "tab-" + t));
  if (t === "biblioteca") loadLib();
  if (t !== "editor") pause();
  if (t === "editor") setTimeout(() => { S.need = true; FE.fit(); FE.draw(); renderTimeline(); }, 30);
}
$$(".tabs button").forEach(b => b.onclick = () => setTab(b.dataset.tab));
$$("[data-goto]").forEach(b => b.onclick = () => setTab(b.dataset.goto));
$("#btnOpenCortes").onclick = $("#btnLibOpen").onclick = () => api("/api/open", {target: "cortes"}).catch(e => toast(e.message));

/* ============================== biblioteca ============================== */
async function loadLib() {
  try { const j = await api("/api/library"); S.lib = j.items; } catch (e) { return; }
  renderLib(); fillClipSelect();
}
function libFiltered() {
  const f = S.filt, q = f.q.toLowerCase();
  return S.lib.filter(it => (!f.streamer || (it.streamer || "Sem streamer") === f.streamer)
    && (!f.game || (it.game || "Sem jogo") === f.game)
    && (f.status === "all" || (f.status === "ok" ? it.exists : !it.exists))
    && (!q || [it.name, it.streamer, it.game, it.title, it.date].join(" ").toLowerCase().includes(q)));
}
function renderLib() {
  const all = S.lib;
  const cnt = (key, def) => all.reduce((m, it) => (m[it[key] || def] = (m[it[key] || def] || 0) + 1, m), {});
  const sc = cnt("streamer", "Sem streamer"), gc = cnt("game", "Sem jogo");
  $("#libStreamers").innerHTML = `<button class="${!S.filt.streamer ? "active" : ""}" data-s="">Todos <span>${all.length}</span></button>` +
    Object.keys(sc).sort().map(s => `<button class="${S.filt.streamer === s ? "active" : ""}" data-s="${esc(s)}">${esc(s)} <span>${sc[s]}</span></button>`).join("");
  $$("#libStreamers button").forEach(b => b.onclick = () => { S.filt.streamer = b.dataset.s || null; renderLib(); });
  $("#libGames").innerHTML = Object.keys(gc).sort().map(g => `<button class="${S.filt.game === g ? "active" : ""}" data-g="${esc(g)}">${esc(g)}</button>`).join("") || '<span class="muted small-t">—</span>';
  $$("#libGames button").forEach(b => b.onclick = () => { S.filt.game = S.filt.game === b.dataset.g ? null : b.dataset.g; renderLib(); });

  const items = libFiltered();
  const exp = all.filter(i => i.exists).length;
  $("#libCount").textContent = `${all.length} corte${all.length === 1 ? "" : "s"} · ${exp} exportado${exp === 1 ? "" : "s"}`;
  if (!all.length) {
    $("#libGroups").innerHTML = `<div class="empty"><div class="big-ic"><i data-i="cut"></i></div><h2>Nenhum corte ainda</h2>
      <p class="muted">Cole o link de uma live em "Novo corte" e o app encontra os melhores momentos pra você.</p>
      <button class="btn primary" onclick="setTab('novo')"><i data-i="plus"></i> Criar cortes</button></div>`;
    icons(); return;
  }
  const tree = {};
  items.forEach(it => {
    const s = it.streamer || "Sem streamer", d = it.date || "Sem data", g = it.game || "Sem jogo";
    ((tree[s] ??= {})[d] ??= {})[g] ??= [];
    tree[s][d][g].push(it);
  });
  let h = "";
  Object.keys(tree).sort((a, b) => a.localeCompare(b)).forEach(s => {
    h += `<div class="g-streamer"><h2><span class="av">${esc(s[0] || "?").toUpperCase()}</span>${esc(s)}</h2>`;
    Object.keys(tree[s]).sort().reverse().forEach(d => {
      Object.keys(tree[s][d]).sort().forEach(g => {
        const list = tree[s][d][g].sort((a, b) => (a.batch || "").localeCompare(b.batch || "") || a.index - b.index);
        const dd = d.match(/^\d{4}-\d{2}-\d{2}$/) ? d.split("-").reverse().join("/") : d;
        h += `<div class="g-sub"><span class="tagd">${esc(dd)}</span><span class="tagg">${esc(g)}</span>
          <span class="muted small-t">${list.length} corte${list.length > 1 ? "s" : ""}</span>
          <button class="btn ghost small" data-folder="${esc(list[0].folder)}"><i data-i="folder"></i> Abrir pasta</button></div><div class="cards">`;
        list.forEach(it => h += cardHTML(it));
        h += "</div>";
      });
    });
    h += "</div>";
  });
  $("#libGroups").innerHTML = h || '<p class="muted">Nada encontrado com esses filtros.</p>';
  icons($("#libGroups"));
  $$("#libGroups [data-folder]").forEach(b => b.onclick = () => api("/api/open", {target: "folder", path: b.dataset.folder}));
  $$("#libGroups .ccard").forEach(c => {
    const id = c.dataset.id;
    c.onclick = e => { if (!e.target.closest(".acts")) openProject(id); };
    c.querySelector("[data-a=edit]").onclick = () => openProject(id);
    c.querySelector("[data-a=exp]").onclick = () => api(`/api/project/${id}/export`, {}).then(() => { toast("Exportando…"); pollTasks(); });
    const sh = c.querySelector("[data-a=show]");
    if (sh) sh.onclick = () => api("/api/open", {target: "file", path: S.lib.find(x => x.id === id).exported});
    c.querySelector("[data-a=del]").onclick = async () => {
      if (!confirm("Excluir este clipe do app? (o vídeo já exportado continua na pasta)")) return;
      await api(`/api/project/${id}/delete`, {}); if (S.P?.id === id) closeEditor(); loadLib();
    };
  });
}
function cardHTML(it) {
  const tk = S.tasks[it.id];
  let st = it.exists ? '<span class="st">✓</span>' : "";
  if (tk && (tk.state === "rodando" || tk.state === "fila")) st = `<span class="st run">${tk.state === "fila" ? "fila" : Math.round(tk.progress) + "%"}</span>`;
  const sc = it.kind === "sem_contexto";
  return `<div class="ccard" data-id="${it.id}">
    <div class="poster" style="background-image:url('/media/${it.id}/poster.jpg?v=${Math.round(it.updated || 0)}')">
      <span class="badge ${sc ? "sc" : ""}">${sc ? "Sem contexto" : "Melhor momento"}</span>${st}
      <span class="dur">${fmtShort(it.t_out - it.t_in)}</span></div>
    <div class="acts"><button data-a="edit" title="Editar"><i data-i="edit"></i></button>
      <button data-a="exp" title="Exportar"><i data-i="export"></i></button>
      ${it.exists ? '<button data-a="show" title="Mostrar arquivo"><i data-i="folder"></i></button>' : ""}
      <button data-a="del" title="Excluir"><i data-i="trash"></i></button></div>
    <div class="meta"><b>${esc(it.name || `Corte ${String(it.index).padStart(2, "0")}`)}</b><span>na live: ${hms((it.src_offset || 0) + it.t_in)}</span></div></div>`;
}
$("#libSearch").oninput = e => { S.filt.q = e.target.value; renderLib(); };
$$("#libStatus button").forEach(b => b.onclick = () => { $$("#libStatus button").forEach(x => x.classList.toggle("active", x === b)); S.filt.status = b.dataset.v; renderLib(); });

/* ============================== tarefas (exportação) ============================== */
async function pollTasks() {
  try { S.tasks = await api("/api/tasks"); } catch (e) { return; }
  const running = Object.values(S.tasks).filter(t => t.state === "rodando" || t.state === "fila").length;
  const b = $("#taskBadge");
  b.classList.toggle("hidden", !running);
  b.textContent = `Exportando ${running}…`;
  if (S.tab === "biblioteca" && (running || S._wasRunning)) loadLib();
  S._wasRunning = running > 0;
  if (S.P) updateExportUI();
}
setInterval(pollTasks, 1200);

/* ============================== novo corte ============================== */
const MODE_HINT = {
  melhores: "Começa antes do pico e termina depois da reação do chat.",
  sem_contexto: "Começa no meio da conversa e termina seco no pico: quem assiste fica preso até o fim tentando entender.",
  ambos: "Gera a quantidade escolhida de cada tipo.",
};
function segInit(sel, onPick) {
  $$(sel + " button").forEach(b => b.onclick = () => { $$(sel + " button").forEach(x => x.classList.toggle("active", x === b)); onPick && onPick(b.dataset.v); });
}
function segSet(sel, v) { $$(sel + " button").forEach(x => x.classList.toggle("active", String(x.dataset.v) === String(v))); }
function segGet(sel) { return $(sel + " button.active")?.dataset.v; }
segInit("#nMode", v => $("#nModeHint").textContent = MODE_HINT[v]);
$("#nDur").oninput = () => $("#nDurV").textContent = $("#nDur").value + " s";
$$(".stepper button").forEach(b => b.onclick = () => { const i = $("#nCount"); i.value = clamp((+i.value || 1) + +b.dataset.step, 1, 40); });
$("#btnPickVideo").onclick = async () => { const f = await pickFile("video"); if (f) { $("#nUrl").value = f; $("#nInfo").classList.add("hidden"); } };
$("#btnReadLink").onclick = async () => {
  const url = $("#nUrl").value.trim();
  if (!/^https?:/i.test(url)) return toast("Cole um link primeiro");
  const b = $("#btnReadLink"); b.disabled = true; b.textContent = "Lendo…";
  try {
    const i = await api("/api/info", {url, cookies: $("#nCookies").value});
    $("#nInfo").classList.remove("hidden");
    $("#nThumb").src = i.thumbnail || "";
    $("#nTitle").textContent = i.title;
    $("#nMeta").textContent = `${i.site} · ${hms(i.duration)}${i.is_live ? " · AO VIVO (espere terminar)" : ""}`;
    $("#nStreamer").value = i.streamer || ""; $("#nDate").value = i.date || ""; $("#nGame").value = i.game || "";
    $("#nGames").innerHTML = (i.games || []).map(g => `<option value="${esc(g)}">`).join("");
    if (i.games?.length > 1) toast(`Live com ${i.games.length} jogos: cada corte usa o jogo do momento`);
  } catch (e) { toast("Não consegui ler: " + e.message); }
  b.disabled = false; b.textContent = "Ler link";
};
$("#btnGenerate").onclick = async () => {
  const src = $("#nUrl").value.trim().replace(/^"|"$/g, "");
  if (!src) return toast("Cole um link ou escolha um arquivo");
  const isUrl = /^https?:/i.test(src);
  const multi = $("#nGames").options.length > 1;
  const params = {
    [isUrl ? "url" : "file"]: src,
    n_clips: +$("#nCount").value, duration: +$("#nDur").value, mode: segGet("#nMode"),
    use_chat: $("#nChat").checked, fast: $("#nFast").checked, subs: $("#nSubs").checked, hook: $("#nHook").checked,
    review_layout: $("#nReview").checked, choose_moments: $("#nChoose").checked, scenes: $("#nScenes").checked, spread: $("#nSpread").checked, auto_export: $("#nAuto").checked,
    model: $("#nModel").value, cookies: $("#nCookies").value, lang: $("#nLang").value || null, manual: $("#nManual").value,
    streamer: $("#nStreamer").value, date: $("#nDate").value, game: multi ? "" : $("#nGame").value,
    export: {quality: $("#nQuality").value, fps: 60, gpu: !!S.cfg?.last?.export?.gpu},
  };
  try { await api("/api/job/start", params); } catch (e) { return toast(e.message); }
  $("#runLog").textContent = ""; $("#btnRunOpen").classList.add("hidden");
  pollJob();
};
$("#btnRunCancel").onclick = () => api("/api/job/cancel", {});
$("#btnRunOpen").onclick = () => { const r = S.lastResult; if (r?.projects?.length) openProject(r.projects[0]); };
async function pollJob() {
  let j; try { j = await api("/api/job"); } catch (e) { return setTimeout(pollJob, 1500); }
  const was = S.jobRunning; S.jobRunning = j.running;
  $("#runBar").style.width = j.progress + "%"; $("#runPct").textContent = Math.round(j.progress) + "%";
  const log = j.log.join("\n"); if (log && $("#runLog").textContent !== log) { $("#runLog").textContent = log; $("#runLog").scrollTop = 1e9; }
  $("#btnGenerate").disabled = j.running; $("#btnRunCancel").classList.toggle("hidden", !j.running);
  $("#btnGenerate").innerHTML = j.running ? "Gerando…" : '<i data-i="spark"></i> Gerar cortes'; icons($("#btnGenerate"));
  if (j.layout_req && !S.lmReq) openLayoutModal(j.layout_req);
  if (j.moments_req && !MM.open) openMoments(j.moments_req);
  if (j.running) return setTimeout(pollJob, 700);
  if (was && j.result) { S.lastResult = j.result; $("#btnRunOpen").classList.remove("hidden"); toast(`${j.result.projects.length} cortes prontos!`); loadLib(); }
  if (was && j.error) toast("Erro: " + j.error.split("\n")[0]);
}

/* ============================== editor de retângulos ============================== */
class RectEditor {
  constructor(canvas, onChange) {
    this.c = canvas; this.x = canvas.getContext("2d"); this.L = {cam: null, game: null, split: 0.30};
    this.active = "cam"; this.src = null; this.sw = 16; this.sh = 9; this.onChange = onChange; this.drag = null;
    canvas.addEventListener("pointerdown", e => this.down(e));
    window.addEventListener("pointermove", e => this.move(e));
    window.addEventListener("pointerup", () => this.up());
  }
  setSource(src, w, h) { this.src = src; this.sw = w || 16; this.sh = h || 9; this.fit(); this.draw(); }
  fit() {
    this.c.style.width = "";
    let W = this.c.clientWidth; if (!W) return;
    let H = W * this.sh / this.sw;
    const maxH = this.maxH ? this.maxH() : 1e9;
    if (H > maxH) { H = maxH; W = H * this.sw / this.sh; this.c.style.width = W + "px"; }
    const dpr = window.devicePixelRatio || 1;
    this.c.width = Math.round(W * dpr); this.c.height = Math.round(H * dpr); this.c.style.height = H + "px";
  }
  pt(e) { const b = this.c.getBoundingClientRect(); return [clamp((e.clientX - b.left) / b.width, 0, 1), clamp((e.clientY - b.top) / b.height, 0, 1)]; }
  hit(p) {
    const b = this.c.getBoundingClientRect(), tx = 12 / b.width, ty = 12 / b.height;
    for (const key of [this.active, this.active === "cam" ? "game" : "cam"]) {
      const r = this.L[key]; if (!r) continue;
      const [x, y, w, h] = r;
      const cs = {tl: [x, y], tr: [x + w, y], bl: [x, y + h], br: [x + w, y + h]};
      for (const [c, [cx, cy]] of Object.entries(cs)) if (Math.abs(p[0] - cx) < tx && Math.abs(p[1] - cy) < ty) return {key, mode: "resize", corner: c};
      if (p[0] > x && p[0] < x + w && p[1] > y && p[1] < y + h) return {key, mode: "move"};
    }
    return null;
  }
  down(e) {
    if (!this.src) return;
    const p = this.pt(e), h = this.hit(p);
    if (h) { if (h.key !== this.active) { this.active = h.key; this.onTool && this.onTool(h.key); } this.drag = {...h, p0: p, r0: [...this.L[h.key]]}; }
    else this.drag = {key: this.active, mode: "new", p0: p};
    e.preventDefault();
  }
  move(e) {
    if (!this.drag) { if (this.src && e.target === this.c) { const h = this.hit(this.pt(e)); this.c.style.cursor = !h ? "crosshair" : h.mode === "move" ? "move" : (h.corner === "tl" || h.corner === "br") ? "nwse-resize" : "nesw-resize"; } return; }
    const p = this.pt(e), d = this.drag; let r;
    if (d.mode === "new") r = [Math.min(d.p0[0], p[0]), Math.min(d.p0[1], p[1]), Math.abs(p[0] - d.p0[0]), Math.abs(p[1] - d.p0[1])];
    else if (d.mode === "move") { const [x, y, w, h] = d.r0; r = [clamp(x + p[0] - d.p0[0], 0, 1 - w), clamp(y + p[1] - d.p0[1], 0, 1 - h), w, h]; }
    else {
      let x1 = d.r0[0], y1 = d.r0[1], x2 = x1 + d.r0[2], y2 = y1 + d.r0[3];
      if (d.corner.includes("l")) x1 = p[0]; if (d.corner.includes("r")) x2 = p[0];
      if (d.corner.includes("t")) y1 = p[1]; if (d.corner.includes("b")) y2 = p[1];
      r = [Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1)];
    }
    if (r[2] > 0.02 && r[3] > 0.02) { this.L[d.key] = r.map(v => +v.toFixed(4)); this.draw(); this.onChange && this.onChange(false); }
  }
  up() { if (this.drag) { this.drag = null; this.onChange && this.onChange(true); } }
  draw() {
    const c = this.c, x = this.x, W = c.width, H = c.height; if (!W) return;
    x.clearRect(0, 0, W, H);
    if (this.src) { try { x.drawImage(this.src, 0, 0, W, H); } catch (e) {} }
    const dpr = window.devicePixelRatio || 1;
    const show = (key, col, label, dash) => {
      const r = this.L[key]; if (!r) return;
      const [rx, ry, rw, rh] = [r[0] * W, r[1] * H, r[2] * W, r[3] * H];
      x.save(); x.fillStyle = col + "26"; x.fillRect(rx, ry, rw, rh);
      x.lineWidth = (this.active === key ? 3 : 2) * dpr; x.strokeStyle = col; if (dash) x.setLineDash([8 * dpr, 5 * dpr]);
      x.strokeRect(rx, ry, rw, rh); x.setLineDash([]);
      x.font = `700 ${11 * dpr}px Segoe UI, sans-serif`; const tw = x.measureText(label).width;
      x.fillStyle = col; x.fillRect(rx, ry, tw + 12 * dpr, 18 * dpr);
      x.fillStyle = key === "cam" ? "#fff" : "#161210"; x.fillText(label, rx + 6 * dpr, ry + 13 * dpr);
      if (this.active === key) for (const [hx, hy] of [[rx, ry], [rx + rw, ry], [rx, ry + rh], [rx + rw, ry + rh]]) {
        x.fillStyle = "#F8F4EC"; x.strokeStyle = col; x.lineWidth = 2 * dpr; x.fillRect(hx - 5 * dpr, hy - 5 * dpr, 10 * dpr, 10 * dpr); x.strokeRect(hx - 5 * dpr, hy - 5 * dpr, 10 * dpr, 10 * dpr);
      }
      x.restore();
    };
    show("game", "#F3EDE3", "JOGO", true); show("cam", "#E07A2E", "CÂMERA", false);
  }
}

/* ============================== composição 9:16 (prévia) ============================== */
function defaultGameRect(vw, vh, W, gameH) {
  const t = W / gameH;
  if (vw / vh > t) { const w = vh * t / vw; return [(1 - w) / 2, 0, w, 1]; }
  const h = vw / t / vh; return [0, (1 - h) / 2, 1, h];
}
function drawCover(ctx, src, vw, vh, r, dx, dy, dw, dh) {
  let sx = r[0] * vw, sy = r[1] * vh, sw = r[2] * vw, sh = r[3] * vh;
  const ta = dw / dh;
  if (sw / sh > ta) { const n = sh * ta; sx += (sw - n) / 2; sw = n; } else { const n = sw / ta; sy += (sh - n) / 2; sh = n; }
  try { ctx.drawImage(src, sx, sy, sw, sh, dx, dy, dw, dh); } catch (e) {}
}
function compose(ctx, W, H, src, vw, vh, L, filt = "") {
  ctx.fillStyle = "#000"; ctx.fillRect(0, 0, W, H);
  if (!src || !vw) return;
  const camH = Math.round(H * (L.split || 0.30)), gameH = H - camH;
  ctx.save(); ctx.filter = filt || "none";
  drawCover(ctx, src, vw, vh, L.game || defaultGameRect(vw, vh, W, gameH), 0, camH, W, gameH);
  if (L.cam) drawCover(ctx, src, vw, vh, L.cam, 0, 0, W, camH);
  else { ctx.filter = (filt ? filt + " " : "") + "blur(10px) brightness(0.9)"; drawCover(ctx, src, vw, vh, [0, 0, 1, 1], -10, -10, W + 20, camH + 20); }
  ctx.restore();
}
/* ---- cor (mesmos números do ffmpeg, aproximados no navegador) ---- */
function colorCss(c) {
  if (!c) return "";
  const f = [];
  if (Math.abs(c.brightness) > 1e-3) f.push(`brightness(${(1 + c.brightness * 1.5).toFixed(3)})`);
  if (Math.abs(c.contrast - 1) > 1e-3) f.push(`contrast(${c.contrast.toFixed(3)})`);
  if (Math.abs(c.saturation - 1) > 1e-3) f.push(`saturate(${c.saturation.toFixed(3)})`);
  return f.join(" ");
}
function colorOverlay(ctx, W, H, c) {
  if (!c) return;
  if (Math.abs(c.temp) > 1e-3) {
    ctx.save(); ctx.globalCompositeOperation = "soft-light";
    ctx.fillStyle = c.temp > 0 ? `rgba(255,128,20,${(0.55 * c.temp).toFixed(3)})` : `rgba(30,110,255,${(-0.55 * c.temp).toFixed(3)})`;
    ctx.fillRect(0, 0, W, H); ctx.restore();
  }
  if (c.vignette > 1e-3) {
    const g = ctx.createRadialGradient(W / 2, H / 2, Math.min(W, H) * (0.62 - 0.3 * c.vignette), W / 2, H / 2, Math.hypot(W, H) / 2);
    g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, `rgba(0,0,0,${(0.85 * c.vignette).toFixed(3)})`);
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  }
}
const LOOKS = [
  {id: "original", n: "Original", v: {brightness: 0, contrast: 1, saturation: 1, temp: 0, sharpen: 0, vignette: 0}},
  {id: "vibrante", n: "Vibrante", v: {brightness: 0.02, contrast: 1.08, saturation: 1.38, temp: 0.05, sharpen: 0.4, vignette: 0}},
  {id: "cinema", n: "Cinema", v: {brightness: -0.02, contrast: 1.15, saturation: 0.85, temp: -0.2, sharpen: 0.3, vignette: 0.45}},
  {id: "quente", n: "Quente", v: {brightness: 0.02, contrast: 1.05, saturation: 1.12, temp: 0.55, sharpen: 0.2, vignette: 0.15}},
  {id: "frio", n: "Frio", v: {brightness: 0, contrast: 1.06, saturation: 1.0, temp: -0.55, sharpen: 0.2, vignette: 0.15}},
  {id: "pb", n: "P&B", v: {brightness: 0, contrast: 1.2, saturation: 0, temp: 0, sharpen: 0.4, vignette: 0.3}},
  {id: "retro", n: "Retrô", v: {brightness: 0.03, contrast: 0.9, saturation: 0.72, temp: 0.4, sharpen: 0, vignette: 0.4}},
  {id: "nitido", n: "Nítido", v: {brightness: 0, contrast: 1.1, saturation: 1.15, temp: 0, sharpen: 1.0, vignette: 0}},
];
function groupWords(words, maxW, maxC = 18) {
  const groups = []; let cur = [];
  for (const w of words) {
    if (cur.length) {
      const txt = [...cur, w].map(x => x.w).join(" ");
      if (cur.length >= maxW || txt.length > maxC || w.s - cur[cur.length - 1].e > 0.6) { groups.push(cur); cur = []; }
    }
    cur.push(w);
    if (/[.!?,;:…]$/.test(w.w)) { groups.push(cur); cur = []; }
  }
  if (cur.length) groups.push(cur);
  groups.forEach((g, i) => { g.start = g[0].s; const nx = groups[i + 1] ? groups[i + 1][0].s : 1e9; g.end = Math.min(g[g.length - 1].e + 0.35, nx); });
  return groups;
}
function drawSubs(ctx, W, H, g, i, st) {
  const fs = W * 0.075 * st.size * 0.9;
  ctx.font = `900 ${fs}px "${st.font}", "Arial Black", sans-serif`;
  const words = g.map(w => st.upper ? w.w.toUpperCase() : w.w);
  const sc = st.pop ? 1.15 : 1, sp = ctx.measureText(" ").width;
  const base = words.map(w => ctx.measureText(w).width);
  const wid = base.map((w, j) => w * (j === i ? sc : 1));
  let x = W / 2 - (wid.reduce((a, b) => a + b, 0) + sp * (words.length - 1)) / 2;
  const y = H * st.y, lw = Math.max(0, W * 0.0065 * st.outline) * 2;
  ctx.textBaseline = "middle"; ctx.lineJoin = "round"; ctx.textAlign = "center";
  words.forEach((w, j) => {
    ctx.save(); ctx.translate(x + wid[j] / 2, y); if (j === i) ctx.scale(sc, sc);
    ctx.shadowColor = "rgba(0,0,0,.45)"; ctx.shadowOffsetY = W * 0.003;
    if (lw > 0) { ctx.strokeStyle = "#000"; ctx.lineWidth = lw; ctx.strokeText(w, 0, 0); }
    ctx.shadowColor = "transparent"; ctx.fillStyle = j === i ? st.hl : st.color; ctx.fillText(w, 0, 0);
    ctx.restore(); x += wid[j] + sp;
  });
}
function drawHook(ctx, W, H, hk, font) {
  const fs = W * 0.05 * 0.9, pad = W * 0.012, maxW = W - 2 * (60 * W / 1080) - 2 * pad;
  ctx.font = `900 ${fs}px "${font}", "Arial Black", sans-serif`;
  const lines = []; let cur = "";
  for (const wd of hk.text.toUpperCase().split(/\s+/)) { const t = cur ? cur + " " + wd : wd; if (ctx.measureText(t).width > maxW && cur) { lines.push(cur); cur = wd; } else cur = t; }
  if (cur) lines.push(cur);
  let y = H * 0.035 + pad; ctx.textAlign = "center"; ctx.textBaseline = "middle";
  for (const ln of lines) {
    const w = ctx.measureText(ln).width, lh = fs * 1.2;
    ctx.fillStyle = hk.bg || "#F8F4EC"; ctx.fillRect(W / 2 - w / 2 - pad, y - pad, w + pad * 2, lh + pad * 2);
    ctx.fillStyle = hk.color || "#161210"; ctx.fillText(ln, W / 2, y + lh / 2 + fs * 0.04);
    y += lh + pad * 2;
  }
}

/* ============================== editor ============================== */
const pv = $("#pv"), pctx = pv.getContext("2d");
let AC = null, gainNode = null;
const FE = new RectEditor($("#fCanvas"), done => { S.P.layout = {...S.P.layout, cam: FE.L.cam, game: FE.L.game}; markDirty(); });
FE.onTool = k => segSet("#fTool", k);
segInit("#fTool", v => { FE.active = v; FE.draw(); });

function closeEditor() { S.P = null; pause(); vid.removeAttribute("src"); $("#ed").classList.remove("on"); $("#edEmpty").classList.remove("hidden"); }
async function openProject(id) {
  if (S.dirty) await saveNow();
  let p; try { p = await api("/api/project/" + id); } catch (e) { return toast(e.message); }
  pause();
  S.P = p; S.dirty = false;
  p.layout ??= {}; p.layout.split ??= 0.30;
  p.style = {...S.defaults.style, ...p.style}; p.audio = {...S.defaults.audio, ...p.audio}; p.export = {...S.defaults.export, ...p.export};
  p.hook ??= {enabled: false, text: ""}; p.post ??= {};
  p.color = {...S.defaults.color, ...p.color}; p.fx = {...S.defaults.fx, ...p.fx};
  $("#edEmpty").classList.add("hidden"); $("#ed").classList.add("on");
  setTab("editor");
  vid.src = `/media/${id}/${p.segment}`;
  vid.onloadedmetadata = () => { vid.currentTime = p.t_in; FE.setSource(vid, vid.videoWidth, vid.videoHeight); };
  vid.onloadeddata = () => { S.need = true; };
  vid.onseeked = () => { S.need = true; if (S.pane === "enquadrar") FE.draw(); };
  $("#trkV").style.backgroundImage = `url('/media/${id}/thumbs.jpg')`;
  $("#trkA").style.backgroundImage = `url('/media/${id}/wave.png')`;
  setMusic(p.audio.music);
  FE.L = {cam: p.layout.cam || null, game: p.layout.game || null, split: p.layout.split};
  fillFields(); rebuildGroups(); renderWords(); renderTimeline(); fillClipSelect(); updateExportUI();
  histReset(); applyRate(); drawLooks(); $("#mVal").textContent = "— LUFS"; $("#mNeedle").classList.add("hidden");
  $("#edSave").textContent = "salvo"; $("#edSave").classList.remove("dirty");
  S.need = true;
}
function fillClipSelect() {
  const P = S.P; if (!P) return;
  const list = S.lib.filter(i => i.batch === P.batch).sort((a, b) => a.index - b.index);
  if (!list.find(i => i.id === P.id)) list.unshift({id: P.id, index: P.index, name: P.name, kind: P.kind});
  $("#edClip").innerHTML = list.map(i => `<option value="${i.id}" ${i.id === P.id ? "selected" : ""}>${String(i.index).padStart(2, "0")} · ${esc(i.name || (i.kind === "sem_contexto" ? "Sem contexto" : "Melhor momento"))}</option>`).join("");
  $("#edCrumb").textContent = [P.streamer, P.game, P.date?.split("-").reverse().join("/")].filter(Boolean).join(" · ");
  S.batchList = list;
}
$("#edClip").onchange = e => openProject(e.target.value);
$("#edPrev").onclick = () => stepClip(-1); $("#edNext").onclick = () => stepClip(1);
function stepClip(d) { const l = S.batchList || [], i = l.findIndex(x => x.id === S.P?.id); if (l[i + d]) openProject(l[i + d].id); }

/* ---- painéis (rail) ---- */
$$(".rail button").forEach(b => b.onclick = () => {
  S.pane = b.dataset.pane;
  $$(".rail button").forEach(x => x.classList.toggle("active", x === b));
  $$(".pane").forEach(x => x.classList.toggle("active", x.id === "pane-" + S.pane));
  if (S.pane === "enquadrar") setTimeout(() => { FE.fit(); FE.draw(); }, 10);
});

/* ---- campos ligados ao projeto ---- */
const pct = v => Math.round(v * 100) + "%";
const FIELDS = [
  ["#eName", "name", "text"], ["#eStreamer", "streamer", "text"], ["#eDate", "date", "text"], ["#eGame", "game", "text"],
  ["#fSplit", "layout.split", "range", v => { $("#fGameV").textContent = pct(1 - v); return pct(v); }, "#fSplitV"],
  ["#sOn", "style.enabled", "check"], ["#sFont", "style.font", "text"], ["#sColor", "style.color", "text"], ["#sHl", "style.hl", "text"],
  ["#sSize", "style.size", "range", pct, "#sSizeV"], ["#sOut", "style.outline", "range", v => (+v).toFixed(1), "#sOutV"],
  ["#sY", "style.y", "range", pct, "#sYV"], ["#sUpper", "style.upper", "check"], ["#sPop", "style.pop", "check"],
  ["#sOff", "style.offset", "range", v => (v > 0 ? "+" : "") + v + " ms", "#sOffV"],
  ["#hOn", "hook.enabled", "check"], ["#hText", "hook.text", "text"],
  ["#aVol", "audio.volume", "range", pct, "#aVolV"], ["#aNorm", "audio.normalize", "check"], ["#aDen", "audio.denoise", "check"],
  ["#aFi", "audio.fade_in", "range", v => (+v).toFixed(1) + " s", "#aFiV"], ["#aFo", "audio.fade_out", "range", v => (+v).toFixed(1) + " s", "#aFoV"],
  ["#aMv", "audio.music_vol", "range", pct, "#aMvV"], ["#xGpu", "export.gpu", "check"],
  ["#aDuck", "audio.duck", "check"], ["#xSrt", "export.srt", "check"],
  ["#eVfi", "fx.vfade_in", "range", v => (+v).toFixed(1) + " s", "#eVfiV"], ["#eVfo", "fx.vfade_out", "range", v => (+v).toFixed(1) + " s", "#eVfoV"],
  ["#cBri", "color.brightness", "range", v => (v > 0 ? "+" : "") + Math.round(v * 100), "#cBriV"],
  ["#cCon", "color.contrast", "range", pct, "#cConV"], ["#cSat", "color.saturation", "range", pct, "#cSatV"],
  ["#cTmp", "color.temp", "range", v => v == 0 ? "neutra" : (v > 0 ? "quente +" : "fria ") + Math.round(v * 100), "#cTmpV"],
  ["#cShp", "color.sharpen", "range", pct, "#cShpV"], ["#cVig", "color.vignette", "range", pct, "#cVigV"],
  ["#pTitle", "post.titulo", "text"], ["#pCap", "post.legenda", "text"], ["#pTags", "post.hashtags", "text"],
];
const SEGS = [["#eKind", "kind", String], ["#eSpeed", "fx.speed", Number], ["#sWords", "style.max_words", Number], ["#xQ", "export.quality", String], ["#xFps", "export.fps", Number]];
FIELDS.forEach(([sel, path, type, f, lab]) => {
  const el = $(sel);
  el.addEventListener(type === "check" ? "change" : "input", () => {
    if (!S.P) return;
    const v = type === "check" ? el.checked : type === "range" ? parseFloat(el.value) : el.value;
    setP(S.P, path, v); if (lab) $(lab).textContent = f(v);
    afterChange(path); markDirty();
  });
});
SEGS.forEach(([sel, path, cast]) => segInit(sel, v => { if (!S.P) return; setP(S.P, path, cast(v)); afterChange(path); markDirty(); }));
function fillFields() {
  const P = S.P;
  FIELDS.forEach(([sel, path, type, f, lab]) => {
    const el = $(sel), v = getP(P, path);
    if (type === "check") el.checked = !!v; else el.value = v ?? "";
    if (lab) $(lab).textContent = f(v ?? 0);
  });
  SEGS.forEach(([sel, path]) => segSet(sel, getP(P, path)));
  $("#eIn").value = fmt(P.t_in); $("#eOut").value = fmt(P.t_out); $("#eDur").textContent = durTxt();
  markLook();
  $("#ePath").textContent = "Será salvo em: " + (P.target || ""); $("#xPath").textContent = P.target || "";
}
function afterChange(path) {
  const P = S.P;
  if (path.startsWith("style") || path === "words") { rebuildGroups(); renderTimeline(); }
  if (path === "style.enabled" || path === "hook.enabled" || path === "hook.text") renderTimeline();
  if (path === "layout.split") { FE.L.split = P.layout.split; }
  if (path === "audio.volume" && gainNode) gainNode.gain.value = P.audio.volume;
  if (path === "audio.music_vol") mus.volume = clamp(P.audio.music_vol, 0, 1);
  if (path === "hook.text" && P.hook.text && !P.hook.enabled) { P.hook.enabled = true; $("#hOn").checked = true; }
  if (path === "fx.speed") { applyRate(); $("#eDur").textContent = durTxt(); renderTimeline(); }
  if (path.startsWith("color.")) { P.color.look = ""; markLook(); }
  if (path.startsWith("audio.") || path.startsWith("fx.")) $("#mVal").textContent = "— LUFS (meça de novo)";
  S.need = true;
}

/* ---- salvar ---- */
function markDirty() {
  if (!S.restoring) histPush();
  S.dirty = true; const s = $("#edSave"); s.textContent = "salvando…"; s.classList.add("dirty");
  clearTimeout(S.saveT); S.saveT = setTimeout(saveNow, 700);
}
async function saveNow() {
  const P = S.P; if (!P || !S.dirty) return;
  S.dirty = false; clearTimeout(S.saveT);
  const body = {}; EDIT_KEYS.forEach(k => body[k] = P[k]);
  try {
    const j = await api("/api/project/" + P.id, body);
    P.target = j.target; $("#ePath").textContent = "Será salvo em: " + j.target; $("#xPath").textContent = j.target;
    $("#edSave").textContent = "salvo ✓"; $("#edSave").classList.remove("dirty");
    const li = S.lib.find(i => i.id === P.id); if (li) Object.assign(li, {name: P.name, kind: P.kind, streamer: P.streamer, game: P.game, date: P.date, t_in: P.t_in, t_out: P.t_out});
  } catch (e) { S.dirty = true; toast("Erro ao salvar: " + e.message); }
}
window.addEventListener("beforeunload", () => { if (S.dirty) saveNow(); });

/* ---- corte ---- */
function setInOut(tin, tout, seekTo) {
  const P = S.P, D = P.seg_dur;
  tin = clamp(tin, 0, D - 1); tout = clamp(tout, tin + 1, D);
  P.t_in = +tin.toFixed(2); P.t_out = +tout.toFixed(2);
  $("#eIn").value = fmt(P.t_in); $("#eOut").value = fmt(P.t_out); $("#eDur").textContent = durTxt();
  if (seekTo !== undefined) vid.currentTime = seekTo;
  renderTimeline(); renderWordsState(); markDirty();
}
$("#eIn").onchange = () => { const t = parseT($("#eIn").value); if (!isNaN(t)) setInOut(t, S.P.t_out, t); };
$("#eOut").onchange = () => { const t = parseT($("#eOut").value); if (!isNaN(t)) setInOut(S.P.t_in, t, t); };
$$("[data-n]").forEach(b => b.onclick = () => {
  const [w, d] = b.dataset.n.split(":"); const P = S.P;
  if (w === "in") setInOut(P.t_in + +d, P.t_out, P.t_in + +d); else setInOut(P.t_in, P.t_out + +d, P.t_out + +d - 0.5);
});
$("#eRestore").onclick = () => setInOut(S.P.orig_in, S.P.orig_out, S.P.orig_in);
$("#eDelete").onclick = async () => {
  if (!confirm("Excluir este clipe do app?")) return;
  const id = S.P.id, l = S.batchList || [], i = l.findIndex(x => x.id === id), nx = l[i + 1] || l[i - 1];
  await api(`/api/project/${id}/delete`, {}); S.dirty = false; await loadLib();
  if (nx && nx.id !== id) openProject(nx.id); else { closeEditor(); setTab("biblioteca"); }
};

/* ---- enquadrar ---- */
$("#fNoCam").onclick = () => { FE.L.cam = null; S.P.layout.cam = null; FE.active = "game"; segSet("#fTool", "game"); FE.draw(); markDirty(); S.need = true; };
$("#fAutoGame").onclick = () => { FE.L.game = null; S.P.layout.game = null; FE.draw(); markDirty(); S.need = true; };
$("#fSaveDefault").onclick = async () => { await saveNow(); await api(`/api/project/${S.P.id}/save_layout_default`, {}); toast("Enquadramento salvo para " + (S.P.streamer || "o padrão")); };
$("#fApplyBatch").onclick = async () => { await saveNow(); const j = await api(`/api/project/${S.P.id}/apply_batch`, {keys: ["layout"]}); toast(`Aplicado em ${j.count} clipes`); };

/* ---- legenda ---- */
const PRESETS = [
  {n: "Clássico", font: "Arial Black", color: "#FFFFFF", hl: "#FFD400"},
  {n: "Neon", font: "Arial Black", color: "#FFFFFF", hl: "#39FF14"},
  {n: "Café", font: "Arial Black", color: "#F8F4EC", hl: "#E0A86A"},
  {n: "Impacto", font: "Impact", color: "#FFFFFF", hl: "#FF3B30"},
];
$("#sPresets").innerHTML = PRESETS.map((p, i) => `<button data-p="${i}" style="font-family:'${p.font}';color:${p.color}">${p.n.toUpperCase().slice(0, 4)}<span style="color:${p.hl}">${p.n.toUpperCase().slice(4) || "!"}</span></button>`).join("");
$$("#sPresets button").forEach(b => b.onclick = () => { if (!S.P) return; Object.assign(S.P.style, PRESETS[b.dataset.p]); delete S.P.style.n; fillFields(); afterChange("style"); markDirty(); });
$("#sYSplit").onclick = () => { S.P.style.y = S.P.layout.split; fillFields(); afterChange("style"); markDirty(); };
$("#hPreset").onchange = e => { if (!e.target.value) return; S.P.hook.text = e.target.value; S.P.hook.enabled = true; fillFields(); afterChange("hook.text"); markDirty(); e.target.value = ""; };
$("#sStyleDefault").onclick = async () => { const st = {...S.P.style}; delete st.offset; await api("/api/style_default", st); toast("Estilo salvo como padrão para os próximos cortes"); };
$("#sApplyBatch").onclick = async () => { await saveNow(); const j = await api(`/api/project/${S.P.id}/apply_batch`, {keys: ["style"]}); toast(`Estilo aplicado em ${j.count} clipes`); };
$("#sRetrans").onclick = async () => {
  if (!confirm("Refazer a legenda com a IA? As edições de texto deste clipe serão substituídas.")) return;
  await saveNow();
  const last = S.cfg?.last || {};
  await api(`/api/project/${S.P.id}/transcribe`, {model: last.model || "small", lang: last.lang ?? "pt"});
  toast("Gerando legenda… pode levar alguns segundos"); S.waitTrans = S.P.id;
};
function rebuildGroups() {
  const P = S.P, off = (P.style.offset || 0) / 1000;
  const ws = (P.words || []).filter(w => (w.w || "").trim()).map(w => ({s: w.s + off, e: w.e + off, w: w.w}));
  S.groups = groupWords(ws, P.style.max_words || 3);
}
function renderWords() {
  const box = $("#sWordsList"), P = S.P;
  if (!P.words?.length) { box.innerHTML = '<span class="muted small-t">Sem fala detectada. Use "Refazer legenda".</span>'; return; }
  box.innerHTML = P.words.map((w, i) => `<span data-w="${i}">${esc(w.w)}</span>`).join("");
  renderWordsState();
  box.querySelectorAll("span[data-w]").forEach(sp => {
    sp.onclick = () => { if (!sp.isContentEditable) vid.currentTime = P.words[+sp.dataset.w].s; };
    sp.ondblclick = () => { sp.contentEditable = "true"; sp.classList.add("edit"); sp.focus(); document.getSelection().selectAllChildren(sp); };
    sp.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); sp.blur(); } if (e.key === "Escape") { sp.textContent = P.words[+sp.dataset.w].w; sp.blur(); } };
    sp.onblur = () => {
      if (!sp.isContentEditable) return;
      sp.contentEditable = "false"; sp.classList.remove("edit");
      const i = +sp.dataset.w, t = sp.textContent.trim();
      if (t === P.words[i].w) return;
      if (!t) P.words.splice(i, 1);
      else { const parts = t.split(/\s+/); if (parts.length === 1) P.words[i].w = t; else {
        const w = P.words[i], step = (w.e - w.s) / parts.length;
        P.words.splice(i, 1, ...parts.map((p, k) => ({...w, w: p, s: +(w.s + k * step).toFixed(3), e: +(w.s + (k + 1) * step).toFixed(3), first: k === 0 && w.first})));
      } }
      renderWords(); afterChange("words"); markDirty();
    };
  });
}
function renderWordsState() {
  const P = S.P; if (!P) return;
  $$("#sWordsList span[data-w]").forEach(sp => { const w = P.words[+sp.dataset.w]; sp.classList.toggle("out", !w || w.e < P.t_in || w.s > P.t_out); });
}

/* ---- áudio ---- */
function setMusic(path) {
  $("#aMusicName").textContent = path ? path.split(/[\\/]/).pop() : "Nenhuma";
  $("#aMusicName").classList.toggle("muted", !path);
  if (path) { mus.src = "/file?p=" + encodeURIComponent(path); mus.volume = clamp(S.P.audio.music_vol, 0, 1); } else { mus.pause(); mus.removeAttribute("src"); }
}
$("#aMusicPick").onclick = async () => { const f = await pickFile("audio"); if (!f) return; S.P.audio.music = f; setMusic(f); markDirty(); };
$("#aMusicDel").onclick = () => { S.P.audio.music = null; setMusic(null); markDirty(); };

/* ---- exportar ---- */
async function exportCurrent() { await saveNow(); await api(`/api/project/${S.P.id}/export`, {}); toast("Exportando…"); pollTasks(); }
$("#xGo").onclick = exportCurrent;
$("#edExportTop").onclick = () => { $(".rail [data-pane=exportar]").click(); exportCurrent(); };
$("#xAll").onclick = async () => { await saveNow(); for (const it of S.batchList || []) await api(`/api/project/${it.id}/export`, {}); toast(`Exportando ${(S.batchList || []).length} clipes…`); pollTasks(); };
$("#xShow").onclick = () => { const t = S.tasks[S.P.id]; api("/api/open", {target: "file", path: (t && t.state === "ok" && t.msg) || S.P.exported}); };
$$("[data-copy]").forEach(b => b.onclick = e => { e.preventDefault(); copyText($("#" + b.dataset.copy).value); });
function updateExportUI() {
  const P = S.P, t = S.tasks[P.id];
  const on = t && (t.state === "rodando" || t.state === "fila");
  $("#xProg").classList.toggle("hidden", !t || t.kind !== "export");
  if (t && t.kind === "export") {
    $("#xBar").style.width = (t.state === "ok" ? 100 : t.progress) + "%";
    $("#xSt").textContent = {fila: "na fila", rodando: Math.round(t.progress) + "%", ok: "pronto ✓", erro: "erro", cancelado: "cancelado"}[t.state] || "";
    if (t.state === "erro" && !t._shown) { t._shown = 1; toast("Erro na exportação: " + (t.msg || "").split("\n")[0]); }
  }
  $("#xGo").disabled = !!on;
  $("#xShow").classList.toggle("hidden", !((t && t.state === "ok") || P.exported));
  if (S.waitTrans === P.id && t && t.kind === "transcribe" && t.state !== "rodando" && t.state !== "fila") {
    S.waitTrans = null;
    if (t.state === "ok") api("/api/project/" + P.id).then(np => { P.words = np.words; rebuildGroups(); renderWords(); renderTimeline(); toast("Legenda refeita!"); });
    else toast("Falha na legenda: " + (t.msg || "").split("\n")[0]);
  }
}

/* ============================== player ============================== */
function ensureAudio() {
  if (AC) return;
  try { AC = new (window.AudioContext || window.webkitAudioContext)(); const s = AC.createMediaElementSource(vid); gainNode = AC.createGain(); s.connect(gainNode).connect(AC.destination); gainNode.gain.value = S.P.audio.volume; } catch (e) { AC = null; }
}
function play() {
  const P = S.P; if (!P) return;
  ensureAudio(); AC?.resume();
  if (vid.currentTime < P.t_in - 0.05 || vid.currentTime >= P.t_out - 0.05) vid.currentTime = P.t_in;
  vid.play().catch(() => {});
  if (P.audio.music && mus.src) { mus.currentTime = mus.duration ? (vid.currentTime - P.t_in) % mus.duration : 0; mus.play().catch(() => {}); }
}
function pause() { vid.pause(); mus.pause(); }
function togglePlay() { vid.paused ? play() : pause(); }
vid.onplay = vid.onpause = () => { $("#tPlay").innerHTML = `<i data-i="${vid.paused ? "play" : "pause"}"></i>`; icons($("#tPlay")); };
$("#tPlay").onclick = togglePlay;
$("#tBack").onclick = () => { vid.currentTime = Math.max(0, vid.currentTime - 2); };
$("#tFwd").onclick = () => { vid.currentTime = Math.min(S.P.seg_dur, vid.currentTime + 2); };
$("#tSetIn").onclick = () => setInOut(vid.currentTime, S.P.t_out);
$("#tSetOut").onclick = () => setInOut(S.P.t_in, vid.currentTime);
document.addEventListener("keydown", e => {
  if (S.tab !== "editor" || !S.P || e.target.closest("input,textarea,select,[contenteditable=true]")) return;
  if (e.code === "Space") { e.preventDefault(); togglePlay(); }
  else if (e.key === "i" || e.key === "I") $("#tSetIn").click();
  else if (e.key === "o" || e.key === "O") $("#tSetOut").click();
  else if (e.key === "ArrowLeft") vid.currentTime = Math.max(0, vid.currentTime - (e.shiftKey ? 1 : 1 / 30));
  else if (e.key === "ArrowRight") vid.currentTime = Math.min(S.P.seg_dur, vid.currentTime + (e.shiftKey ? 1 : 1 / 30));
  else if ((e.ctrlKey || e.metaKey) && e.key === "s") { e.preventDefault(); saveNow(); }
  else if ((e.ctrlKey || e.metaKey) && (e.key === "z" || e.key === "Z")) { e.preventDefault(); e.shiftKey ? redo() : undo(); }
  else if ((e.ctrlKey || e.metaKey) && (e.key === "y" || e.key === "Y")) { e.preventDefault(); redo(); }
  else if (e.key === "k" || e.key === "K") pause();
  else if (e.key === "l" || e.key === "L") play();
  else if (e.key === "j" || e.key === "J") { vid.currentTime = Math.max(0, vid.currentTime - 2); }
});

/* ---- desfazer / refazer ---- */
const EDIT_KEYS = ["name", "kind", "streamer", "date", "game", "t_in", "t_out", "layout", "style", "hook", "audio", "export", "post", "words", "color", "fx"];
function snap() { const o = {}; EDIT_KEYS.forEach(k => o[k] = S.P[k]); return JSON.stringify(o); }
function histReset() { clearTimeout(S.histT); S.histT = null; S.hist = [snap()]; S.hi = 0; updUndo(); }
function histCommit() {
  clearTimeout(S.histT); S.histT = null; if (!S.P) return;
  const s = snap(); if (s === S.hist[S.hi]) return;
  S.hist = S.hist.slice(0, S.hi + 1); S.hist.push(s); if (S.hist.length > 300) S.hist.shift();
  S.hi = S.hist.length - 1; updUndo();
}
function histPush() { clearTimeout(S.histT); S.histT = setTimeout(histCommit, 350); }
function updUndo() { $("#edUndo").disabled = !(S.hi > 0); $("#edRedo").disabled = !(S.hi < (S.hist?.length || 1) - 1); }
function applySnap(s) {
  const P = S.P; Object.assign(P, JSON.parse(s));
  FE.L = {cam: P.layout.cam || null, game: P.layout.game || null, split: P.layout.split}; FE.draw();
  fillFields(); setMusic(P.audio.music); rebuildGroups(); renderWords(); renderTimeline(); applyRate();
  if (gainNode) gainNode.gain.value = P.audio.volume;
  S.restoring = true; markDirty(); S.restoring = false; S.need = true; updUndo();
}
function undo() { if (!S.P) return; if (S.histT) histCommit(); if (S.hi > 0) { S.hi--; applySnap(S.hist[S.hi]); toast("Desfeito"); } }
function redo() { if (!S.P) return; if (S.histT) histCommit(); if (S.hi < S.hist.length - 1) { S.hi++; applySnap(S.hist[S.hi]); toast("Refeito"); } }
$("#edUndo").onclick = undo; $("#edRedo").onclick = redo;

/* ---- velocidade ---- */
function spd() { return clamp(+(S.P?.fx?.speed) || 1, 0.5, 2); }
function durTxt() { const P = S.P, d = P.t_out - P.t_in, s = spd(); return s === 1 ? fmt(d) : `${fmt(d / s)} (${s}x)`; }
function applyRate() { vid.playbackRate = spd(); vid.preservesPitch = true; }

/* ---- cor ---- */
function drawLooks() {
  const P = S.P; if (!P) return;
  $("#cLooks").innerHTML = LOOKS.map(l => `<button data-look="${l.id}"><canvas width="120" height="120"></canvas><span>${l.n}</span></button>`).join("");
  const img = new Image();
  img.onload = () => $$("#cLooks button").forEach(b => {
    const l = LOOKS.find(x => x.id === b.dataset.look), cv = b.querySelector("canvas"), x = cv.getContext("2d");
    const s = Math.min(img.width, img.height * 0.68);
    x.save(); x.filter = colorCss(l.v) || "none"; x.drawImage(img, (img.width - s) / 2, img.height * 0.32, s, s, 0, 0, 120, 120); x.restore();
    colorOverlay(x, 120, 120, l.v);
  });
  img.src = `/media/${P.id}/poster.jpg?v=${Math.round(P.created || 0)}`;
  $$("#cLooks button").forEach(b => b.onclick = () => {
    const l = LOOKS.find(x => x.id === b.dataset.look);
    Object.assign(P.color, l.v, {look: l.id}); fillFields(); markLook(); S.need = true; markDirty();
  });
  markLook();
}
function markLook() { $$("#cLooks button").forEach(b => b.classList.toggle("active", b.dataset.look === S.P?.color?.look)); }
$("#cReset").onclick = () => { Object.assign(S.P.color, LOOKS[0].v, {look: "original"}); fillFields(); markLook(); S.need = true; markDirty(); };
$("#cDefault").onclick = async () => { await api("/api/color_default", S.P.color); toast("Cor salva como padrão para os próximos cortes"); };
$("#cApplyBatch").onclick = async () => { await saveNow(); const j = await api(`/api/project/${S.P.id}/apply_batch`, {keys: ["color"]}); toast(`Cor aplicada em ${j.count} clipes`); };

/* ---- medidor de volume ---- */
$("#mGo").onclick = async () => {
  const b = $("#mGo"); b.disabled = true; b.textContent = "Medindo…";
  try {
    await saveNow();
    const r = await api(`/api/project/${S.P.id}/loudness`, {});
    if (r.lufs == null) { $("#mVal").textContent = "sem áudio"; }
    else {
      $("#mVal").textContent = `${r.lufs.toFixed(1)} LUFS · pico ${r.peak == null ? "—" : r.peak.toFixed(1) + " dB"}`;
      const n = $("#mNeedle"); n.classList.remove("hidden"); n.style.left = clamp((r.lufs + 30) / 24 * 100, 0, 100) + "%";
      $("#mHint").textContent = r.lufs < -17 ? "Baixo para as redes: aumente o volume ou ligue 'Volume padrão das redes'." :
        r.lufs > -11 ? "Alto demais: pode distorcer. Abaixe o volume." : "Ótimo! Volume no padrão do TikTok, Reels e Shorts.";
    }
  } catch (e) { toast("Erro ao medir: " + e.message); }
  b.disabled = false; b.textContent = "Medir";
};

/* ---- capa / cancelar ---- */
$("#xCover").onclick = async () => {
  try { await saveNow(); const r = await api(`/api/project/${S.P.id}/cover`, {t: vid.currentTime}); toast("Capa salva!"); api("/api/open", {target: "file", path: r.path}); }
  catch (e) { toast("Erro na capa: " + e.message); }
};
$("#xCancel").onclick = () => api(`/api/project/${S.P.id}/cancel`, {}).then(() => toast("Cancelando…"));

/* ---- timeline ---- */
function renderTimeline() {
  const P = S.P; if (!P) return;
  const D = P.seg_dur, pc = t => (t / D * 100) + "%";
  const step = D <= 90 ? 5 : D <= 200 ? 10 : 30;
  let r = ""; for (let t = 0; t <= D; t += step) r += `<span style="left:${pc(t)}">${fmtShort(t)}</span>`;
  $("#tRuler").innerHTML = r;
  $("#dimL").style.width = pc(P.t_in);
  $("#dimR").style.left = pc(P.t_out); $("#dimR").style.right = "0";
  $("#sel").style.left = pc(P.t_in); $("#sel").style.width = ((P.t_out - P.t_in) / D * 100) + "%";
  let s = "";
  if (P.hook?.enabled && P.hook.text) s += `<div class="g hk" style="left:${pc(P.t_in)};width:${(P.t_out - P.t_in) / D * 100}%;top:auto;height:6px;bottom:0;padding:0"></div>`;
  if (P.style.enabled) S.groups.forEach(g => { s += `<div class="g" style="left:${pc(g.start)};width:calc(${(g.end - g.start) / D * 100}% - 2px)">${esc(g.map(w => w.w).join(" "))}</div>`; });
  $("#trkS").innerHTML = s;
  $("#tTot").textContent = fmt((P.t_out - P.t_in) / spd());
}
function tAt(clientX) { const b = $("#tl").getBoundingClientRect(); return clamp((clientX - b.left) / b.width, 0, 1) * S.P.seg_dur; }
let tlDrag = null;
$("#tl").addEventListener("pointerdown", e => {
  if (!S.P) return;
  if (e.target === $("#hL") || e.target === $("#hR")) { tlDrag = e.target === $("#hL") ? "in" : "out"; pause(); }
  else { tlDrag = "seek"; vid.currentTime = tAt(e.clientX); }
  e.preventDefault();
});
window.addEventListener("pointermove", e => {
  if (!tlDrag || !S.P) return;
  const t = tAt(e.clientX), P = S.P;
  if (tlDrag === "seek") vid.currentTime = t;
  else if (tlDrag === "in") setInOut(Math.min(t, P.t_out - 1), P.t_out, Math.min(t, P.t_out - 1));
  else setInOut(P.t_in, Math.max(t, P.t_in + 1), Math.max(t, P.t_in + 1));
});
window.addEventListener("pointerup", () => tlDrag = null);
$("#trkS").addEventListener("dblclick", () => $(".rail [data-pane=legenda]").click());

/* ---- loop de desenho ---- */
let lastCur = -1;
function frame() {
  requestAnimationFrame(frame);
  const P = S.P; if (!P || S.tab !== "editor") return;
  const t = vid.currentTime;
  if (!vid.paused) {
    if (t >= P.t_out - 0.02) {
      if ($("#tLoop").checked) { vid.currentTime = P.t_in; if (P.audio.music && mus.src) mus.currentTime = 0; } else pause();
    }
    S.need = true;
  }
  $("#ph").style.left = (t / P.seg_dur * 100) + "%";
  $("#tCur").textContent = fmt((t - P.t_in) / spd());
  if (!S.need && !(LM.open)) return;
  S.need = false;
  const W = pv.width, H = pv.height;
  compose(pctx, W, H, vid.readyState >= 2 ? vid : null, vid.videoWidth, vid.videoHeight, P.layout, colorCss(P.color));
  colorOverlay(pctx, W, H, P.color);
  if (P.style.enabled) {
    const g = S.groups.find(g => g.start <= t && t < g.end);
    if (g) { let i = 0; g.forEach((w, j) => { if (w.s <= t) i = j; }); drawSubs(pctx, W, H, g, i, P.style); }
  }
  if (P.hook?.enabled && P.hook.text) drawHook(pctx, W, H, P.hook, P.style.font);
  const rel = (t - P.t_in) / spd(), od = (P.t_out - P.t_in) / spd(), fi = P.fx.vfade_in, fo = P.fx.vfade_out;
  let fa = 0; if (fi > 0 && rel < fi) fa = 1 - rel / fi; if (fo > 0 && rel > od - fo) fa = Math.max(fa, 1 - (od - rel) / fo);
  if (fa > 0 && rel >= 0 && rel <= od) { pctx.fillStyle = `rgba(0,0,0,${clamp(fa, 0, 1)})`; pctx.fillRect(0, 0, W, H); }
  if (t < P.t_in || t > P.t_out) { pctx.fillStyle = "rgba(22,18,16,.55)"; pctx.fillRect(0, 0, W, H); pctx.fillStyle = "#F8F4EC"; pctx.font = "600 22px Segoe UI"; pctx.textAlign = "center"; pctx.fillText("fora do corte", W / 2, H / 2); }
  if (S.pane === "enquadrar" && !vid.paused) FE.draw();
  if (S.pane === "legenda") {
    const off = (P.style.offset || 0) / 1000;
    let cur = -1; for (let i = 0; i < P.words.length; i++) if (P.words[i].s + off <= t) cur = i; else break;
    if (cur !== lastCur) { $$("#sWordsList span.cur").forEach(s => s.classList.remove("cur")); const sp = $(`#sWordsList span[data-w="${cur}"]`); if (sp) sp.classList.add("cur"); lastCur = cur; }
  }
}
requestAnimationFrame(frame);

/* ============================== modal de enquadramento (geração) ============================== */
const LM = {open: false};
const LME = new RectEditor($("#lmCanvas"), () => drawLmPrev());
LME.onTool = k => segSet("#lmTool", k);
LME.maxH = () => window.innerHeight * 0.58;
FE.maxH = () => 260;
segInit("#lmTool", v => { LME.active = v; LME.draw(); });
function openLayoutModal(req) {
  S.lmReq = req; LM.open = true;
  $("#lm").classList.remove("hidden");
  $("#lmSaved").classList.toggle("hidden", !req.saved);
  const img = new Image();
  img.onload = () => {
    LME.L = req.saved ? {...req.saved} : {cam: null, game: null, split: 0.30};
    $("#lmSplit").value = LME.L.split || 0.30; $("#lmSplitV").textContent = pct(LME.L.split || 0.30);
    LME.setSource(img, img.naturalWidth, img.naturalHeight); LM.img = img; drawLmPrev();
  };
  img.src = req.img;
}
function drawLmPrev() {
  const c = $("#lmPrev"), x = c.getContext("2d"); if (!LM.img) return;
  compose(x, c.width, c.height, LM.img, LM.img.naturalWidth, LM.img.naturalHeight, LME.L);
}
$("#lmSplit").oninput = e => { LME.L.split = +e.target.value; $("#lmSplitV").textContent = pct(LME.L.split); drawLmPrev(); };
$("#lmNoCam").onclick = () => { LME.L.cam = null; LME.active = "game"; segSet("#lmTool", "game"); LME.draw(); drawLmPrev(); };
$("#lmAutoGame").onclick = () => { LME.L.game = null; LME.draw(); drawLmPrev(); };
$("#lmSaved").onclick = () => { LME.L = {...S.lmReq.saved}; LME.draw(); drawLmPrev(); };
function closeLm(layout) { api("/api/job/layout", {layout}); $("#lm").classList.add("hidden"); LM.open = false; setTimeout(() => S.lmReq = null, 1500); }
$("#lmOk").onclick = () => {
  if (!LME.L.cam && !confirm("Você não marcou a câmera. Continuar sem câmera (fundo desfocado em cima)?")) return;
  closeLm({cam: LME.L.cam, game: LME.L.game, split: LME.L.split || 0.30});
};
$("#lmCancel").onclick = () => closeLm(null);
window.addEventListener("resize", () => { if (LM.open) { LME.fit(); LME.draw(); } if (S.pane === "enquadrar") { FE.fit(); FE.draw(); } });

/* ============================== escolher momentos ============================== */
const MM = {open: false, req: null, hover: -1};
function openMoments(req) {
  MM.open = true; MM.req = req; req.cards.forEach((c, i) => c.i = i);
  $("#mm").classList.remove("hidden");
  renderMomentCards(); setTimeout(drawCurve, 30);
}
function renderMomentCards() {
  const r = MM.req;
  $("#mmGrid").innerHTML = r.cards.map(c => `<div class="mcard ${c.selected ? "on" : ""}" data-i="${c.i}">
    <div class="th" style="${c.img ? `background-image:url('${c.img}')` : ""}">
      <span class="kd ${c.kind === "sem_contexto" ? "sc" : ""}">${c.manual ? "manual" : c.kind === "sem_contexto" ? "sem contexto" : "melhor"}</span>
      <span class="ck">${c.selected ? "✓" : ""}</span><span class="tm">${hms(c.t)}</span></div>
    <div class="bd"><div class="sbar"><div style="width:${Math.round(c.score * 100)}%"></div></div>
      ${c.chat.length ? `<div class="chat">${c.chat.map(m => `<span>${esc(m)}</span>`).join("")}</div>` : '<div class="nochat">sem mensagens no chat aqui</div>'}</div></div>`).join("");
  $$("#mmGrid .mcard").forEach(el => {
    const c = r.cards[+el.dataset.i];
    el.onclick = () => { c.selected = !c.selected; renderMomentCards(); drawCurve(); };
    el.onmouseenter = () => { MM.hover = c.i; drawCurve(); };
    el.onmouseleave = () => { MM.hover = -1; drawCurve(); };
  });
  const n = r.cards.filter(c => c.selected).length;
  $("#mmInfo").textContent = `${n} momento${n === 1 ? "" : "s"} marcado${n === 1 ? "" : "s"} · cada corte com ~${r.dur}s`;
  $("#mmOk").textContent = `Gerar ${n} corte${n === 1 ? "" : "s"}`; $("#mmOk").disabled = !n;
}
function drawCurve() {
  const cv = $("#mmCurve"), r = MM.req; if (!r) return;
  const dpr = window.devicePixelRatio || 1, W = cv.clientWidth, H = 120;
  cv.width = W * dpr; cv.height = H * dpr; cv.style.height = H + "px";
  const x = cv.getContext("2d"); x.scale(dpr, dpr); x.clearRect(0, 0, W, H);
  const top = 10, bot = H - 18, D = r.duration;
  x.fillStyle = "#8A7A69"; x.font = "10px Segoe UI"; x.textAlign = "center";
  const step = D > 7200 ? 1800 : D > 1800 ? 600 : D > 600 ? 120 : 30;
  for (let t = 0; t <= D; t += step) { const px = t / D * W; x.fillText(hms(t).replace(/^0h/, ""), px, H - 4); x.fillRect(px, bot, 1, 3); }
  const draw = (arr, fill, stroke) => {
    x.beginPath(); x.moveTo(0, bot);
    arr.forEach((v, i) => x.lineTo(i / (arr.length - 1) * W, bot - v * (bot - top)));
    x.lineTo(W, bot); x.closePath();
    if (fill) { x.fillStyle = fill; x.fill(); }
    if (stroke) { x.strokeStyle = stroke; x.lineWidth = 1.2; x.stroke(); }
  };
  if (r.curves.melhor) draw(r.curves.melhor, "rgba(114,46,2,.35)", "#722E02");
  if (r.curves.sem_contexto) draw(r.curves.sem_contexto, null, "#161210");
  r.cards.forEach(c => {
    const px = c.t / D * W;
    x.strokeStyle = c.selected ? (c.kind === "sem_contexto" ? "#161210" : "#722E02") : "rgba(22,18,16,.25)";
    x.lineWidth = c.i === MM.hover ? 3 : c.selected ? 2 : 1;
    x.beginPath(); x.moveTo(px, top - 4); x.lineTo(px, bot); x.stroke();
    if (c.selected) { x.fillStyle = x.strokeStyle; x.beginPath(); x.arc(px, top - 2, 4, 0, 7); x.fill(); }
  });
}
$("#mmCurve").addEventListener("mousemove", e => {
  const r = MM.req; if (!r) return; const b = e.target.getBoundingClientRect();
  const t = (e.clientX - b.left) / b.width * r.duration, tip = $("#mmTip");
  tip.classList.remove("hidden"); tip.style.left = (e.clientX - b.left + 10) + "px"; tip.textContent = "adicionar " + hms(t);
});
$("#mmCurve").addEventListener("mouseleave", () => $("#mmTip").classList.add("hidden"));
$("#mmCurve").addEventListener("click", e => {
  const r = MM.req, b = e.target.getBoundingClientRect();
  const t = Math.round((e.clientX - b.left) / b.width * r.duration);
  const near = r.cards.find(c => Math.abs(c.t - t) < r.duration / 150);
  if (near) { near.selected = !near.selected; }
  else { r.cards.push({t, kind: "melhor", score: 0, manual: true, img: "", chat: [], selected: true, i: r.cards.length}); r.cards.sort((a, b) => a.t - b.t); r.cards.forEach((c, i) => c.i = i); }
  renderMomentCards(); drawCurve();
});
function closeMoments(sel) {
  api("/api/job/moments", {selected: sel}); $("#mm").classList.add("hidden");
  setTimeout(() => { MM.open = false; MM.req = null; }, 1500);
}
$("#mmOk").onclick = () => closeMoments(MM.req.cards.filter(c => c.selected).map(c => ({t: c.t, kind: c.kind})));
$("#mmCancel").onclick = () => closeMoments(null);
window.addEventListener("resize", () => { if (MM.open) drawCurve(); });

/* ============================== início ============================== */
(async function init() {
  icons();
  try {
    const st = await api("/api/state");
    S.defaults = st.defaults; S.hooks = st.hooks; S.cfg = st.config || {};
    $("#hPreset").innerHTML = '<option value="">Sugestões…</option>' + st.hooks.map(h => `<option>${esc(h)}</option>`).join("");
    const l = S.cfg.last || {};
    if (l.n_clips) $("#nCount").value = l.n_clips;
    if (l.duration) { $("#nDur").value = l.duration; }
    $("#nDurV").textContent = $("#nDur").value + " s";
    if (l.mode) { segSet("#nMode", l.mode); $("#nModeHint").textContent = MODE_HINT[l.mode]; }
    const chk = {use_chat: "#nChat", fast: "#nFast", subs: "#nSubs", hook: "#nHook", review_layout: "#nReview", choose_moments: "#nChoose", scenes: "#nScenes", spread: "#nSpread", auto_export: "#nAuto"};
    for (const [k, sel] of Object.entries(chk)) if (k in l) $(sel).checked = !!l[k];
    if (l.model) $("#nModel").value = l.model;
    if (l.cookies) $("#nCookies").value = l.cookies;
    if ("lang" in l) $("#nLang").value = l.lang || "";
    if (l.export?.quality) $("#nQuality").value = l.export.quality;
  } catch (e) { toast("Falha ao iniciar: " + e.message); }
  await loadLib();
  pollTasks();
  const j = await api("/api/job").catch(() => null);
  if (j?.running) { setTab("novo"); pollJob(); }
})();
