// Modo Cozinha (Acervo Unificado), Player Integrado (padrão Atlas da IA) e Comparador de Versões
const API = window.__MOUTA_APP__;
const V = API.APP_VER;
const esc = API.esc;
const norm = API.norm;

const store = {
  fichas: null,
  groups: null,
  videos: null,
  recipesByBook: new Map(),
  recipeById: new Map(),
  loaded: false,
  // Catalog filters
  q: "",
  bookFilter: "all",
  onlyVideo: false,
  onlyMulti: false,
  costFilter: "all",
  compFilter: "all",
  excludeAllergens: new Set(),
  catalogLimit: 48,
  // Ficha UI state
  currentRecipe: null,
  currentFicha: null,
  scale: 1,
  activeTab: "ingredientes",
  checkedIngs: new Set(),
  checkedSteps: new Set(),
  fontLevel: Number(localStorage.getItem("mouta_cz_font") || "1"), // 0:18, 1:20, 2:22, 3:24
  wakeLock: null,
  wakeLockActive: false,
  timers: [], // { id, label, remaining, total, running, done }
  timerInterval: null,
  activeVideoIdx: 0,
  videoPlaying: false,
  videoCollapsed: false,
  detailOpen: null, // 'cost' | 'comp' | null
  houseChoices: JSON.parse(localStorage.getItem("mouta_house_versions") || "{}"),
};

const FONT_PX = [18, 20, 22, 24];
const FONT_LABELS = ["P", "M", "G", "GG"];

async function ensureCoreData() {
  if (store.loaded) return;
  const [fRes, gRes, vRes] = await Promise.all([
    fetch(`./data/fichas-index.json?v=${V}`),
    fetch(`./data/groups.json?v=${V}`),
    fetch(`./data/videos.json?v=${V}`),
  ]);
  store.fichas = await fRes.json();
  store.groups = await gRes.json();
  store.videos = await vRes.json();
  store.loaded = true;
}

async function loadBookRecipes(bookId) {
  if (store.recipesByBook.has(bookId)) return store.recipesByBook.get(bookId);
  const res = await fetch(`./data/recipes/${bookId}.json?v=${V}`);
  const list = await res.json();
  store.recipesByBook.set(bookId, list);
  for (const r of list) store.recipeById.set(r.id, r);
  return list;
}

async function getRecipeById(rid) {
  if (store.recipeById.has(rid)) return store.recipeById.get(rid);
  const rom = rid.split("-")[0];
  const map = {
    i: "salgados-mouta", ii: "receitas-experimentadas", iii: "doces-mouta",
    iv: "clube-das-acacias", v: "panificacao-artesanal", vi: "cozinhart-vol1", vii: "paes-caseiros"
  };
  const bid = map[rom];
  if (!bid) return null;
  await loadBookRecipes(bid);
  return store.recipeById.get(rid) || null;
}

// ------------------------------------------------------------------
// SVG ICONS: $ (Custo) & Chapéu de Chef (Complexidade) na cor do caderno
// ------------------------------------------------------------------
function svgDollarIcons(tier, color, confidence) {
  if (!tier || confidence === "baixa") {
    return `<span class="cz-cost-na">custo não estimado</span>`;
  }
  const prefix = confidence === "media" ? `<span class="cz-tilde" title="Estimativa de confiança média">~</span>` : "";
  let icons = "";
  for (let i = 1; i <= 5; i++) {
    const filled = i <= tier;
    icons += `<svg class="cz-ic-svg" viewBox="0 0 14 20" width="12" height="17" aria-hidden="true">
      <text x="7" y="15.5" text-anchor="middle" font-size="16" font-weight="800" font-family="system-ui,sans-serif"
        fill="${filled ? color : "none"}" stroke="${color}" stroke-width="${filled ? "0.4" : "1.1"}"
        opacity="${filled ? "1" : "0.35"}">$</text>
    </svg>`;
  }
  return `<span class="cz-svg-row" aria-label="Custo nível ${tier} de 5">${prefix}${icons}</span>`;
}

function svgChefHats(level, color) {
  const lv = Math.max(1, Math.min(5, Number(level) || 1));
  let icons = "";
  for (let i = 1; i <= 5; i++) {
    const filled = i <= lv;
    icons += `<svg class="cz-ic-svg" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
      <path d="M6 13.87A4 4 0 0 1 7.41 6a5.11 5.11 0 0 1 1.05-1.54 5 5 0 0 1 7.08 0A5.11 5.11 0 0 1 16.59 6 4 4 0 0 1 18 13.87V20H6Z"
        fill="${filled ? color : "none"}" stroke="${color}" stroke-width="1.8" stroke-linejoin="round"
        opacity="${filled ? "1" : "0.35"}"/>
      <line x1="6" y1="17" x2="18" y2="17" stroke="${filled ? "#fff" : color}" stroke-width="1.5" opacity="${filled ? "0.9" : "0.35"}"/>
    </svg>`;
  }
  return `<span class="cz-svg-row" aria-label="Complexidade ${lv} de 5 chapéus">${icons}</span>`;
}

// ------------------------------------------------------------------
// FRACTION FORMATTER & INGREDIENT SCALER
// ------------------------------------------------------------------
function formatQty(val) {
  if (val == null || !Number.isFinite(val)) return "";
  const whole = Math.floor(val + 1e-6);
  const rem = val - whole;
  const fracs = [
    [0, ""], [0.125, "⅛"], [0.2, "⅕"], [0.25, "¼"], [1 / 3, "⅓"],
    [0.5, "½"], [2 / 3, "⅔"], [0.75, "¾"], [1, ""]
  ];
  let best = fracs[0];
  for (const f of fracs) {
    if (Math.abs(rem - f[0]) < Math.abs(rem - best[0])) best = f;
  }
  if (best[0] === 1) return String(whole + 1);
  if (Math.abs(rem - best[0]) < 0.04) {
    if (whole === 0 && best[1]) return best[1];
    if (best[1]) return `${whole} ${best[1]}`;
    return String(whole);
  }
  return String(Math.round(val * 10) / 10).replace(".", ",");
}

