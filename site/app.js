/* Ad Fontes — the Bible in Hebrew, Greek, Latin and English, with every original word open to study. */
(function () {
  "use strict";

  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
  const DATA = "data/";

  // ------------------------------------------------------------------ settings
  const DEFAULTS = {
    view: "polyglot", marks: "full", translit: false, lxx: true, latin: true, english: true,
    tr: { ot: "bsb", nt: "ylt", dc: "kjv" }, size: 1,
    night: window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches,
  };
  const store = {
    get(k, d) { try { const v = localStorage.getItem("adfontes:" + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem("adfontes:" + k, JSON.stringify(v)); } catch (e) { /* storage unavailable */ } },
  };
  const saved = store.get("settings2", {});
  const settings = Object.assign({}, DEFAULTS, saved, { tr: Object.assign({}, DEFAULTS.tr, saved.tr || {}) });
  const saveSettings = () => store.set("settings2", settings);

  // ------------------------------------------------------------------ state
  let index = null;
  let current = { book: "Gen", ch: 1, verse: null };
  let chapter = null;       // chapter data
  let english = {};         // verse -> string | {t:[], a:[]}
  let keepStudy = false;
  let selected = null;      // { v, i } of the word in study
  let studyCtx = null;
  const cache = new Map();

  // ------------------------------------------------------------------ helpers
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const bookInfo = (code) => index.books.find((b) => b.code === code);
  const sectionOf = (code) => (bookInfo(code) || {}).section;
  const isTouch = () => window.matchMedia && matchMedia("(hover: none)").matches;

  function hebMarks(s) {
    if (settings.marks === "full") return s;
    if (settings.marks === "vowels") return s.replace(/[֑-ֽׅ֯ׄ]/g, "");
    return s.replace(/[֑-ׇֽֿׁׂׅׄ͏]/g, "");
  }

  function fetchJSON(url) {
    if (!cache.has(url)) {
      const p = fetch(url).then((r) => { if (!r.ok) throw new Error(r.status + " " + url); return r.json(); });
      cache.set(url, p);
      p.catch(() => cache.delete(url));
    }
    return cache.get(url);
  }
  function baseStrong(s) {
    const m = /([HG])(\d+)/.exec(s || "");
    return m ? m[1] + String(+m[2]).padStart(4, "0") : "";
  }
  const shard = (kind, st) => `${DATA}${kind}/${st[0]}/${String(Math.floor(+st.slice(1, 5) / 100)).padStart(2, "0")}.json`;
  async function lookup(kind, st) {
    const b = baseStrong(st);
    if (!b) return null;
    const d = await fetchJSON(shard(kind, b)).catch(() => ({}));
    if (kind === "lex") return d[st] || d[b] || null;
    return d[b] || null;
  }

  function mainSeg(w, section) {
    const segs = (w[3] || "").split("/");
    if (section !== "ot") return segs[0];
    return segs.find((x) => x.includes("{")) || segs.find((x) => /^H\d/.test(x) && !/^H9\d{3}/.test(x)) || "";
  }
  const rootStrong = (w, section) => baseStrong(mainSeg(w, section));
  const dStrong = (w, section) => mainSeg(w, section).replace(/[{}+]/g, "");

  function refLabel(ref) {
    const [b, c, v] = ref.split(".");
    const info = bookInfo(b);
    return `${info ? info.name : b} ${c}:${v}`;
  }
  function refHref(ref) { const [b, c, v] = ref.split("."); return `#/${b}/${c}/${v}`; }

  // ------------------------------------------------------------------ routing
  function parseHash() {
    const h = location.hash.replace(/^#\/?/, "");
    if (h === "about") return { about: true };
    const [book, ch, v] = h.split("/");
    if (book && bookInfo(book)) {
      const info = bookInfo(book);
      const c = info.chapters.includes(+ch) ? +ch : info.chapters[0];
      return { book, ch: c, verse: v ? +v : null };
    }
    return null;
  }
  function go(book, ch, verse) {
    const h = "#/" + book + "/" + ch + (verse ? "/" + verse : "");
    if (location.hash === h) route(); else location.hash = h;
  }
  async function route() {
    const r = parseHash();
    if (r && r.about) return renderAbout();
    if (!r) {
      const last = store.get("last", { book: "Gen", ch: 1 });
      return go(bookInfo(last.book) ? last.book : "Gen", last.ch || 1);
    }
    const sameChapter = chapter && r.book === current.book && r.ch === current.ch && $(".verse");
    current = r;
    store.set("last", { book: r.book, ch: r.ch });
    if (sameChapter) { keepStudy = false; return focusVerse(r.verse, true); }
    await renderChapter();
  }
  function neighbor(dir) {
    const books = index.books;
    let bi = books.findIndex((b) => b.code === current.book);
    let chs = books[bi].chapters;
    let ci = chs.indexOf(current.ch) + dir;
    if (ci < 0) { bi = (bi - 1 + books.length) % books.length; chs = books[bi].chapters; ci = chs.length - 1; }
    else if (ci >= chs.length) { bi = (bi + 1) % books.length; chs = books[bi].chapters; ci = 0; }
    return { book: books[bi].code, ch: chs[ci] };
  }

  // ------------------------------------------------------------------ translations
  const trList = (section) => (index.translations && index.translations[section]) || [];
  function trInfo(section) {
    const list = trList(section);
    return list.find((t) => t[0] === settings.tr[section]) || list[0] || ["", "", 0];
  }

  // ------------------------------------------------------------------ rendering: words
  function hebWordHTML(w, i) {
    let display = hebMarks((w[0] || "").replace(/\//g, ""));
    const punct = hebMarks((w[5] || "").replace(/\//g, ""));
    let after = " ", mark = "";
    if (punct.startsWith("־")) { display += punct; after = ""; }
    else if (punct) {
      const m = /^(.*?)\s*([ספ])?$/.exec(punct.trim());
      const core = (m && m[1]) || "";
      if (core === "׀") after = " ׀ ";
      else display += core.replace(/\s+/g, "");
      if (m && m[2]) mark = `<span class="pm" title="${m[2] === "פ" ? "Open paragraph (petuchah)" : "Closed paragraph (setumah)"}">${m[2]}</span>`;
    }
    const q = (w[6] || "").includes("q");
    return `<button class="w${q ? " qere" : ""}" data-i="${i}" data-s="${rootStrong(w, "ot")}">${esc(display)}${glossHTML(w)}</button>${mark}${after}`;
  }
  function grkWordHTML(w, i) {
    return `<button class="w" data-i="${i}" data-s="${rootStrong(w, "nt")}">${esc(w[0])}${glossHTML(w)}</button> `;
  }
  function glossHTML(w) {
    if (settings.view !== "interlinear") return "";
    const g = (w[2] || "").replace(/\//g, "").replace(/\s+/g, " ").trim();
    let s = `<span class="gl">${esc(g || "·")}</span>`;
    if (settings.translit && w[1]) s += `<span class="tl">${esc(w[1].replace(/\//g, ""))}</span>`;
    return s;
  }

  function englishHTML(vnum) {
    const e = english[vnum];
    if (!e) return "";
    if (typeof e === "string") return esc(e);
    return e.t.map((tok, k) => {
      const a = e.a[k];
      const links = a === -1 || a == null ? "" : Array.isArray(a) ? a.join(" ") : String(a);
      const sp = /\s$/.test(tok) ? " " : "";
      const word = tok.replace(/\s+$/, "");
      return links ? `<span class="tok" data-a="${links}">${esc(word)}</span>${sp}` : `${esc(word)}${sp}`;
    }).join("");
  }

  function vnumHTML(v) {
    const alt = v.er && v.er !== "title" ? `<span class="alt">Eng ${esc(v.er)}</span>` : "";
    return `<a class="vnum" href="#/${current.book}/${current.ch}/${v.v}" aria-label="Verse ${v.v}">${v.v}${alt}</a>`;
  }

  function originalHTML(v, section) {
    if (section === "dc") return `<p class="orig grk" lang="grc">${vnumHTML(v)}${esc(v.lxx)}</p>`;
    const heb = section === "ot";
    const words = (v.w || []).map((w, i) => (heb ? hebWordHTML(w, i) : grkWordHTML(w, i))).join("");
    return `<p class="orig ${heb ? "heb" : "grk"}" lang="${heb ? "he" : "grc"}" dir="${heb ? "rtl" : "ltr"}">${vnumHTML(v)}${words}</p>`;
  }

  // columns shown in polyglot, in order
  function columns(section) {
    const cols = [["orig", section === "ot" ? "Hebrew" : section === "nt" ? "Greek" : "Greek (Septuagint)"]];
    if (settings.english) cols.push(["eng", `English (${trInfo(section)[1]})`]);
    if (section === "ot" && settings.lxx) cols.push(["lxx", "Greek (Septuagint)"]);
    if (settings.latin) cols.push(["lat", "Latin (Vulgate)"]);
    return cols;
  }

  const none = '<span class="none">—</span>';
  function verseHTML(v, section) {
    const id = `v${v.v}`;
    if (settings.view === "polyglot") {
      const cells = columns(section).map(([k]) => {
        if (k === "orig") return `<div class="cell c-orig">${originalHTML(v, section)}</div>`;
        if (k === "eng") return `<div class="cell c-eng" lang="en">${englishHTML(v.v) || none}</div>`;
        if (k === "lxx") return `<div class="cell c-lxx" lang="grc">${v.lxx ? (v.lr ? `<span class="lr">${esc(v.lr)}</span> ` : "") + esc(v.lxx) : none}</div>`;
        return `<div class="cell c-lat" lang="la">${v.la ? esc(v.la) : none}</div>`;
      });
      return `<section class="verse row" id="${id}" data-v="${v.v}">${cells.join("")}</section>`;
    }
    const sup = [];
    if (settings.english && english[v.v]) sup.push(`<div class="eng" lang="en"><span class="tag">${esc(trInfo(section)[1])}</span>${englishHTML(v.v)}</div>`);
    if (section === "ot" && settings.lxx && v.lxx) sup.push(`<div class="lxx" lang="grc"><span class="tag">LXX${v.lr ? " " + esc(v.lr) : ""}</span>${esc(v.lxx)}</div>`);
    if (settings.latin && v.la) sup.push(`<div class="la" lang="la"><span class="tag">Vulgate</span>${esc(v.la)}</div>`);
    return `<section class="verse" id="${id}" data-v="${v.v}">${originalHTML(v, section)}${sup.length ? `<div class="support">${sup.join("")}</div>` : ""}</section>`;
  }

  async function renderChapter() {
    const el = $("#chapter");
    const info = bookInfo(current.book);
    const section = info.section;
    $("#placeLabel").textContent = `${info.name} ${current.ch}`;
    document.title = `${info.name} ${current.ch} · Ad Fontes`;
    const tr = trInfo(section);
    try {
      const [ch, en] = await Promise.all([
        fetchJSON(`${DATA}${current.book}/${current.ch}.json`),
        tr[0] ? fetchJSON(`${DATA}en/${tr[0]}/${current.book}/${current.ch}.json`).catch(() => ({})) : Promise.resolve({}),
      ]);
      chapter = ch;
      english = en;
    } catch (e) {
      el.innerHTML = `<p class="error">This chapter could not be loaded. Check your connection, then reload the page.</p>`;
      return;
    }
    const headLang = section === "ot" ? "heb" : "grk";
    const note = section === "dc" ? `<p class="source-note">Read from the Septuagint Greek (Swete), the form in which the Church received this book.</p>` : "";
    const cols = columns(section);
    const poly = settings.view === "polyglot";
    el.className = `view-${settings.view} sec-${section}` + (poly ? ` cols-${cols.length}` : "");
    el.style.setProperty("--cols", cols.map(([k]) => ({ orig: section === "ot" ? "1.35fr" : "1.25fr", eng: "1.1fr", lxx: "1fr", lat: ".95fr" }[k])).join(" "));
    el.innerHTML =
      `<header class="chap-head ${headLang}">
         <h1 class="orig ${headLang}" lang="${headLang === "heb" ? "he" : "grc"}">${esc(headLang === "heb" ? hebMarks(info.orig) : info.orig)}</h1>
         <div class="eng"><span>${esc(info.name)}</span><span class="num">${current.ch}</span></div>
       </header>${note}` +
      (poly ? `<div class="row head" aria-hidden="true">${cols.map(([k, label]) => `<div class="cell c-${k}">${esc(label)}</div>`).join("")}</div>` : "") +
      chapter.verses.map((v) => verseHTML(v, section)).join("");
    if (keepStudy) keepStudy = false; else closeStudy();
    focusVerse(current.verse, false);
    const n = neighbor(1);
    fetchJSON(`${DATA}${n.book}/${n.ch}.json`).catch(() => {});
  }

  function focusVerse(vnum, smooth) {
    $$(".verse.target").forEach((x) => x.classList.remove("target"));
    if (!vnum) { if (!smooth) window.scrollTo(0, 0); return; }
    const t = document.getElementById("v" + vnum);
    if (t) { t.classList.add("target"); t.scrollIntoView({ block: "start", behavior: smooth ? "smooth" : "auto" }); }
  }

  // ------------------------------------------------------------------ hover linking + word bar
  const clearLit = () => $$(".lit").forEach((x) => x.classList.remove("lit"));

  function lightWord(btn) {
    clearLit();
    const verse = btn.closest(".verse");
    btn.classList.add("lit");
    $$(`.tok[data-a~="${btn.dataset.i}"]`, verse).forEach((t) => t.classList.add("lit"));
  }
  function lightToken(tok) {
    clearLit();
    const verse = tok.closest(".verse");
    tok.classList.add("lit");
    for (const i of tok.dataset.a.split(" ")) {
      const b = $(`.w[data-i="${i}"]`, verse);
      if (b) b.classList.add("lit");
      $$(`.tok[data-a~="${i}"]`, verse).forEach((t) => t.classList.add("lit"));
    }
  }

  function wordData(btn) {
    const v = chapter.verses.find((x) => x.v === +btn.closest(".verse").dataset.v);
    return { v, w: v.w[+btn.dataset.i], i: +btn.dataset.i };
  }
  const parsingOf = (w, section) => (section === "ot" ? Morph.hebrew(w[4] || "").join(" + ") : Morph.greek(w[4]).join("; "));
  const cleanForm = (w, heb) => (heb ? hebMarks(w[0].replace(/\//g, "")) : w[0].replace(/[,.;·:!?]+$/, ""));
  const glossOf = (w) => (w[2] || "").replace(/\//g, "").replace(/\s+/g, " ").trim().replace(/[,.;:·]+$/, "");

  function showBar(btn) {
    if (isTouch()) return;
    const { w } = wordData(btn);
    const section = sectionOf(current.book);
    const heb = section === "ot";
    $("#wordbar").innerHTML = `<span class="wb-word ${heb ? "heb" : "grk"}" lang="${heb ? "he" : "grc"}">${esc(cleanForm(w, heb))}</span>
      ${w[1] ? `<span class="wb-tl">${esc(w[1].replace(/\//g, ""))}</span>` : ""}
      <span class="wb-gl">${esc(glossOf(w))}</span>
      <span class="wb-parse">${esc(parsingOf(w, section))}</span>
      <span class="strong">${esc(rootStrong(w, section))}</span>`;
    $("#wordbar").classList.add("on");
  }
  const hideBar = () => $("#wordbar").classList.remove("on");

  // ------------------------------------------------------------------ study panel
  function closeStudy() {
    $("#study").hidden = true;
    document.body.classList.remove("studying");
    $$(".w.sel, .w.same").forEach((b) => b.classList.remove("sel", "same"));
    selected = null;
  }
  function openPanel(html) {
    const study = $("#study");
    $("#studyBody").innerHTML = html;
    study.hidden = false;
    document.body.classList.add("studying");
    study.scrollTop = 0;
  }

  const TABS = [["word", "Word"], ["dict", "Dictionaries"], ["conc", "Concordance"]];
  function tabsHTML(active, hasWord) {
    return `<div class="tabs" role="tablist">${TABS.filter(([k]) => hasWord || k !== "word").map(([k, label]) =>
      `<button role="tab" data-tab="${k}" aria-selected="${k === active}">${label}</button>`).join("")}</div><div id="tabBody" role="tabpanel"></div>`;
  }

  function englishFor(vnum, i) {
    const e = english[vnum];
    if (!e || typeof e === "string") return "";
    const toks = e.t.filter((_, k) => { const a = e.a[k]; return a === i || (Array.isArray(a) && a.includes(i)); });
    return toks.map((t) => t.trim()).join(" ").replace(/\s+([,.;:!?])/g, "$1").replace(/[,.;:]$/, "");
  }

  function openStudy(btn, tab) {
    const { v, w, i } = wordData(btn);
    const section = sectionOf(current.book);
    const heb = section === "ot";
    selected = { v: v.v, i };
    $$(".w.sel, .w.same").forEach((b) => b.classList.remove("sel", "same"));
    btn.classList.add("sel");
    const st = rootStrong(w, section);
    const same = $$(`.w[data-s="${st}"]`);
    same.forEach((b) => b !== btn && b.classList.add("same"));
    const engHere = englishFor(v.v, i);
    openPanel(`<div class="st-sub">${esc(bookInfo(current.book).name)} ${current.ch}:${v.v}</div>
      <h2 class="st-word ${heb ? "heb" : "grk"}" lang="${heb ? "he" : "grc"}">${esc(cleanForm(w, heb))}</h2>
      <div class="st-line">${w[1] ? `<span class="st-tl">${esc(w[1].replace(/\//g, ""))}</span>` : ""}<span class="strong">${esc(st)}</span></div>
      <dl class="st-facts">
        <dt>Gloss</dt><dd>${esc(glossOf(w) || "—")}</dd>
        ${engHere ? `<dt>${esc(trInfo(section)[1])}</dt><dd class="st-eng">${esc(engHere)}</dd>` : ""}
        <dt>Grammar</dt><dd>${esc(parsingOf(w, section) || "—")}</dd>
        ${same.length > 1 ? `<dt>This chapter</dt><dd>${same.length} times, underlined in the text</dd>` : ""}
      </dl>
      ${tabsHTML(tab || "word", true)}`);
    studyCtx = { kind: "word", st, ds: dStrong(w, section), w, heb };
    showTab(tab || "word");
    // on small screens the study sheet covers the lower part of the page: keep the word visible above it
    if (window.innerWidth < 1100) {
      const r = btn.getBoundingClientRect();
      const barH = $(".bar").getBoundingClientRect().height;
      if (r.top < barH + 8 || r.bottom > window.innerHeight * 0.4) window.scrollBy({ top: r.top - barH - 24, behavior: "smooth" });
    }
  }

  // study a dictionary entry directly (from a Strong's cross-reference)
  async function openLemma(st) {
    st = baseStrong(st);
    const heb = st[0] === "H";
    const d = await lookup("dict", st);
    const lemma = d && d.st ? d.st.w : st;
    $$(".w.sel, .w.same").forEach((b) => b.classList.remove("sel", "same"));
    $$(`.w[data-s="${st}"]`).forEach((b) => b.classList.add("same"));
    selected = null;
    openPanel(`<div class="st-sub">Dictionary entry</div>
      <h2 class="st-word ${heb ? "heb" : "grk"}" lang="${heb ? "he" : "grc"}">${esc(heb ? hebMarks(lemma) : lemma)}</h2>
      <div class="st-line">${d && d.st && d.st.x ? `<span class="st-tl">${esc(d.st.x)}</span>` : ""}<span class="strong">${esc(st)}</span></div>
      ${tabsHTML("dict", false)}`);
    studyCtx = { kind: "lemma", st, ds: st, heb };
    showTab("dict");
  }

  async function showTab(tab, filter) {
    $$(".tabs [data-tab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab)));
    const body = $("#tabBody");
    if (!body || !studyCtx) return;
    const ctx = studyCtx;
    body.innerHTML = `<p class="study-hint">Loading…</p>`;
    const html = tab === "word" ? await wordTab(ctx) : tab === "dict" ? await dictTab(ctx) : await concTab(ctx, filter);
    if (studyCtx === ctx && $("#tabBody")) $("#tabBody").innerHTML = html;
  }

  async function wordTab(ctx) {
    const { w, heb } = ctx;
    let html = "";
    if (heb) {
      const segs = w[0].split("/");
      const strongs = (w[3] || "").split("/");
      const glosses = (w[2] || "").split("/");
      const parses = Morph.hebrew(w[4] || "");
      if (segs.length > 1) {
        html += `<h3>Parts of the word</h3><ul class="parts">${segs.map((sg, i) => {
          const st = (strongs[i] || "").replace(/[{}+]/g, "");
          return `<li><span class="p-heb" lang="he">${esc(hebMarks(sg))}</span><span class="p-info">${esc((glosses[i] || "").trim())}
            ${st && !/^H9\d{3}/.test(st) ? `<button class="strong as-link" data-strong="${esc(st)}">${esc(st)}</button>` : ""}<span class="p-parse">${esc(parses[i] || "")}</span></span></li>`;
        }).join("")}</ul>`;
      }
      if (w[6] && w[6].includes("q")) html += `<p class="study-hint">This word follows the Qere, the reading the Masoretes noted in the margin; the consonants written in the text (Ketiv) differ.</p>`;
    }
    const brief = await lookup("lex", ctx.ds);
    if (brief) {
      const [lem, tl, , lgloss, meaning] = brief;
      html += `<h3>Definition</h3><div class="lex-head"><span class="lex-lemma ${heb ? "heb" : "grk"}" lang="${heb ? "he" : "grc"}">${esc(heb ? hebMarks(lem.replace(/^\//, "")) : lem)}</span>
        <span class="st-tl">${esc(tl)}</span></div><div class="st-gloss">${esc(lgloss)}</div>
        <div class="lex-def">${cleanLex(meaning)}</div>
        <p class="src-note">STEPBible brief lexicon, abridged from ${heb ? "Brown-Driver-Briggs" : "Abbott-Smith"}.</p>`;
    }
    const c = await lookup("conc", ctx.st);
    if (c && c.r && c.r.length) {
      html += `<h3>How it is translated</h3>${renderingsHTML(c, 6)}
        <p class="more"><button class="linkish" data-tab-go="conc">All ${c.n} occurrences</button><button class="linkish" data-tab-go="dict">Full dictionaries</button></p>`;
    }
    return html || `<p class="study-hint">No further information for this word.</p>`;
  }

  function cleanLex(s) {
    return esc(s || "").replace(/&lt;(\/?)(br|i|b|sub|sup)\s*\/?&gt;/gi, "<$1$2>").replace(/__/g, "").replace(/^(<br>\s*)+/, "");
  }

  function renderingsHTML(c, limit) {
    const top = c.r.slice(0, limit);
    const max = top[0] ? top[0][1] : 1;
    return `<ul class="renderings">${top.map(([e, n]) =>
      `<li><button class="rend" data-rend="${esc(e)}" title="Show where it is translated “${esc(e)}”"><span class="r-e">${esc(e)}</span><span class="r-bar"><span style="width:${Math.max(4, Math.round((n / max) * 100))}%"></span></span><span class="r-n">${n}</span></button></li>`).join("")}</ul>`;
  }

  async function dictTab(ctx) {
    const d = await lookup("dict", ctx.st);
    if (!d) return `<p class="study-hint">No dictionary entry for ${esc(ctx.st)}.</p>`;
    const parts = [];
    const block = (title, body, open, src) => `<details class="dict"${open ? " open" : ""}><summary>${title}</summary><div class="dict-body">${body}</div>${src ? `<p class="src-note">${src}</p>` : ""}</details>`;
    if (ctx.heb) {
      if (d.bdb) parts.push(block("Brown-Driver-Briggs", d.bdb.map((b) => `<div class="entry">${b}</div>`).join(""), true,
        "Brown, Driver and Briggs, <i>A Hebrew and English Lexicon of the Old Testament</i> (1906), via Open Scriptures."));
    } else {
      if (d.as) parts.push(block("Abbott-Smith", d.as, true, "G. Abbott-Smith, <i>A Manual Greek Lexicon of the New Testament</i> (1922)."));
      if (d.lsj) parts.push(block("Liddell-Scott-Jones, classical Greek", d.lsj.map((b) => `<div class="entry">${b}</div>`).join(""), !d.as,
        "Liddell, Scott and Jones, <i>A Greek-English Lexicon</i> (1940), via the Perseus Digital Library. Usage from Homer onward."));
    }
    if (d.st) {
      const s = d.st;
      parts.push(block("Strong’s", `<div class="lex-head"><span class="lex-lemma ${ctx.heb ? "heb" : "grk"}">${esc(ctx.heb ? hebMarks(s.w || "") : s.w || "")}</span>
        <span class="st-tl">${esc(s.x || "")}</span>${s.p ? `<span class="st-tl">(${esc(s.p)})</span>` : ""}</div>
        ${s.s ? `<p>${s.s}</p>` : ""}${s.m ? `<p>${s.m}</p>` : ""}${s.u ? `<p><b>In the King James Version:</b> ${esc(s.u)}</p>` : ""}`,
        !parts.length, "James Strong, <i>Exhaustive Concordance of the Bible</i> (1890)."));
    }
    return parts.join("") || `<p class="study-hint">No dictionary entry for ${esc(ctx.st)}.</p>`;
  }

  async function concTab(ctx, filter) {
    const c = await lookup("conc", ctx.st);
    if (!c) return `<p class="study-hint">No concordance entry for ${esc(ctx.st)}.</p>`;
    const byBook = new Map();
    for (const o of c.o) { const b = o[0].split(".")[0]; byBook.set(b, (byBook.get(b) || 0) + 1); }
    const max = Math.max(...byBook.values());
    const list = filter ? c.o.filter((o) => (o[3] || "").toLowerCase().includes(filter.toLowerCase())) : c.o;
    const shown = list.slice(0, 250);
    let lastBook = "";
    const rows = shown.map((o) => {
      const b = o[0].split(".")[0];
      const head = b !== lastBook ? `<li class="occ-book">${esc(bookInfo(b) ? bookInfo(b).name : b)}</li>` : "";
      lastBook = b;
      const [, ch, vs] = o[0].split(".");
      const here = b === current.book && +ch === current.ch && selected && +vs === selected.v && o[1] === selected.i;
      return `${head}<li class="occ${here ? " here" : ""}"><a class="ref" href="${refHref(o[0])}">${ch}:${vs}</a>
        <span class="occ-form ${ctx.heb ? "heb" : "grk"}" lang="${ctx.heb ? "he" : "grc"}">${esc(ctx.heb ? hebMarks(o[2]) : o[2])}</span>
        <span class="occ-eng">${esc(o[3] || "")}</span></li>`;
    }).join("");
    let html = `<p class="conc-sum"><b>${c.n}</b> occurrence${c.n === 1 ? "" : "s"} in <b>${byBook.size}</b> book${byBook.size === 1 ? "" : "s"}</p>`;
    if (c.r && c.r.length) html += `<h3>Translated in the Berean Standard Bible as</h3>${renderingsHTML(c, 12)}`;
    if (byBook.size > 1) {
      html += `<h3>Where it appears</h3><ul class="dist">${[...byBook.entries()].map(([b, n]) =>
        `<li><span class="d-b">${esc(bookInfo(b) ? bookInfo(b).name : b)}</span><span class="d-bar"><span style="width:${Math.max(3, Math.round((n / max) * 100))}%"></span></span><span class="d-n">${n}</span></li>`).join("")}</ul>`;
    }
    html += `<h3 id="occHead">${filter ? `Translated “${esc(filter)}” (${list.length}) <button class="linkish" data-clear-filter>Show every occurrence</button>` : "Every occurrence"}</h3>
      <ul class="occs">${rows}</ul>${list.length > shown.length ? `<p class="study-hint">Showing the first ${shown.length} of ${list.length}.</p>` : ""}`;
    if (c.lxx) {
      const lx = c.lxx.o.slice(0, 150);
      html += `<h3>In the Septuagint</h3><p class="study-hint">${c.lxx.n} verse${c.lxx.n === 1 ? "" : "s"}, found by matching the forms of this word that occur in the New Testament.</p>
        <p class="lxx-refs">${lx.map((r) => `<a class="ref" href="${refHref(r)}">${esc(refLabel(r))}</a>`).join(", ")}${c.lxx.n > lx.length ? " …" : ""}</p>`;
    }
    return html;
  }

  function moveSelection(dir) {
    const all = $$(".w");
    const cur = $(".w.sel");
    if (!cur) return;
    const next = all[all.indexOf(cur) + dir];
    if (next) {
      next.scrollIntoView({ block: "nearest" });
      const tab = $(".tabs [aria-selected='true']");
      openStudy(next, tab ? tab.dataset.tab : "word");
      lightWord(next);
    }
  }

  // ------------------------------------------------------------------ navigator
  function openNavigator(showBook) {
    const dlg = $("#navigator");
    const body = $("#navBody");
    const back = $("#navBack");
    if (showBook) {
      const info = bookInfo(showBook);
      $("#navTitle").textContent = info.name;
      back.hidden = false;
      body.innerHTML = `<div class="chapters">${info.chapters.map((c) =>
        `<button data-book="${info.code}" data-ch="${c}" class="${info.code === current.book && c === current.ch ? "current" : ""}">${c}</button>`).join("")}</div>`;
    } else {
      $("#navTitle").textContent = "Books";
      back.hidden = true;
      const groups = [["ot", "Old Testament, in Hebrew"], ["dc", "Deuterocanon, in the Septuagint Greek"], ["nt", "New Testament, in Greek"]];
      body.innerHTML = groups.map(([sec, label]) => `<div class="testament"><h3>${label}</h3><div class="books">${
        index.books.filter((b) => b.section === sec).map((b) =>
          `<button class="book${b.code === current.book ? " current" : ""}" data-pick="${b.code}">
             <span class="bn">${esc(b.name)}</span><span class="bo ${sec === "ot" ? "heb" : "grk"}">${esc(b.orig)}</span></button>`).join("")
      }</div></div>`).join("");
    }
    if (!dlg.open) dlg.showModal();
  }

  // ------------------------------------------------------------------ settings UI
  function applySettings() {
    document.documentElement.dataset.theme = settings.night ? "night" : "day";
    document.documentElement.style.setProperty("--scale", settings.size);
    $$("#viewSeg [data-view]").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.view === settings.view)));
  }
  function syncForm() {
    const f = $("#settingsForm");
    $("#trChoices").innerHTML = ["ot", "nt", "dc"].map((sec) => {
      const label = { ot: "Old Testament", nt: "New Testament", dc: "Deuterocanon" }[sec];
      return `<div class="tr-group"><span class="tr-sec">${label}</span>${trList(sec).map(([id, name, linked]) =>
        `<label><input type="radio" name="tr_${sec}" value="${id}"${settings.tr[sec] === id ? " checked" : ""}> ${esc(name)}${linked ? ' <span class="linked">linked</span>' : ""}</label>`).join("")}</div>`;
    }).join("");
    for (const el of f.elements) {
      if (!el.name || el.name.startsWith("tr_")) continue;
      if (el.type === "radio") el.checked = settings[el.name] === el.value;
      else if (el.type === "checkbox") el.checked = !!settings[el.name];
      else if (el.type === "range") el.value = settings[el.name];
    }
  }
  function rerender() {
    if (!chapter) return;
    keepStudy = !$("#study").hidden;
    const sel = selected;
    const tab = $(".tabs [aria-selected='true']");
    const tabName = tab ? tab.dataset.tab : "word";
    renderChapter().then(() => {
      if (!sel) return;
      const b = $(`#v${sel.v} .w[data-i="${sel.i}"]`);
      if (b) openStudy(b, tabName);
    });
  }

  // ------------------------------------------------------------------ about
  function renderAbout() {
    closeStudy();
    chapter = null;
    $("#placeLabel").textContent = "About";
    document.title = "About · Ad Fontes";
    $("#chapter").className = "view-about";
    $("#chapter").innerHTML = `<article class="about">
      <h1>Ad Fontes</h1>
      <p>A Bible read in the languages it was written in, with the Greek, Latin and English beside it. Point at any Hebrew or Greek word to see what it means and which English words translate it. Select it to open its dictionaries and every place it occurs.</p>
      <h2>Ways to read</h2>
      <dl>
        <dt>Polyglot</dt><dd>Hebrew (or Greek), English, the Septuagint and the Vulgate side by side, verse by verse, in the tradition of the printed polyglot Bibles.</dd>
        <dt>Reader</dt><dd>The original at full size, with the other languages beneath each verse.</dd>
        <dt>Interlinear</dt><dd>Each word with its English gloss beneath it.</dd>
      </dl>
      <h2>Texts</h2>
      <dl>
        <dt>Hebrew Old Testament</dt>
        <dd>Westminster Leningrad Codex, with glosses, Strong’s numbers and morphology from STEPBible’s TAHOT (Tyndale House, Cambridge, CC BY 4.0). Ketiv/Qere follows the Qere.</dd>
        <dt>Greek New Testament</dt>
        <dd>Textus Receptus, Scrivener 1894, verified word for word against Dr. Maurice Robinson’s edition; accents, glosses and parsing from STEPBible’s TAGNT (CC BY 4.0).</dd>
        <dt>Septuagint</dt>
        <dd>H. B. Swete, <i>The Old Testament in Greek</i> (1887–1894), public domain, aligned to the Hebrew verse numbering with STEPBible’s versification tables.</dd>
        <dt>Latin</dt>
        <dd>Clementine Vulgate (1592), public domain, aligned the same way.</dd>
        <dt>English</dt>
        <dd>Berean Standard Bible (public domain) and Young’s Literal Translation, linked word by word to the original through Clear Bible’s manual alignments (CC BY 4.0). Also the King James Version with Apocrypha, JPS 1917 (from Sefaria) and Douay-Rheims.</dd>
      </dl>
      <h2>Dictionaries and concordance</h2>
      <dl>
        <dt>Hebrew</dt><dd>Brown-Driver-Briggs (Open Scriptures, CC BY 4.0), Strong’s Hebrew Dictionary with its King James renderings, and STEPBible’s brief lexicon.</dd>
        <dt>Greek</dt><dd>Abbott-Smith’s <i>Manual Greek Lexicon of the New Testament</i> (CC BY-SA), Liddell-Scott-Jones for classical usage from Homer onward (Perseus Digital Library, CC BY-SA 4.0), Strong’s Greek Dictionary and STEPBible’s brief lexicon.</dd>
        <dt>Concordance</dt><dd>Built from the tagged texts: every occurrence of each word, where it clusters, how the Berean Standard Bible translates it each time, and, for Greek words, where they appear in the Septuagint.</dd>
      </dl>
      <h2>Keys</h2>
      <p>The arrow keys move between chapters; with a word open, they move from word to word. Escape closes the word study.</p>
    </article>`;
  }

  // ------------------------------------------------------------------ events
  function bind() {
    $("#prev").addEventListener("click", () => { const n = neighbor(-1); go(n.book, n.ch); });
    $("#next").addEventListener("click", () => { const n = neighbor(1); go(n.book, n.ch); });
    $("#placeBtn").addEventListener("click", () => openNavigator(null));
    $("#navBack").addEventListener("click", () => openNavigator(null));
    $("#navBody").addEventListener("click", (e) => {
      const pick = e.target.closest("[data-pick]");
      if (pick) {
        const info = bookInfo(pick.dataset.pick);
        if (info.chapters.length === 1) { $("#navigator").close(); go(info.code, info.chapters[0]); }
        else openNavigator(info.code);
        return;
      }
      const ch = e.target.closest("[data-ch]");
      if (ch) { $("#navigator").close(); go(ch.dataset.book, +ch.dataset.ch); }
    });
    $$("dialog [data-close]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));
    $$("dialog").forEach((d) => d.addEventListener("click", (e) => { if (e.target === d) d.close(); }));

    $("#viewSeg").addEventListener("click", (e) => {
      const b = e.target.closest("[data-view]");
      if (!b || b.dataset.view === settings.view) return;
      settings.view = b.dataset.view;
      saveSettings(); applySettings(); rerender();
    });

    $("#settingsBtn").addEventListener("click", () => { syncForm(); $("#settings").showModal(); $("#settingsBtn").setAttribute("aria-expanded", "true"); });
    $("#settings").addEventListener("close", () => $("#settingsBtn").setAttribute("aria-expanded", "false"));
    $("#settingsForm").addEventListener("input", (e) => {
      const el = e.target;
      if (!el.name) return;
      if (el.name.startsWith("tr_")) settings.tr[el.name.slice(3)] = el.value;
      else settings[el.name] = el.type === "checkbox" ? el.checked : el.type === "range" ? +el.value : el.value;
      saveSettings(); applySettings();
      if (el.type !== "range" && el.name !== "night") rerender();
    });

    const text = $("#chapter");
    text.addEventListener("mouseover", (e) => {
      const w = e.target.closest(".w");
      if (w) { lightWord(w); showBar(w); return; }
      const t = e.target.closest(".tok");
      if (t) lightToken(t);
    });
    text.addEventListener("mouseout", (e) => {
      const to = e.relatedTarget;
      if (!to || !to.closest || !to.closest(".w, .tok")) { clearLit(); hideBar(); }
    });
    text.addEventListener("focusin", (e) => { const w = e.target.closest(".w"); if (w) { lightWord(w); showBar(w); } });
    text.addEventListener("focusout", () => { clearLit(); hideBar(); });
    text.addEventListener("click", (e) => {
      const w = e.target.closest(".w");
      if (w) { openStudy(w); return; }
      const t = e.target.closest(".tok");
      if (t) {
        const b = $(`.w[data-i="${t.dataset.a.split(" ")[0]}"]`, t.closest(".verse"));
        if (b) openStudy(b);
      }
    });

    const study = $("#study");
    study.addEventListener("click", (e) => {
      const tab = e.target.closest("[data-tab]");
      if (tab) return showTab(tab.dataset.tab);
      const goTab = e.target.closest("[data-tab-go]");
      if (goTab) return showTab(goTab.dataset.tabGo);
      const sref = e.target.closest("[data-strong]");
      if (sref) { e.preventDefault(); return openLemma(sref.dataset.strong); }
      const rend = e.target.closest("[data-rend]");
      if (rend) {
        showTab("conc", rend.dataset.rend).then(() => { const oh = $("#occHead"); if (oh) oh.scrollIntoView({ block: "start" }); });
        return;
      }
      if (e.target.closest("[data-clear-filter]")) return showTab("conc");
      const a = e.target.closest("a[href^='#/']");
      if (a) keepStudy = true;
    });
    $("#studyClose").addEventListener("click", closeStudy);

    document.addEventListener("keydown", (e) => {
      if (e.target.closest("input, select, textarea, dialog")) return;
      if (e.key === "Escape") return closeStudy();
      if ((e.key !== "ArrowLeft" && e.key !== "ArrowRight") || e.metaKey || e.altKey || e.ctrlKey) return;
      if (selected && !$("#study").hidden) {
        e.preventDefault();
        const heb = sectionOf(current.book) === "ot";
        return moveSelection((heb ? e.key === "ArrowLeft" : e.key === "ArrowRight") ? 1 : -1);
      }
      const n = neighbor(e.key === "ArrowLeft" ? -1 : 1);
      go(n.book, n.ch);
    });
    window.addEventListener("hashchange", route);
  }

  async function init() {
    applySettings();
    bind();
    try { index = await fetchJSON(DATA + "index.json"); }
    catch (e) {
      $("#chapter").innerHTML = `<p class="error">The Bible data could not be loaded. If you opened this file directly, serve the site folder over HTTP instead (for example: python3 -m http.server).</p>`;
      return;
    }
    route();
  }
  init();
})();
