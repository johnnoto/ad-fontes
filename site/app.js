/* Ad Fontes — a reader for the Bible in its original languages. */
(function () {
  "use strict";

  const $ = (s, el = document) => el.querySelector(s);
  const DATA = "data/";

  // ------------------------------------------------------------------ settings
  const DEFAULTS = {
    marks: "full", interlinear: false, translit: false, lxx: true, english: true,
    otEng: "jps", ntEng: "kjv", dcEng: "kjv", size: 1,
    night: window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches,
  };
  const store = {
    get(k, d) { try { const v = localStorage.getItem("adfontes:" + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem("adfontes:" + k, JSON.stringify(v)); } catch (e) { /* storage unavailable */ } },
  };
  const settings = Object.assign({}, DEFAULTS, store.get("settings", {}));

  const ENG_LABEL = { jps: "JPS 1917", kjv: "KJV", ylt: "YLT", drc: "Douay-Rheims" };

  // ------------------------------------------------------------------ state
  let index = null;
  let current = { book: "Gen", ch: 1, verse: null };
  let chapter = null;
  const chapterCache = new Map();
  const lexCache = new Map();

  // ------------------------------------------------------------------ helpers
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function safeHtml(s) {
    // lexicon text: keep only a few formatting tags
    return esc(s).replace(/&lt;(\/?)(br|i|b|sub|sup)\s*\/?&gt;/gi, "<$1$2>").replace(/__/g, "").replace(/^(<br>\s*)+/, "");
  }
  function bookInfo(code) { return index.books.find((b) => b.code === code); }
  function sectionOf(code) { return (bookInfo(code) || {}).section; }

  function hebMarks(s) {
    if (settings.marks === "full") return s;
    if (settings.marks === "vowels") return s.replace(/[֑-ֽׅ֯ׄ]/g, "");
    return s.replace(/[֑-ׇֽֿׁׂׅׄ͏]/g, "");
  }

  async function fetchJSON(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(r.status + " " + url);
    return r.json();
  }

  async function loadChapter(book, ch) {
    const key = book + "/" + ch;
    if (!chapterCache.has(key)) chapterCache.set(key, fetchJSON(DATA + key + ".json"));
    return chapterCache.get(key);
  }

  async function lexEntry(strong) {
    const m = /^([HG])(\d{4})([A-Za-z]?)/.exec(strong || "");
    if (!m) return null;
    const shard = m[1] + "/" + String(Math.floor(+m[2] / 100)).padStart(2, "0");
    if (!lexCache.has(shard)) lexCache.set(shard, fetchJSON(DATA + "lex/" + shard + ".json").catch(() => ({})));
    const lex = await lexCache.get(shard);
    return lex[m[1] + m[2] + m[3]] || lex[m[1] + m[2]] || null;
  }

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
    current = r;
    store.set("last", { book: r.book, ch: r.ch });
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

  // ------------------------------------------------------------------ rendering
  function wordHTML(w, i, lang) {
    const text = w[0] || "";
    const p = w[5] || "";
    let display, after = " ";
    if (lang === "heb") {
      display = hebMarks(text.replace(/\//g, ""));
      const punct = hebMarks(p.replace(/\//g, ""));
      let mark = "";
      if (punct.startsWith("־")) { display += punct; after = ""; }
      else if (punct) {
        const m = /^(.*?)\s*([ספ])?$/.exec(punct.trim());
        const core = (m && m[1]) || "";
        if (core === "׀") after = " ׀ ";
        else display += core.replace(/\s+/g, "");
        if (m && m[2]) mark = `<span class="pm" title="${m[2] === "פ" ? "Open paragraph (petuchah)" : "Closed paragraph (setumah)"}">${m[2]}</span>`;
      }
      const cls = "w" + ((w[6] || "").includes("q") ? " qere" : "");
      const tip = (w[6] || "").includes("q") ? ' title="Read according to the Qere (marginal reading)"' : "";
      return `<button class="${cls}" data-i="${i}"${tip}>${esc(display)}${glossSpans(w)}</button>${mark}${after}`;
    }
    display = text;
    const para = (w[6] || "").includes("P");
    return `<button class="w" data-i="${i}">${esc(display)}${glossSpans(w)}</button>${para && settings.interlinear ? "" : " "}`;
  }

  function glossSpans(w) {
    if (!settings.interlinear) return "";
    const g = (w[2] || "").replace(/\//g, "").replace(/\s+/g, " ").trim();
    let s = `<span class="gl">${esc(g || "·")}</span>`;
    if (settings.translit && w[1]) s += `<span class="tl">${esc(w[1].replace(/\//g, ""))}</span>`;
    return s;
  }

  function englishFor(verse, section) {
    const pref = section === "ot" ? settings.otEng : section === "nt" ? settings.ntEng : settings.dcEng;
    const en = verse.en || {};
    if (en[pref]) return [pref, en[pref]];
    const k = Object.keys(en)[0];
    return k ? [k, en[k]] : null;
  }

  function verseHTML(v, section, book, ch) {
    const id = `v${v.v}`;
    const alt = v.er && v.er !== "title" ? `<span class="alt">Eng ${esc(v.er)}</span>` : v.er === "title" ? `<span class="alt">title</span>` : "";
    const num = `<a class="vnum" href="#/${book}/${ch}/${v.v}" aria-label="Verse ${v.v}">${v.v}${alt}</a>`;
    let orig;
    if (section === "dc") {
      orig = `<p class="orig grk" lang="grc">${num}${esc(v.lxx)}</p>`;
    } else {
      const lang = section === "ot" ? "heb" : "grk";
      const words = (v.w || []).map((w, i) => wordHTML(w, i, lang)).join("");
      orig = `<p class="orig ${lang}" lang="${lang === "heb" ? "he" : "grc"}" dir="${lang === "heb" ? "rtl" : "ltr"}">${num}${words}</p>`;
    }
    const sup = [];
    if (section === "ot" && settings.lxx && v.lxx) {
      sup.push(`<div class="lxx" lang="grc"><span class="tag">LXX${v.lr ? " " + esc(v.lr) : ""}</span>${esc(v.lxx)}</div>`);
    }
    if (settings.english) {
      const e = englishFor(v, section);
      if (e) sup.push(`<div class="eng"><span class="tag">${ENG_LABEL[e[0]] || e[0].toUpperCase()}</span>${esc(e[1])}</div>`);
    }
    return `<section class="verse" id="${id}" data-v="${v.v}">${orig}${sup.length ? `<div class="support">${sup.join("")}</div>` : ""}</section>`;
  }

  async function renderChapter() {
    const el = $("#chapter");
    const info = bookInfo(current.book);
    $("#placeLabel").textContent = `${info.name} ${current.ch}`;
    document.title = `${info.name} ${current.ch} · Ad Fontes`;
    try {
      chapter = await loadChapter(current.book, current.ch);
    } catch (e) {
      el.innerHTML = `<p class="error">This chapter could not be loaded. Check your connection, then reload the page.</p>`;
      return;
    }
    const section = info.section;
    const headLang = section === "ot" ? "heb" : "grk";
    const note = section === "dc"
      ? `<p class="source-note">Read from the Septuagint Greek (Swete), the form in which the Church received this book.</p>`
      : "";
    el.className = settings.interlinear ? "interlinear" : "";
    el.innerHTML =
      `<header class="chap-head ${headLang}">
         <h1 class="orig ${headLang}" lang="${headLang === "heb" ? "he" : "grc"}">${esc(headLang === "heb" ? hebMarks(info.orig) : info.orig)}</h1>
         <div class="eng"><span>${esc(info.name)}</span><span class="num">${current.ch}</span></div>
       </header>${note}` +
      chapter.verses.map((v) => verseHTML(v, section, current.book, current.ch)).join("");
    closeStudy();
    if (current.verse) {
      const t = document.getElementById("v" + current.verse);
      if (t) { t.classList.add("target"); t.scrollIntoView({ block: "start" }); }
    } else window.scrollTo(0, 0);
    // warm the cache for the next chapter
    const n = neighbor(1);
    loadChapter(n.book, n.ch).catch(() => {});
  }

  // ------------------------------------------------------------------ word study
  function closeStudy() {
    $("#study").hidden = true;
    $(".layout").classList.remove("studying");
    document.querySelectorAll(".w.sel").forEach((b) => b.classList.remove("sel"));
  }

  async function openStudy(btn) {
    const verseEl = btn.closest(".verse");
    const v = chapter.verses.find((x) => x.v === +verseEl.dataset.v);
    const w = v.w[+btn.dataset.i];
    const section = sectionOf(current.book);
    const lang = section === "ot" ? "heb" : "grk";
    document.querySelectorAll(".w.sel").forEach((b) => b.classList.remove("sel"));
    btn.classList.add("sel");
    const study = $("#study");
    study.hidden = false;
    $(".layout").classList.add("studying");

    const ref = `${bookInfo(current.book).name} ${current.ch}:${v.v}`;
    const text = lang === "heb" ? w[0].replace(/\//g, "") : w[0].replace(/[,.;·:!?]+$/, "");
    const gloss = (w[2] || "").replace(/\//g, "").replace(/\s+/g, " ").trim();
    let html = `<div class="st-sub">${esc(ref)}</div>
      <h2 class="st-word ${lang}" lang="${lang === "heb" ? "he" : "grc"}">${esc(lang === "heb" ? hebMarks(text) : text)}</h2>
      ${w[1] ? `<div class="st-sub">${esc(w[1].replace(/\//g, ""))}</div>` : ""}
      <div class="st-gloss">${esc(gloss || "—")}</div>`;

    let mainStrong = "";
    if (lang === "heb") {
      const segs = w[0].split("/");
      const strongs = (w[3] || "").split("/");
      const glosses = (w[2] || "").split("/");
      const code = w[4] || "";
      const parses = Morph.hebrew(code);
      const items = segs.map((s, i) => {
        const st = (strongs[i] || "").replace(/[{}+]/g, "");
        if ((strongs[i] || "").includes("{")) mainStrong = st;
        return `<li><span class="p-heb" lang="he">${esc(hebMarks(s))}</span>
          <span class="p-info">${esc((glosses[i] || "").trim())} ${st ? `<span class="strong">${esc(st)}</span>` : ""}
          <span class="p-parse">${esc(parses[i] || "")}</span></span></li>`;
      });
      if (!mainStrong) mainStrong = (strongs.find((s) => /H\d{4}/.test(s) && !/^H9\d{3}/.test(s)) || strongs[0] || "").replace(/[{}+]/g, "");
      html += `<div class="st-sec"><h3>${segs.length > 1 ? "Parts of the word" : "Grammar"}</h3><ul class="parts">${items.join("")}</ul></div>`;
      if (w[6] && w[6].includes("q")) html += `<p class="study-hint">This word follows the Qere, the reading the Masoretes noted in the margin; the consonants written in the text (Ketiv) differ.</p>`;
    } else {
      mainStrong = w[3] || "";
      html += `<div class="st-sec"><h3>Grammar</h3><ul class="parts"><li><span class="p-grk" lang="grc">${esc(text)}</span>
        <span class="p-info"><span class="strong">${esc(mainStrong)}</span><span class="p-parse">${esc(Morph.greek(w[4]).join("; "))}</span></span></li></ul></div>`;
    }
    html += `<div class="st-sec" id="lexSec"><h3>Lexicon</h3><p class="study-hint">Looking up ${esc(mainStrong)}…</p></div>`;
    $("#studyBody").innerHTML = html;
    study.scrollTop = 0;

    const entry = await lexEntry(mainStrong);
    const sec = $("#lexSec");
    if (!sec) return;
    if (!entry) { sec.innerHTML = `<h3>Lexicon</h3><p class="study-hint">No lexicon entry for ${esc(mainStrong || "this word")}.</p>`; return; }
    const [lemma, tl, , lgloss, meaning] = entry;
    sec.innerHTML = `<h3>Lexicon</h3>
      <div class="lex-head"><span class="lex-lemma ${lang}" lang="${lang === "heb" ? "he" : "grc"}">${esc(lang === "heb" ? hebMarks(lemma.replace(/^\//, "")) : lemma)}</span>
      <span class="st-sub">${esc(tl)}</span><span class="strong">${esc(mainStrong)}</span></div>
      <div class="st-gloss">${esc(lgloss)}</div>
      <div class="lex-def">${safeHtml(meaning)}</div>`;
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
  }

  function syncForm() {
    const f = $("#settingsForm");
    for (const el of f.elements) {
      if (!el.name) continue;
      if (el.type === "radio") el.checked = settings[el.name] === el.value;
      else if (el.type === "checkbox") el.checked = !!settings[el.name];
      else if (el.type === "range") el.value = settings[el.name];
    }
    f.elements.translit.disabled = !settings.interlinear;
  }

  // ------------------------------------------------------------------ about
  function renderAbout() {
    closeStudy();
    $("#placeLabel").textContent = "About";
    document.title = "About · Ad Fontes";
    $("#chapter").className = "";
    $("#chapter").innerHTML = `<article class="about">
      <h1>Ad Fontes</h1>
      <p>A Bible read in the languages it was written in. The Hebrew of the Old Testament and the Greek of the New are the text; the Septuagint and English sit beneath them as support. Select any Hebrew or Greek word to see its parts, its grammar and its dictionary entry.</p>
      <h2>Texts</h2>
      <dl>
        <dt>Hebrew Old Testament</dt>
        <dd>Westminster Leningrad Codex, with word glosses, Strong’s numbers and morphology from STEPBible’s Translators Amalgamated Hebrew OT (TAHOT), Tyndale House Cambridge, CC BY 4.0. Ketiv/Qere follows the Qere.</dd>
        <dt>Greek New Testament</dt>
        <dd>Textus Receptus, Scrivener 1894, verified word-for-word against Dr. Maurice Robinson’s public-domain edition. Accents, glosses and parsing from STEPBible’s TAGNT (CC BY 4.0).</dd>
        <dt>Septuagint</dt>
        <dd>H. B. Swete, <i>The Old Testament in Greek according to the Septuagint</i> (1887–1894), public domain, via jtauber/lxx-swete. Verses are aligned to the Hebrew using STEPBible’s versification tables (TVTMS), so Psalm numbering, Jeremiah’s order and similar differences are matched.</dd>
        <dt>English</dt>
        <dd>JPS 1917 (from Sefaria’s export where available), King James Version with Apocrypha, Young’s Literal Translation and Douay-Rheims — all public domain.</dd>
        <dt>Lexicons</dt>
        <dd>STEPBible Translators Brief lexicons of Extended Strong’s (TBESH, TBESG), CC BY 4.0, based on Brown-Driver-Briggs and Abbott-Smith.</dd>
      </dl>
      <h2>Reading</h2>
      <p>Verse numbers follow the Hebrew for the Old Testament. Where the English or the Septuagint numbers a verse differently, the other number is shown beside it. Use the arrow keys to move between chapters, and Escape to close a word study.</p>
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
    document.querySelectorAll("dialog [data-close]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));
    document.querySelectorAll("dialog").forEach((d) => d.addEventListener("click", (e) => { if (e.target === d) d.close(); }));

    $("#settingsBtn").addEventListener("click", () => { syncForm(); $("#settings").showModal(); $("#settingsBtn").setAttribute("aria-expanded", "true"); });
    $("#settings").addEventListener("close", () => $("#settingsBtn").setAttribute("aria-expanded", "false"));
    $("#settingsForm").addEventListener("input", (e) => {
      const el = e.target;
      if (!el.name) return;
      settings[el.name] = el.type === "checkbox" ? el.checked : el.type === "range" ? +el.value : el.value;
      store.set("settings", settings);
      applySettings();
      syncForm();
      if (el.type !== "range" && el.name !== "night" && !parseHash()?.about) renderChapter();
    });

    $("#chapter").addEventListener("click", (e) => {
      const btn = e.target.closest(".w");
      if (btn) openStudy(btn);
    });
    $("#studyClose").addEventListener("click", closeStudy);
    document.addEventListener("keydown", (e) => {
      if (e.target.closest("input, select, textarea, dialog")) return;
      if (e.key === "Escape") closeStudy();
      if (e.key === "ArrowLeft" && !e.metaKey && !e.altKey) { const n = neighbor(-1); go(n.book, n.ch); }
      if (e.key === "ArrowRight" && !e.metaKey && !e.altKey) { const n = neighbor(1); go(n.book, n.ch); }
    });
    window.addEventListener("hashchange", route);
  }

  async function init() {
    applySettings();
    bind();
    try {
      index = await fetchJSON(DATA + "index.json");
    } catch (e) {
      $("#chapter").innerHTML = `<p class="error">The Bible data could not be loaded. If you opened this file directly, serve the site folder over HTTP instead (for example: python3 -m http.server).</p>`;
      return;
    }
    route();
  }

  init();
})();