function formatScaledIngredient(ing, scale) {
  if (scale === 1 || ing.qty == null) return esc(ing.raw);
  const scaled = ing.qty * scale;
  const qStr = formatQty(scaled);
  const unitPart = ing.unit ? " " + ing.unit + (scaled > 1 && !ing.unit.endsWith("s") && !["g", "kg", "ml", "l"].includes(ing.unit) ? "" : "") : "";
  const itemPart = ing.item ? " de " + ing.item : "";
  // Se o texto original não tinha "de" (ex: "4 ovos"), montar mais natural
  const noDe = !ing.unit && ing.item;
  const text = noDe ? `${qStr} ${ing.item}` : `${qStr}${unitPart}${itemPart}`;
  const note = ing.scaleNote ? ` <span class="cz-scale-note">(${esc(ing.scaleNote)})</span>` : "";
  return `<strong>${esc(text)}</strong>${note}`;
}

// ------------------------------------------------------------------
// TIMERS (Multiple simultaneous + Web Audio beep + vibrate)
// ------------------------------------------------------------------
function playTimerBeep() {
  try {
    if (navigator.vibrate) navigator.vibrate([220, 120, 220, 120, 350]);
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    [0, 0.28, 0.56].forEach((offset) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = 880;
      gain.gain.setValueAtTime(0.22, ctx.currentTime + offset);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + offset + 0.22);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(ctx.currentTime + offset);
      osc.stop(ctx.currentTime + offset + 0.24);
    });
  } catch (_) {}
}

function startTimer(label, seconds) {
  const id = "tm-" + Date.now() + "-" + Math.random().toString(36).slice(2, 6);
  store.timers.push({ id, label, remaining: seconds, total: seconds, running: true, done: false });
  if (!store.timerInterval) {
    store.timerInterval = setInterval(() => {
      let anyRunning = false;
      for (const t of store.timers) {
        if (t.running && t.remaining > 0) {
          t.remaining -= 1;
          anyRunning = true;
          if (t.remaining === 0) {
            t.running = false;
            t.done = true;
            playTimerBeep();
          }
        }
      }
      renderTimersTray();
      if (!anyRunning && store.timers.every((t) => !t.running)) {
        clearInterval(store.timerInterval);
        store.timerInterval = null;
      }
    }, 1000);
  }
  renderTimersTray();
}

function formatClock(sec) {
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  const pad = (n) => String(n).padStart(2, "0");
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
}

function renderTimersTray() {
  const tray = document.getElementById("czTimersTray");
  if (!tray) return;
  if (!store.timers.length) {
    tray.innerHTML = "";
    tray.hidden = true;
    return;
  }
  tray.hidden = false;
  tray.innerHTML = store.timers.map((t) => `
    <div class="cz-timer-pill ${t.done ? "is-done" : ""}" data-tid="${t.id}">
      <span class="cz-tm-time">${t.done ? "Pronto!" : formatClock(t.remaining)}</span>
      <span class="cz-tm-lbl">${esc(t.label)}</span>
      <button type="button" class="cz-tm-act" data-tm-toggle="${t.id}" aria-label="${t.running ? "Pausar" : "Retomar"}">${t.running ? "⏸" : "▶"}</button>
      <button type="button" class="cz-tm-act" data-tm-del="${t.id}" aria-label="Remover timer">✕</button>
    </div>
  `).join("");

  tray.querySelectorAll("[data-tm-toggle]").forEach((btn) => {
    btn.onclick = () => {
      const t = store.timers.find((x) => x.id === btn.dataset.tmToggle);
      if (!t) return;
      if (t.done) { t.remaining = t.total; t.done = false; }
      t.running = !t.running;
      if (t.running && !store.timerInterval) {
        store.timerInterval = setInterval(() => {
          for (const tm of store.timers) {
            if (tm.running && tm.remaining > 0) {
              tm.remaining -= 1;
              if (tm.remaining === 0) { tm.running = false; tm.done = true; playTimerBeep(); }
            }
          }
          renderTimersTray();
        }, 1000);
      }
      renderTimersTray();
    };
  });
  tray.querySelectorAll("[data-tm-del]").forEach((btn) => {
    btn.onclick = () => {
      store.timers = store.timers.filter((x) => x.id !== btn.dataset.tmDel);
      renderTimersTray();
    };
  });
}

// Wake Lock
async function toggleWakeLock() {
  if (store.wakeLockActive) {
    try { await store.wakeLock?.release(); } catch (_) {}
    store.wakeLock = null;
    store.wakeLockActive = false;
  } else {
    try {
      if ("wakeLock" in navigator) {
        store.wakeLock = await navigator.wakeLock.request("screen");
        store.wakeLock.addEventListener("release", () => {
          store.wakeLockActive = false;
          updateWakeLockBtn();
        });
      }
      store.wakeLockActive = true;
    } catch (_) {
      store.wakeLockActive = true; // visual fallback when browser blocks WakeLock in headless/non-https
    }
  }
  updateWakeLockBtn();
}

function updateWakeLockBtn() {
  const btn = document.getElementById("czWakeBtn");
  if (!btn) return;
  btn.classList.toggle("active", store.wakeLockActive);
  btn.setAttribute("aria-pressed", String(store.wakeLockActive));
  btn.querySelector("span").textContent = store.wakeLockActive ? "Tela acesa ✓" : "Tela acesa";
}

export function onLeaveView() {
  if (store.wakeLock) {
    try { store.wakeLock.release(); } catch (_) {}
    store.wakeLock = null;
    store.wakeLockActive = false;
  }
}

export function getShareText() {
  const r = store.currentRecipe;
  const url = window.location.href;
  if (!r) return `Fichário da Família — Biblioteca de Receitas Mouta & Almeida: ${url}`;
  const ings = r.ingredients.slice(0, 6).map((i) => "• " + i.raw).join("\n");
  return `*${r.title}* (${r.volume}, pág. ${r.page})\n${ings ? ings + "\n" : ""}Veja a ficha completa: ${url}`;
}

// ------------------------------------------------------------------
// MAIN ENTRYPOINT
// ------------------------------------------------------------------
export async function renderCozinha(mount, route) {
  await ensureCoreData();
  if (route.kind === "compare" && route.groupId) {
    await renderComparatorView(mount, route.groupId);
  } else if (route.kind === "ficha" && route.fichaId) {
    await renderFichaView(mount, route.fichaId, route.recipeId, route.tab);
  } else {
    renderCatalogView(mount);
  }
}

// ------------------------------------------------------------------
// VIEW A: CATÁLOGO DO FICHÁRIO (#cozinha)
// ------------------------------------------------------------------
function filterFichas() {
  const q = norm(store.q);
  const terms = q ? q.split(" ").filter(Boolean) : [];
  return store.fichas.filter((f) => {
    if (store.bookFilter !== "all" && !f.books.includes(store.bookFilter)) return false;
    if (store.onlyVideo && !f.hasVideo) return false;
    if (store.onlyMulti && f.versionCount < 2) return false;
    if (store.costFilter !== "all") {
      if (store.costFilter === "none") { if (f.costTier != null && f.costConfidence !== "baixa") return false; }
      else if (f.costTier !== Number(store.costFilter) || f.costConfidence === "baixa") return false;
    }
    if (store.compFilter !== "all" && f.complexity !== Number(store.compFilter)) return false;

    // Allergen EXCLUSION: strictly hides recipes that contain, may contain, or ask to verify!
    for (const ex of store.excludeAllergens) {
      if (ex === "castanhas") {
        if (f.hasNutAlert || f.allergenIds.includes("castanha-do-para") || f.allergenIds.includes("outras-castanhas") || f.allergenIds.includes("castanha-generica") || f.allergenIds.includes("amendoim")) {
          return false;
        }
      } else {
        if (f.allergenIds.includes(ex)) return false;
        // Industrializados podem conter leite/trigo/soja/ovo -> esconder por precaução
        if ((ex === "leite" || ex === "trigo") && f.allergenIds.includes("industrializado")) return false;
      }
    }

    if (!terms.length) return true;
    const hay = f.normalizedTitle + " " + norm(f.author) + " " + norm((f.ingredientsPreview || []).join(" "));
    return terms.every((t) => hay.includes(t));
  });
}

function renderCatalogView(mount) {
  store.currentRecipe = null;
  store.currentFicha = null;
  const manifest = API.getManifest();
  const books = manifest?.books || [];

  mount.innerHTML = `
    <div class="cz-shell">
      <div class="cz-cat-head">
        <div>
          <span class="cz-kicker">MODO COZINHA · ACERVO UNIFICADO</span>
          <h1>Fichário da Família</h1>
          <p class="cz-sub">697 fichas práticas reunindo todas as 773 receitas dos 7 volumes — com escalador, timers, comparador, vídeos e custo real de Manaus.</p>
        </div>
      </div>

      <div class="cz-filters-box">
        <div class="cz-search-row">
          <input type="search" id="czSearchInput" class="cz-search-input" value="${esc(store.q)}" placeholder="Buscar por receita, ingrediente ou autor (ex: pão de queijo, bolo, bacalhau)..." autocomplete="off">
        </div>

        <div class="cz-filter-row" id="czBookPills">
          <button class="cz-chip ${store.bookFilter === "all" ? "active" : ""}" data-bk="all">Todos os volumes</button>
          ${books.map((b) => `<button class="cz-chip ${store.bookFilter === b.id ? "active" : ""}" data-bk="${esc(b.id)}">${esc(b.volume)}</button>`).join("")}
        </div>

        <div class="cz-filter-row">
          <button class="cz-chip ${store.onlyVideo ? "active" : ""}" id="czTogVideo">▶ Com vídeo (${store.videos?.verifiedFichas || 65})</button>
          <button class="cz-chip ${store.onlyMulti ? "active" : ""}" id="czTogMulti">⇄ Multi-versão (${store.groups?.length || 57})</button>
          <select id="czCostSel" class="cz-select" aria-label="Filtrar por custo">
            <option value="all" ${store.costFilter === "all" ? "selected" : ""}>Custo: todos</option>
            <option value="1" ${store.costFilter === "1" ? "selected" : ""}>$ até R$ 15</option>
            <option value="2" ${store.costFilter === "2" ? "selected" : ""}>$$ até R$ 30</option>
            <option value="3" ${store.costFilter === "3" ? "selected" : ""}>$$$ até R$ 60</option>
            <option value="4" ${store.costFilter === "4" ? "selected" : ""}>$$$$ até R$ 120</option>
            <option value="5" ${store.costFilter === "5" ? "selected" : ""}>$$$$$ acima R$ 120</option>
          </select>
          <select id="czCompSel" class="cz-select" aria-label="Filtrar por complexidade">
            <option value="all" ${store.compFilter === "all" ? "selected" : ""}>Chapéus: todos</option>
            <option value="1" ${store.compFilter === "1" ? "selected" : ""}>1 chapéu (muito fácil)</option>
            <option value="2" ${store.compFilter === "2" ? "selected" : ""}>2 chapéus (fácil)</option>
            <option value="3" ${store.compFilter === "3" ? "selected" : ""}>3 chapéus (médio)</option>
            <option value="4" ${store.compFilter === "4" ? "selected" : ""}>4 chapéus (elaborado)</option>
            <option value="5" ${store.compFilter === "5" ? "selected" : ""}>5 chapéus (avançado)</option>
          </select>
        </div>

        <div class="cz-filter-row cz-allergen-filter-row">
          <span class="cz-filter-lbl">Esconder receitas com:</span>
          ${[
            ["castanhas", "Sem castanha-do-pará / castanhas"],
            ["leite", "Sem leite"],
            ["ovo", "Sem ovo"],
            ["trigo", "Sem trigo"],
            ["amendoim", "Sem amendoim"],
          ].map(([id, lbl]) => `
            <button class="cz-chip cz-chip-safe ${store.excludeAllergens.has(id) ? "active" : ""}" data-ex-all="${id}">${lbl}</button>
          `).join("")}
        </div>
      </div>

      <div class="cz-cat-meta" id="czCatMeta"></div>
      <div class="cz-grid" id="czGrid"></div>
      <div class="cz-more-wrap" id="czMoreWrap" hidden>
        <button class="cz-btn-primary" id="czBtnMore">Carregar mais fichas</button>
      </div>
    </div>
  `;

  const paintGrid = () => {
    const matches = filterFichas();
    const shown = matches.slice(0, store.catalogLimit);
    const meta = document.getElementById("czCatMeta");
    meta.textContent = `Mostrando ${shown.length} de ${matches.length} fichas${store.excludeAllergens.size ? " (filtro conservador: oculta receitas que contêm, podem conter ou pedem verificação)" : ""}`;

    const grid = document.getElementById("czGrid");
    grid.innerHTML = shown.map((f) => `
      <article class="cz-card" data-open-ficha="${esc(f.id)}" style="--spine:${esc(f.color)}" tabindex="0" role="button">
        <div class="cz-card-top">
          <span class="cz-vol-badge" style="background:${esc(f.color)}">${esc(f.volume)} · p. ${f.page}</span>
          <div class="cz-card-badges">
            ${f.versionCount > 1 ? `<span class="cz-badge-ver">${f.versionCount} versões</span>` : ""}
            ${f.hasVideo ? `<span class="cz-badge-vid">▶ Vídeo</span>` : ""}
            ${f.hasNutAlert ? `<span class="cz-badge-nut" title="Contém castanha/oleaginosa ou pede verificação">⚠ Castanha</span>` : ""}
          </div>
        </div>
        <h2 class="cz-card-title">${esc(f.title)}</h2>
        ${f.author ? `<div class="cz-card-author">— ${esc(f.author)}</div>` : ""}
        <div class="cz-card-metrics">
          ${svgDollarIcons(f.costTier, f.color, f.costConfidence)}
          <span class="cz-dot">·</span>
          ${svgChefHats(f.complexity, f.color)}
          ${f.timeMinutes ? `<span class="cz-dot">·</span><span class="cz-time-mini">${f.timeMinutes} min</span>` : ""}
        </div>
      </article>
    `).join("") || `<p class="cz-empty">Nenhuma ficha encontrada com esses filtros.</p>`;

    grid.querySelectorAll("[data-open-ficha]").forEach((card) => {
      const go = () => API.navigate(`#cozinha/${card.dataset.openFicha}`);
      card.onclick = go;
      card.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } };
    });

    const moreWrap = document.getElementById("czMoreWrap");
    moreWrap.hidden = shown.length >= matches.length;
  };

  paintGrid();

  document.getElementById("czSearchInput").oninput = (e) => {
    store.q = e.target.value;
    store.catalogLimit = 48;
    paintGrid();
  };
  document.querySelectorAll("[data-bk]").forEach((b) => {
    b.onclick = () => {
      store.bookFilter = b.dataset.bk;
      store.catalogLimit = 48;
      renderCatalogView(mount);
    };
  });
  document.getElementById("czTogVideo").onclick = () => {
    store.onlyVideo = !store.onlyVideo;
    store.catalogLimit = 48;
    renderCatalogView(mount);
  };
  document.getElementById("czTogMulti").onclick = () => {
    store.onlyMulti = !store.onlyMulti;
    store.catalogLimit = 48;
    renderCatalogView(mount);
  };
  document.getElementById("czCostSel").onchange = (e) => {
    store.costFilter = e.target.value;
    store.catalogLimit = 48;
    paintGrid();
  };
  document.getElementById("czCompSel").onchange = (e) => {
    store.compFilter = e.target.value;
    store.catalogLimit = 48;
    paintGrid();
  };
  document.querySelectorAll("[data-ex-all]").forEach((b) => {
    b.onclick = () => {
      const id = b.dataset.exAll;
      if (store.excludeAllergens.has(id)) store.excludeAllergens.delete(id);
      else store.excludeAllergens.add(id);
      store.catalogLimit = 48;
      renderCatalogView(mount);
    };
  });
  document.getElementById("czBtnMore").onclick = () => {
    store.catalogLimit += 48;
    paintGrid();
  };
}

// ------------------------------------------------------------------
// VIEW B: FICHA PRÁTICA DE RECEITA (#cozinha/<fichaId>/<recipeId>)
// ------------------------------------------------------------------
function getVideosForRecipe(fichaId, recipeId) {
  const byF = store.videos?.byFicha?.[fichaId];
  if (byF && byF.length) return byF;
  const byR = store.videos?.byRecipe?.[recipeId];
  if (byR && byR.length) return byR;
  return [];
}

function renderAtlasVideoPlayer(videos, recipeTitle) {
  const online = navigator.onLine !== false;
  if (!videos.length) {
    const q = encodeURIComponent("receita " + recipeTitle);
    return `
      <div class="cz-video-card cz-video-empty">
        <div class="cz-video-kicker">Receita parecida no YouTube</div>
        <p>Ainda não há vídeo curado para esta ficha.</p>
        <a class="cz-btn-outline" href="https://www.youtube.com/results?search_query=${q}" target="_blank" rel="noopener noreferrer">
          Procurar no YouTube ↗
        </a>
      </div>
    `;
  }

  const idx = Math.min(store.activeVideoIdx, videos.length - 1);
  const v = videos[idx];
  const embedSrc = `https://www.youtube-nocookie.com/embed/${esc(v.videoId)}?rel=0&autoplay=1`;
  const thumbSrc = `https://i.ytimg.com/vi/${esc(v.videoId)}/mqdefault.jpg`;

  const stageHtml = !online
    ? `<div class="cz-video-offline"><span>O vídeo abre quando houver internet</span></div>`
    : store.videoPlaying
      ? `<iframe class="cz-yt-iframe" src="${embedSrc}" title="Vídeo: ${esc(v.title)}"
           allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
           referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>`
      : `<button type="button" class="cz-yt-thumb-btn" id="czPlayVideoBtn" aria-label="Reproduzir vídeo: ${esc(v.title)}">
           <img src="${thumbSrc}" alt="" loading="lazy" decoding="async" class="cz-yt-thumb-img">
           <span class="cz-yt-play-overlay">
             <span class="cz-yt-play-circle">
               <svg viewBox="0 0 24 24" width="26" height="26" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>
             </span>
           </span>
         </button>`;

  const extraThumbs = videos.length > 1
    ? `<div class="cz-yt-more">${videos.map((item, i) => `
        <button type="button" class="cz-yt-mini ${i === idx ? "active" : ""}" data-vid-idx="${i}">
          <span class="cz-yt-mini-img-wrap">
            <img src="https://i.ytimg.com/vi/${esc(item.videoId)}/mqdefault.jpg" alt="" loading="lazy" decoding="async">
            <span class="cz-yt-mini-play">▶</span>
          </span>
          <span class="cz-yt-mini-txt">
            <strong>${esc(item.title)}</strong>
            <small>${esc(item.channel)}</small>
          </span>
        </button>
      `).join("")}</div>`
    : "";

  return `
    <div class="cz-video-card">
      <div class="cz-video-head-row">
        <span class="cz-video-kicker">Receita parecida no YouTube</span>
        <button type="button" class="cz-video-collapse-btn" id="czCollapseVideoBtn">${store.videoCollapsed ? "Expandir vídeo" : "Recolher"}</button>
      </div>
      <div class="cz-video-body" ${store.videoCollapsed ? "hidden" : ""}>
        <div class="cz-yt-frame">${stageHtml}</div>
        <div class="cz-yt-meta">
          <div class="cz-yt-meta-left">
            <p class="cz-yt-title">${esc(v.title)}</p>
            <p class="cz-yt-channel">▶ ${esc(v.channel)}</p>
          </div>
          <a class="cz-yt-ext" href="${esc(v.link)}" target="_blank" rel="noopener noreferrer">Abrir no YouTube ↗</a>
        </div>
        ${extraThumbs}
      </div>
    </div>
  `;
}

function renderAllergensBanner(allergens) {
  if (!allergens || !allergens.hasAny) return "";
  const contemChips = (allergens.contem || []).map((a) => `
    <span class="cz-al-chip ${a.id === "castanha-do-para" ? "cz-al-para" : (a.priority ? "cz-al-priority" : "cz-al-contem")}">
      ${a.id === "castanha-do-para" ? "⚠ Contém Castanha-do-pará" : "Contém: " + esc(a.label)}
    </span>
  `).join("");
  const verifyChips = (allergens.verifique || []).map((a) => `
    <span class="cz-al-chip cz-al-verify">⚠ ${esc(a.label)}</span>
  `).join("");
  const indChip = allergens.industrializado
    ? `<span class="cz-al-chip cz-al-ind">Industrializado pode conter</span>`
    : "";

  return `
    <div class="cz-allergens-bar" role="region" aria-label="Alertas de alergênicos">
      <div class="cz-al-chips">${contemChips}${verifyChips}${indChip}</div>
      <p class="cz-al-disclaimer">Lista feita a partir do texto do caderno; confira os rótulos.</p>
    </div>
  `;
}

function detectStepTimer(stepText) {
  const m = stepText.match(/(\d+(?:[.,]\d+)?)\s*(?:a\s*(\d+(?:[.,]\d+)?)\s*)?(horas?|hrs?|h\b|minutos?|min\.?)/i);
  if (!m) return null;
  const v = Number((m[2] || m[1]).replace(",", "."));
  const u = m[3].toLowerCase();
  const secs = u.startsWith("h") ? Math.round(v * 3600) : Math.round(v * 60);
  if (secs < 60 || secs > 12 * 3600) return null;
  return { label: m[0].trim(), seconds: secs };
}

async function renderFichaView(mount, fichaId, explicitRecipeId, initialTab) {
  const group = store.groups.find((g) => g.id === fichaId);
  let targetRecipeId = explicitRecipeId;
  if (!targetRecipeId) {
    if (group) {
      targetRecipeId = store.houseChoices[group.id] || group.houseVersionId;
    } else {
      targetRecipeId = fichaId;
    }
  }

  const recipe = await getRecipeById(targetRecipeId);
  if (!recipe) {
    mount.innerHTML = `<div class="cz-shell"><p>Ficha não encontrada.</p><button class="cz-btn-primary" onclick="location.hash='#cozinha'">Voltar ao Fichário</button></div>`;
    return;
  }

  if (store.currentRecipe?.id !== recipe.id) {
    store.currentRecipe = recipe;
    store.currentFicha = fichaId;
    store.scale = 1;
    store.checkedIngs = new Set();
    store.checkedSteps = new Set();
    store.activeVideoIdx = 0;
    store.videoPlaying = false;
    store.detailOpen = null;
    store.activeTab = initialTab === "video" ? "video" : "ingredientes";
  } else if (initialTab === "video") {
    store.activeTab = "video";
  }

  // Carregar outras versões se for grupo
  let groupMembers = [];
  if (group) {
    groupMembers = (await Promise.all(group.members.map((id) => getRecipeById(id)))).filter(Boolean);
  }
  let homonymRecs = [];
  if (recipe.homonymIds && recipe.homonymIds.length) {
    homonymRecs = (await Promise.all(recipe.homonymIds.map((id) => getRecipeById(id)))).filter(Boolean);
  }

  const videos = getVideosForRecipe(fichaId, recipe.id);
  const paintFicha = () => {
    const fontPx = FONT_PX[store.fontLevel] || 20;
    const scaledYield = recipe.yield?.value
      ? `Rende ${formatQty(recipe.yield.value * store.scale)} ${esc(recipe.yield.unit || "porções")}`
      : `rendimento não informado no caderno`;

    const costDetailHtml = store.detailOpen === "cost" ? `
      <div class="cz-popover">
        <strong>Estimativa de custo (Manaus · Cesta ${esc(recipe.cost.pricesAsOf || "2026-12")})</strong>
        ${recipe.cost.confidence === "baixa" || !recipe.cost.tier
          ? `<p>Cobertura de ingredientes precificados: ${Math.round((recipe.cost.coverage || 0) * 100)}% (abaixo do mínimo de 70%). Por segurança, não exibimos cifrões.</p>`
          : `<p>Total estimado da receita (${store.scale}×): <strong>R$ ${(recipe.cost.totalBRL * store.scale).toFixed(2).replace(".", ",")}</strong>${recipe.cost.perServingBRL ? ` · R$ ${recipe.cost.perServingBRL.toFixed(2).replace(".", ",")}/porção` : ""}</p>
             <p>Cobertura: ${Math.round(recipe.cost.coverage * 100)}% · Confiança: ${esc(recipe.cost.confidence)}</p>`
        }
        ${recipe.cost.unpriced?.length ? `<p class="cz-pop-muted">Sem preço na tabela: ${esc(recipe.cost.unpriced.join(", "))}</p>` : ""}
      </div>
    ` : "";

    const compDetailHtml = store.detailOpen === "comp" ? `
      <div class="cz-popover">
        <strong>Complexidade: ${recipe.complexity.level} de 5 chapéus</strong>
        <p>${recipe.complexity.factors?.length ? "Fatores: " + esc(recipe.complexity.factors.join(" · ")) : "Preparo direto e rápido."}</p>
      </div>
    ` : "";

    const ingsHtml = recipe.ingredients.length
      ? recipe.ingredients.map((ing, i) => {
          const checked = store.checkedIngs.has(i);
          return `
            <label class="cz-check-row ${checked ? "is-checked" : ""}">
              <input type="checkbox" data-ing-idx="${i}" ${checked ? "checked" : ""}>
              <span>${formatScaledIngredient(ing, store.scale)}</span>
            </label>
          `;
        }).join("")
      : `<p class="cz-muted-box">Ingredientes integrados ao texto de preparo (veja abaixo).</p>`;

    const stepsHtml = recipe.steps.map((st, i) => {
      const checked = store.checkedSteps.has(i);
      const tm = detectStepTimer(st);
      return `
        <div class="cz-step-row ${checked ? "is-checked" : ""}">
          <label class="cz-step-check">
            <input type="checkbox" data-step-idx="${i}" ${checked ? "checked" : ""}>
            <span class="cz-step-num">${i + 1}</span>
          </label>
          <div class="cz-step-content">
            <p>${esc(st)}</p>
            ${tm ? `<button type="button" class="cz-inline-timer" data-start-tm="${tm.seconds}" data-tm-lbl="${esc(tm.label)}">⏱ Iniciar timer (${esc(tm.label)})</button>` : ""}
          </div>
        </div>
      `;
    }).join("");

    const otherVersionsHtml = group && groupMembers.length > 1 ? `
      <section class="cz-footer-block">
        <div class="cz-footer-block-head">
          <h3>Outras versões desta receita (${groupMembers.length} nos cadernos)</h3>
          <button type="button" class="cz-btn-primary" id="czOpenCompareBtn">⇄ Comparar lado a lado</button>
        </div>
        <div class="cz-ver-pills">
          ${groupMembers.map((m) => `
            <button type="button" class="cz-ver-pill ${m.id === recipe.id ? "active" : ""}" data-ver-id="${esc(m.id)}" style="--spine:${esc(m.color)}">
              <span>${esc(m.volume)} · p. ${m.page}</span>
              ${m.author ? `<small>${esc(m.author)}</small>` : ""}
              ${(store.houseChoices[group.id] || group.houseVersionId) === m.id ? `<em>★ Versão da casa</em>` : ""}
            </button>
          `).join("")}
        </div>
      </section>
    ` : "";

    const homonymsHtml = homonymRecs.length ? `
      <section class="cz-footer-block cz-homonym-box">
        <h3>Mesmo nome, outra receita</h3>
        <div class="cz-ver-pills">
          ${homonymRecs.map((h) => `
            <button type="button" class="cz-ver-pill" data-open-hom="${esc(h.fichaId)}/${esc(h.id)}" style="--spine:${esc(h.color)}">
              <span>${esc(h.title)}</span>
              <small>${esc(h.volume)} · p. ${h.page}</small>
            </button>
          `).join("")}
        </div>
      </section>
    ` : "";

    mount.innerHTML = `
      <div class="cz-shell cz-ficha-shell" style="--cz-font:${fontPx}px;--spine:${esc(recipe.color)}">
        <div class="cz-ficha-nav-top">
          <button type="button" class="cz-back-btn" id="czBackCatalog">← Voltar ao Fichário</button>
          <button type="button" class="cz-book-link-btn" id="czVerCadernoTop">📖 Ver no caderno (${esc(recipe.volume)} p. ${recipe.page})</button>
        </div>

        <header class="cz-ficha-header">
          <div class="cz-origin-row">
            <span class="cz-vol-badge" style="background:${esc(recipe.color)}">${esc(recipe.volume)} · pág. ${recipe.page}</span>
            ${recipe.author ? `<span class="cz-ficha-author">— ${esc(recipe.author)}</span>` : ""}
          </div>
          <h1 class="cz-ficha-title">${esc(recipe.title)}</h1>

          <!-- SINGLE DATA LINE: rendimento · cifrões · chapéus · tempo -->
          <div class="cz-metrics-line">
            <span class="cz-metric-item">${scaledYield}</span>
            <span class="cz-dot">·</span>
            <button type="button" class="cz-metric-btn" id="czToggleCostDetail" title="Ver detalhes do custo estimado">
              ${svgDollarIcons(recipe.cost.tier, recipe.color, recipe.cost.confidence)}
            </button>
            <span class="cz-dot">·</span>
            <button type="button" class="cz-metric-btn" id="czToggleCompDetail" title="Ver critérios de complexidade">
              ${svgChefHats(recipe.complexity.level, recipe.color)}
            </button>
            ${recipe.timeMinutes ? `<span class="cz-dot">·</span><span class="cz-metric-item">⏱ ${recipe.timeMinutes} min</span>` : ""}
          </div>
          ${costDetailHtml}
          ${compDetailHtml}
          ${renderAllergensBanner(recipe.allergens)}
        </header>

        <!-- MOBILE & PORTRAIT STICKY TABS -->
        <nav class="cz-tabs" role="tablist" aria-label="Seções da receita">
          <button type="button" class="cz-tab ${store.activeTab === "ingredientes" ? "active" : ""}" data-tab="ingredientes" role="tab" aria-selected="${store.activeTab === "ingredientes"}">Ingredientes</button>
          <button type="button" class="cz-tab ${store.activeTab === "preparo" ? "active" : ""}" data-tab="preparo" role="tab" aria-selected="${store.activeTab === "preparo"}">Preparo</button>
          <button type="button" class="cz-tab ${store.activeTab === "video" ? "active" : ""}" data-tab="video" role="tab" aria-selected="${store.activeTab === "video"}">Vídeo ${videos.length ? "(" + videos.length + ")" : ""}</button>
        </nav>

        <!-- WORKBENCH: 1 COL ON MOBILE/PORTRAIT, 2 COLS ON LANDSCAPE/DESKTOP -->
        <div class="cz-workbench" data-active-tab="${store.activeTab}">
          <section class="cz-col-ing" aria-label="Ingredientes">
            <div class="cz-section-head">
              <h2>Ingredientes</h2>
              <div class="cz-scaler" role="group" aria-label="Multiplicador de porções">
                ${[0.5, 1, 2, 3].map((m) => `
                  <button type="button" class="cz-scale-btn ${store.scale === m ? "active" : ""}" data-scale="${m}">${m === 0.5 ? "½×" : m + "×"}</button>
                `).join("")}
              </div>
            </div>
            <div class="cz-ing-list">${ingsHtml}</div>
          </section>

          <div class="cz-col-main">
            <section class="cz-video-slot" aria-label="Vídeo de referência">
              ${renderAtlasVideoPlayer(videos, recipe.title)}
            </section>

            <section class="cz-col-prep" aria-label="Modo de preparo">
              <div class="cz-section-head">
                <h2>Modo de preparo</h2>
                ${recipe.mixedText ? `<span class="cz-caderno-tag">Texto como no caderno</span>` : ""}
              </div>
              <div class="cz-steps-list">${stepsHtml}</div>
              ${recipe.tips?.length ? `
                <div class="cz-tips-box">
                  <strong>Notas do caderno</strong>
                  ${recipe.tips.map((t) => `<p>${esc(t)}</p>`).join("")}
                </div>
              ` : ""}
            </section>
          </div>
        </div>

        <footer class="cz-ficha-footer">
          ${otherVersionsHtml}
          ${homonymsHtml}
          <div class="cz-footer-actions">
            <button type="button" class="cz-btn-outline" id="czVerCadernoFoot">📖 Ver no caderno (#${esc(recipe.bookId)}/p${recipe.page})</button>
            <button type="button" class="cz-btn-wa" id="czShareWaFoot">Compartilhar no WhatsApp</button>
          </div>
        </footer>
      </div>

      <!-- FIXED BOTTOM KITCHEN BAR: Wake Lock + 4-level Font + Multi-Timers -->
      <div class="cz-bottom-bar" role="region" aria-label="Controles de cozinha">
        <div class="cz-timers-tray" id="czTimersTray" hidden></div>
        <div class="cz-bar-row">
          <button type="button" class="cz-bar-btn ${store.wakeLockActive ? "active" : ""}" id="czWakeBtn" aria-pressed="${store.wakeLockActive}">
            ☀ <span>${store.wakeLockActive ? "Tela acesa ✓" : "Tela acesa"}</span>
          </button>
          <div class="cz-font-group" role="group" aria-label="Tamanho da fonte">
            ${FONT_LABELS.map((lbl, idx) => `
              <button type="button" class="cz-font-btn ${store.fontLevel === idx ? "active" : ""}" data-fl="${idx}" aria-label="Fonte ${FONT_PX[idx]}px">${lbl}</button>
            `).join("")}
          </div>
        </div>
      </div>
    `;

    renderTimersTray();

    // Bind Ficha interactions
    document.getElementById("czBackCatalog").onclick = () => API.navigate("#cozinha");
    const openBook = () => API.openBookPage(recipe.bookId, recipe.page);
    document.getElementById("czVerCadernoTop").onclick = openBook;
    document.getElementById("czVerCadernoFoot").onclick = openBook;
    document.getElementById("czShareWaFoot").onclick = () => API.shareWhatsAppCustom(getShareText());

    document.getElementById("czToggleCostDetail").onclick = () => {
      store.detailOpen = store.detailOpen === "cost" ? null : "cost";
      paintFicha();
    };
    document.getElementById("czToggleCompDetail").onclick = () => {
      store.detailOpen = store.detailOpen === "comp" ? null : "comp";
      paintFicha();
    };

    document.querySelectorAll(".cz-tab").forEach((b) => {
      b.onclick = () => {
        store.activeTab = b.dataset.tab;
        paintFicha();
      };
    });

    document.querySelectorAll("[data-scale]").forEach((b) => {
      b.onclick = () => {
        store.scale = Number(b.dataset.scale);
        paintFicha();
      };
    });

    document.querySelectorAll("[data-ing-idx]").forEach((cb) => {
      cb.onchange = () => {
        const i = Number(cb.dataset.ingIdx);
        if (cb.checked) store.checkedIngs.add(i); else store.checkedIngs.delete(i);
        cb.closest(".cz-check-row").classList.toggle("is-checked", cb.checked);
      };
    });

    document.querySelectorAll("[data-step-idx]").forEach((cb) => {
      cb.onchange = () => {
        const i = Number(cb.dataset.stepIdx);
        if (cb.checked) store.checkedSteps.add(i); else store.checkedSteps.delete(i);
        cb.closest(".cz-step-row").classList.toggle("is-checked", cb.checked);
      };
    });

    document.querySelectorAll("[data-start-tm]").forEach((b) => {
      b.onclick = () => startTimer(b.dataset.tmLbl, Number(b.dataset.startTm));
    });

    const playBtn = document.getElementById("czPlayVideoBtn");
    if (playBtn) {
      playBtn.onclick = () => { store.videoPlaying = true; paintFicha(); };
    }
    const colBtn = document.getElementById("czCollapseVideoBtn");
    if (colBtn) {
      colBtn.onclick = () => { store.videoCollapsed = !store.videoCollapsed; paintFicha(); };
    }
    document.querySelectorAll("[data-vid-idx]").forEach((b) => {
      b.onclick = () => {
        store.activeVideoIdx = Number(b.dataset.vidIdx);
        store.videoPlaying = true;
        paintFicha();
      };
    });

    const cmpBtn = document.getElementById("czOpenCompareBtn");
    if (cmpBtn && group) cmpBtn.onclick = () => API.navigate(`#comparar/${group.id}`);

    document.querySelectorAll("[data-ver-id]").forEach((b) => {
      b.onclick = () => API.navigate(`#cozinha/${fichaId}/${b.dataset.verId}`);
    });
    document.querySelectorAll("[data-open-hom]").forEach((b) => {
      b.onclick = () => API.navigate(`#cozinha/${b.dataset.openHom}`);
    });

    document.getElementById("czWakeBtn").onclick = toggleWakeLock;
    document.querySelectorAll("[data-fl]").forEach((b) => {
      b.onclick = () => {
        store.fontLevel = Number(b.dataset.fl);
        try { localStorage.setItem("mouta_cz_font", String(store.fontLevel)); } catch (_) {}
        paintFicha();
      };
    });
  };

  paintFicha();
}

// ------------------------------------------------------------------
// VIEW C: COMPARADOR DE VERSÕES (#comparar/<groupId>) — Ordem Vol. I -> VII
// ------------------------------------------------------------------
async function renderComparatorView(mount, groupId) {
  const group = store.groups.find((g) => g.id === groupId);
  if (!group) {
    mount.innerHTML = `<div class="cz-shell"><p>Grupo de comparação não encontrado.</p><button class="cz-btn-primary" onclick="location.hash='#cozinha'">Voltar</button></div>`;
    return;
  }

  const members = (await Promise.all(group.members.map((id) => getRecipeById(id)))).filter(Boolean);
  // Garantir ordem estrita dos cadernos (Vol. I -> Vol. VII)
  members.sort((a, b) => a.bookOrder - b.bookOrder || a.page - b.page);

  // Construir matriz alinhada de ingredientes por nome canônico/normalizado
  const keys = [];
  const keySet = new Set();
  const memberMap = members.map((m) => {
    const map = new Map();
    for (const ing of m.ingredients) {
      const k = ing.canonical || norm(ing.item).slice(0, 26) || norm(ing.raw).slice(0, 26);
      if (!k) continue;
      if (!keySet.has(k)) { keySet.add(k); keys.push(k); }
      map.set(k, map.has(k) ? map.get(k) + " + " + ing.raw : ing.raw);
    }
    return map;
  });

  let mobileIdx = 0;

  const paintCompare = () => {
    const houseId = store.houseChoices[group.id] || group.houseVersionId;
    mount.innerHTML = `
      <div class="cz-shell cz-cmp-shell">
        <div class="cz-ficha-nav-top">
          <button type="button" class="cz-back-btn" id="czCmpBack">← Voltar à ficha</button>
          <span class="cz-kicker">COMPARADOR · ORDEM DOS CADERNOS (VOL. I → VII)</span>
        </div>

        <h1 class="cz-ficha-title">${esc(group.title)}</h1>
        <p class="cz-sub">${members.length} versões encontradas nos cadernos. Ingredientes exclusivos e quantidades diferentes aparecem destacados.</p>

        <!-- MOBILE TABS PER VOLUME -->
        <div class="cz-cmp-mob-tabs">
          ${members.map((m, i) => `
            <button type="button" class="cz-chip ${i === mobileIdx ? "active" : ""}" data-mob-i="${i}" style="border-color:${esc(m.color)}">
              ${esc(m.volume)} · p. ${m.page}
            </button>
          `).join("")}
        </div>

        <div class="cz-cmp-grid" style="--cols:${Math.min(3, members.length)}">
          ${members.map((m, idx) => {
            const isHouse = m.id === houseId;
            return `
              <article class="cz-cmp-col ${idx === mobileIdx ? "is-mob-active" : ""}" style="--spine:${esc(m.color)}">
                <header class="cz-cmp-col-head" style="background:${esc(m.color)}">
                  <div class="cz-cmp-col-top">
                    <strong>${esc(m.volume)} · pág. ${m.page}</strong>
                    ${isHouse ? `<span class="cz-house-tag">★ Versão da casa</span>` : ""}
                  </div>
                  <h2>${esc(m.title)}</h2>
                  ${m.author ? `<small>— ${esc(m.author)}</small>` : ""}
                </header>
                <div class="cz-cmp-col-actions">
                  <button type="button" class="cz-btn-sm" data-use-ficha="${esc(m.id)}">Cozinhar esta</button>
                  <button type="button" class="cz-btn-sm" data-open-bk="${esc(m.bookId)}:${m.page}">Ver no caderno</button>
                  ${!isHouse ? `<button type="button" class="cz-btn-sm cz-btn-star" data-set-house="${esc(m.id)}">★ Eleger versão da casa</button>` : ""}
                </div>
                <div class="cz-cmp-metrics">
                  ${svgDollarIcons(m.cost.tier, m.color, m.cost.confidence)}
                  <span class="cz-dot">·</span>
                  ${svgChefHats(m.complexity.level, m.color)}
                </div>
                <div class="cz-cmp-ings">
                  <h3>Ingredientes alinhados</h3>
                  ${keys.map((k) => {
                    const val = memberMap[idx].get(k);
                    const presentCount = memberMap.filter((mp) => mp.has(k)).length;
                    const vals = new Set(memberMap.map((mp) => norm(mp.get(k) || "")).filter(Boolean));
                    const isUnique = val && presentCount === 1;
                    const isDiffQty = val && presentCount > 1 && vals.size > 1;
                    return `
                      <div class="cz-cmp-row ${!val ? "is-missing" : ""} ${isUnique ? "is-unique" : ""} ${isDiffQty ? "is-diff" : ""}">
                        <span class="cz-cmp-key">${esc(k)}</span>
                        <span class="cz-cmp-val">${val ? esc(val) : "—"}</span>
                      </div>
                    `;
                  }).join("")}
                </div>
              </article>
            `;
          }).join("")}
        </div>
      </div>
    `;

    document.getElementById("czCmpBack").onclick = () => API.navigate(`#cozinha/${group.id}`);
    document.querySelectorAll("[data-mob-i]").forEach((b) => {
      b.onclick = () => { mobileIdx = Number(b.dataset.mobI); paintCompare(); };
    });
    document.querySelectorAll("[data-use-ficha]").forEach((b) => {
      b.onclick = () => API.navigate(`#cozinha/${group.id}/${b.dataset.useFicha}`);
    });
    document.querySelectorAll("[data-open-bk]").forEach((b) => {
      b.onclick = () => {
        const [bid, pg] = b.dataset.openBk.split(":");
        API.openBookPage(bid, Number(pg));
      };
    });
    document.querySelectorAll("[data-set-house]").forEach((b) => {
      b.onclick = () => {
        store.houseChoices[group.id] = b.dataset.setHouse;
        try { localStorage.setItem("mouta_house_versions", JSON.stringify(store.houseChoices)); } catch (_) {}
        paintCompare();
      };
    });
  };

  paintCompare();
}
