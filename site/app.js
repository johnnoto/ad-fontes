/* Ad Fontes — the Bible in Hebrew, Greek, Latin and English, with every original word open to study. */
(function () {
  "use strict";

  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
  const DATA = "data/";

  // ------------------------------------------------------------------ settings
  const DEFAULTS = {
    view: "polyglot", marks: "full", translit: false, lxx: true, latin: true, english: true,
    tr: { ot: "adf", nt: "adf", dc: "adf" }, size: 1,
    lenses: { order: false, sup: true, you: true, aspect: true, cmd: true },
    color: "words",
    night: window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches,
  };
  const store = {
    get(k, d) { try { const v = localStorage.getItem("adfontes:" + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem("adfontes:" + k, JSON.stringify(v)); } catch (e) { /* storage unavailable */ } },
  };
  const saved = store.get("settings2", {});
  // v3: every English translation is linked; reset older saved translation choices to the new defaults once
  if (saved.trv !== 4) delete saved.tr;
  // Migrate the former deuterocanonical KJV default once; subsequent explicit choices are respected.
  if (saved.dcTrv !== 1 && saved.tr && saved.tr.dc === "kjv") saved.tr.dc = "adf";
  const settings = Object.assign({}, DEFAULTS, saved, {
    tr: Object.assign({}, DEFAULTS.tr, saved.tr || {}),
    lenses: Object.assign({}, DEFAULTS.lenses, saved.lenses || {}),
    trv: 4,
    dcTrv: 1,
  });
  const saveSettings = () => store.set("settings2", settings);
  if (saved.trv !== 4 || saved.dcTrv !== 1) saveSettings();

  // ------------------------------------------------------------------ state
  let index = null;
  let current = { book: "Gen", ch: 1, verse: null };
  let chapter = null;       // chapter data
  let english = {};         // verse -> string | {t:[], a:[]}
  let keepStudy = false;
  let selected = null;      // { v, i } of the word in study
  let studyCtx = null;
  let notes = { info: {}, threads: [] };   // per-word grammar notes for the English lenses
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
    if (kind === "usage") return fetchJSON(`${DATA}usage/${b[0]}/${b}.json`).catch(() => null);
    if (kind === "essay") return b[0] === "G" ? fetchJSON(`${DATA}essays/${b}.json`).catch(() => null) : null;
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
    if (h === "studies") return { studies: true };
    const sm = /^study\/(G\d{4})$/.exec(h);
    if (sm) return { study: sm[1] };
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
    if (r && r.studies) return renderStudies();
    if (r && r.study) return renderStudy(r.study);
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
  // set while a chapter the chosen translation hasn't reached yet is shown in another one
  let trFallback = null;
  function trChosen(section) {
    const list = trList(section);
    return list.find((t) => t[0] === settings.tr[section]) || list[0] || ["", "", 0];
  }
  const trInfo = (section) => (trFallback && trFallback.section === section ? trFallback.info : trChosen(section));

  // ------------------------------------------------------------------ English lenses
  // What English hides: computed from each word's grammar and from the word alignments.
  const LENSES = [
    ["order", "Original order", "English rearranged to follow the {lang} word by word."],
    ["sup", "Supplied words", "Faded words have no {lang} word behind them; the translators added them for English."],
    ["you", "Plural “you”", "Marked where the {lang} speaks to more than one person; English “you” cannot tell."],
    ["aspect", "Verb action", "Dotted: ongoing action (present, imperfect). Double: completed, with lasting effect (perfect)."],
    ["cmd", "Commands", "Bold: commands and wishes (imperatives; in Hebrew also “let…” forms)."],
  ];
  const lensesFor = (section) => LENSES.filter(([k]) => section !== "dc" && !(k === "aspect" && section === "ot"));
  const YOU = /^(you|your|yours|yourself|yourselves|ye|thee|thou|thy|thine)$/i;
  // small English words that come along with a prefixed or inflected word but are not the root itself
  const FUNCTION_WORD = /^(the|a|an|of|and|in|into|to|for|from|with|by|on|upon|at|as|like|that|this|now|then|so|but|or|nor|let|there|his|her|its|their|your|my|our|thy|thine|he|she|it|they|we|i|me|him|them|us|who|which|o)$/i;
  const THREAD_MAX = 8;

  function wordNote(w, section) {
    const m = w[4] || "";
    const n = {};
    if (section === "ot") {
      const segs = m.replace(/^[HA]/, "").split("/");
      const strongs = (w[3] || "").split("/");
      let ri = strongs.findIndex((x) => x.includes("{"));
      if (ri < 0) ri = strongs.findIndex((x) => /^H\d/.test(x) && !/^H9\d{3}/.test(x));
      const pos = ((segs[ri] || segs[0] || "")[0]) || "";
      n.content = "NVA".includes(pos) && pos !== "";
      if (/2[mfbc]p/.test(m)) n.ypl = 1;
      if (/(^|\/)V[a-zA-Z][vjh]/.test(m.replace(/^[HA]/, ""))) n.cmd = 1;
      if (/^H306[89]/.test(dStrong(w, "ot"))) n.divine = 1;
    } else {
      const parts = m.split("-");
      n.content = ["N", "V", "A"].includes(parts[0]) && m !== "N-PRI" || parts[0] === "N";
      if (/-2P$|^P-2.P|^S-2P|^F-2.P/.test(m)) n.ypl = 1;
      if (parts[0] === "V" && parts[1]) {
        const t = parts[1].replace(/^\d/, "");
        if ("PI".includes(t[0])) n.asp = "on";
        else if ("RL".includes(t[0])) n.asp = "pf";
        if (t[2] === "M") n.cmd = 1;
      }
    }
    return n;
  }

  function annotate(section) {
    const info = {};
    const counts = new Map(), first = new Map(), sample = new Map();
    for (const v of chapter.verses) {
      (v.w || []).forEach((w, i) => {
        const n = wordNote(w, section);
        n.root = rootStrong(w, section);
        info[v.v + ":" + i] = n;
        if (n.content && n.root && !/^(H3605|G3956|G3588)$/.test(n.root)) {
          counts.set(n.root, (counts.get(n.root) || 0) + 1);
          if (!first.has(n.root)) { first.set(n.root, first.size); sample.set(n.root, { w, v: v.v, i }); }
        }
      });
    }
    const repeated = [...counts.entries()].filter(([, c]) => c > 1)
      .sort((a, b) => b[1] - a[1] || first.get(a[0]) - first.get(b[0])).slice(0, THREAD_MAX)
      .sort((a, b) => first.get(a[0]) - first.get(b[0]));
    const threads = repeated.map(([root, count], k) => {
      const { w } = sample.get(root);
      let form = cleanForm(w, section === "ot"), eng = glossOf(w);
      if (section === "ot") {   // show the root morpheme and its own gloss, without prefixes or suffixes
        const strongs = (w[3] || "").split("/");
        let ri = strongs.findIndex((x) => x.includes("{"));
        if (ri < 0) ri = 0;
        form = hebMarks((w[0].split("/")[ri] || w[0]).replace(/[\u0591-\u05AF\u05BD]/g, ""));
        eng = ((w[2] || "").split("/")[ri] || eng).replace(/[<>\[\]]/g, "").trim();
      }
      return { root, count, k, form, eng: eng.replace(/[,.;:]+$/, "") };
    });
    const byRoot = new Map(threads.map((t) => [t.root, t.k]));
    for (const n of Object.values(info)) if (byRoot.has(n.root)) n.th = byRoot.get(n.root);
    return { info, threads };
  }

  function lensClasses() {
    const l = Object.entries(settings.lenses).filter(([k, on]) => on && k !== "roots").map(([k]) => "lens-" + k);
    if (settings.color === "roots") l.push("lens-roots");
    l.push("color-" + settings.color);
    return l.join(" ");
  }
  const COLORS = 10;
  const firstLink = (a) => (a === -1 || a == null ? -1 : Array.isArray(a) ? a[0] : a);
  // A phrase linked to several original words takes the color of its main word, not of an article
  // or the Hebrew object marker in front of it ("the land" = τῆς γῆς is colored like γῆς).
  const WEAK = /(^|\{)(G3588|H0853)\b/;
  function headLink(vnum, idx) {
    if (idx.length < 2 || !chapter) return idx[0];
    const v = chapter.verses.find((x) => x.v === +vnum);
    if (!v) return idx[0];
    const strongOf = (i) => (v.w ? v.w[i] && v.w[i][3] : v.lt && v.lt[i] && v.lt[i][2]) || "";
    return idx.find((i) => !WEAK.test(strongOf(i))) ?? idx[0];
  }
  const linksOf = (a) => (a === -1 || a == null ? "" : Array.isArray(a) ? a.join(" ") : String(a));
  const kCls = (i) => (settings.color === "words" && i != null && i >= 0 ? ` k${i % COLORS}` : "");
  const COLOR_MODES = [["words", "Each word", "Every Hebrew or Greek word has its own color; its English, Septuagint and Latin words share it."],
    ["roots", "Repeated roots", "Words from the same root share a color through the chapter, showing repetition the translation can hide."],
    ["off", "None", "No colors."]];

  function lensBarHTML(section) {
    // "Supplied words" needs a hand-made alignment; statistical links can't tell supplied words from missed ones
    const list = lensesFor(section).filter(([k]) => k !== "sup" || trInfo(section)[2] === 2);
    if (section === "dc") return `<div class="lensbar"><div class="lens-row"><span class="lens-label">Colors</span>${COLOR_MODES.filter(([k]) => k !== "roots").map(([k, label, help]) =>
      `<button class="lens" data-color="${k}" aria-pressed="${settings.color === k}" title="${esc(help)}">${label}</button>`).join("")}</div></div>`;
    const lang = section === "ot" ? "Hebrew" : "Greek";
    const colorChips = COLOR_MODES.map(([k, label, help]) =>
      `<button class="lens" data-color="${k}" aria-pressed="${settings.color === k}" title="${esc(help)}">${label}</button>`).join("");
    const chips = list.map(([k, label, help]) =>
      `<button class="lens" data-lens="${k}" aria-pressed="${!!settings.lenses[k]}" title="${esc(help.replace("{lang}", lang))}">${label}</button>`).join("");
    const legend = list.filter(([k]) => settings.lenses[k]).map(([k, label, help]) =>
      `<li><span class="lg-key lg-${k}">${{ order: "1 2 3", sup: "is", roots: "", you: "you", aspect: "", cmd: "Go" }[k]}</span>${esc(help.replace("{lang}", lang))}</li>`).join("");
    const threads = settings.color === "roots" && notes.threads.length
      ? `<div class="threads"><span class="th-label">Repeated in this chapter</span>${notes.threads.map((t) =>
          `<button class="thread th${t.k}" data-thread="${t.k}" title="Show only this word"><span class="${section === "ot" ? "heb" : "grk"}">${esc(t.form)}</span> ${esc(t.eng)} <span class="th-n">${t.count}</span></button>`).join("")}</div>`
      : "";
    const colorHelp = (COLOR_MODES.find(([k]) => k === settings.color) || [])[2] || "";
    return `<div class="lensbar"><div class="lens-row"><span class="lens-label">Colors</span>${colorChips}<span class="lens-help">${esc(colorHelp)}</span></div>
      <div class="lens-row"><span class="lens-label">English lenses</span>${chips}</div>
      ${legend ? `<ul class="legend">${legend}</ul>` : ""}${threads}</div>`;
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
    return `<button class="w${q ? " qere" : ""}${wordCls(i)}" data-i="${i}" data-s="${rootStrong(w, "ot")}">${esc(display)}${glossHTML(w)}</button>${mark}${after}`;
  }
  function grkWordHTML(w, i) {
    return `<button class="w${wordCls(i)}" data-i="${i}" data-s="${rootStrong(w, "nt")}">${esc(w[0])}${glossHTML(w)}</button> `;
  }
  let renderingVerse = 0;
  function wordCls(i) {
    const n = notes.info[renderingVerse + ":" + i];
    return (n && n.th != null ? ` th${n.th}` : "") + kCls(i);
  }
  function glossHTML(w) {
    if (settings.view !== "interlinear") return "";
    const g = (w[2] || "").replace(/\//g, "").replace(/\s+/g, " ").trim();
    let s = `<span class="gl">${esc(g || "·")}</span>`;
    if (settings.translit && w[1]) s += `<span class="tl">${esc(w[1].replace(/\//g, ""))}</span>`;
    return s;
  }

  function tokenNotes(vnum, a, word) {
    const idx = a === -1 || a == null ? [] : Array.isArray(a) ? a : [a];
    const cls = [], tips = [];
    let th = null;
    for (const i of idx) {
      const n = notes.info[vnum + ":" + i];
      if (!n) continue;
      if (n.th != null && th == null) th = n.th;
      if (n.ypl && YOU.test(word)) { cls.push("ypl"); tips.push("“you” is plural in the original"); }
      if (n.asp === "on") { cls.push("asp-on"); tips.push("ongoing action"); }
      if (n.asp === "pf") { cls.push("asp-pf"); tips.push("completed, with lasting effect"); }
      if (n.cmd) { cls.push("cmd"); tips.push("a command or wish"); }
      if (n.divine && /^(LORD|GOD|Jehovah|Yahweh)$/i.test(word)) { cls.push("divine"); tips.push("the divine name, יהוה"); }
    }
    if (th != null && !FUNCTION_WORD.test(word.replace(/[^\w’'-]/g, ""))) cls.push("th" + th);
    if (idx.length) cls.push(kCls(headLink(vnum, idx)).trim());
    return { cls: [...new Set(cls)].join(" "), tip: [...new Set(tips)].join("; ") };
  }

  function englishHTML(vnum) {
    const e = english[vnum];
    const body = englishBody(vnum, e);
    return e && e.n && e.n.length
      ? `${body}<details class="tnotes"><summary>${e.n.length === 1 ? "Translator’s note" : `${e.n.length} translator’s notes`}</summary>${e.n.map((p) => `<p>${esc(p)}</p>`).join("")}</details>`
      : body;
  }
  function englishBody(vnum, e) {
    if (!e) return "";
    if (typeof e === "string") return esc(e);
    // hand-aligned translations mark unlinked words as supplied; statistical ones only leave them unlinked
    const handLinked = trInfo(sectionOf(current.book))[2] === 2;
    const verse = chapter.verses.find((x) => x.v === +vnum);
    // Original order: each original word followed by the English that translates it
    if (settings.lenses.order && verse && verse.w) {
      const per = verse.w.map(() => []);
      e.t.forEach((tok, k) => {
        const a = e.a[k];
        for (const i of (a === -1 || a == null ? [] : Array.isArray(a) ? a : [a])) if (per[i]) per[i].push(k);
      });
      return `<span class="mirror">${verse.w.map((w, i) => {
        if (!per[i].length) return `<span class="tok unit gloss-only${kCls(i)}" data-a="${i}" title="Not translated by a separate English word">${esc(glossOf(w) || "·")}</span>`;
        const ks = per[i].filter((k, j, arr) => arr.indexOf(k) === j);
        const text = ks.map((k) => e.t[k].trim().replace(/^[“‘"(]+|[,.;:!?”’")]+$/g, "")).filter(Boolean).join(" ");
        const { cls, tip } = tokenNotes(vnum, i, text.split(" ").find((x) => YOU.test(x)) || text);
        return `<span class="tok unit ${cls}" data-a="${i}"${tip ? ` title="${esc(tip)}"` : ""}>${esc(text)}</span>`;
      }).join(" ")}</span>`;
    }
    return e.t.map((tok, k) => {
      const a = e.a[k];
      const sp = /\s$/.test(tok) ? " " : "";
      const word = tok.replace(/\s+$/, "");
      const links = a === -1 || a == null ? "" : Array.isArray(a) ? a.join(" ") : String(a);
      if (!links) return /[A-Za-z]/.test(word) && handLinked ? `<span class="sup" title="Supplied in English; no word in the original">${esc(word)}</span>${sp}` : `${esc(word)}${sp}`;
      const { cls, tip } = tokenNotes(vnum, a, word);
      return `<span class="tok ${cls}" data-a="${links}"${tip ? ` title="${esc(tip)}"` : ""}>${esc(word)}</span>${sp}`;
    }).join("");
  }

  // Septuagint and Vulgate tokens, linked to the original words (statistical alignment)
  function xHTML(tokens, kind, vnum) {
    if (!tokens) return "";
    return tokens.map((t) => {
      const [text, a, meta] = t;
      const l = linksOf(a);
      const m = meta ? (kind === "lat" ? ` data-lem="${esc(meta)}"` : ` data-st="${esc(meta)}"`) : "";
      return `<span class="x${kCls(Array.isArray(a) && vnum != null ? headLink(vnum, a) : firstLink(a))}"${l ? ` data-a="${l}"` : ""}${m}>${esc(text)}</span>`;
    }).join(" ");
  }
  const lxxHTML = (v) => xHTML(v.lt, "lxx", v.v);
  const latHTML = (v) => xHTML(v.lat, "lat", v.v);

  function vnumHTML(v) {
    const alt = v.er && v.er !== "title" ? `<span class="alt">Eng ${esc(v.er)}</span>` : "";
    return `<a class="vnum" href="#/${current.book}/${current.ch}/${v.v}" aria-label="Verse ${v.v}">${v.v}${alt}</a>`;
  }

  function originalHTML(v, section) {
    renderingVerse = v.v;
    if (section === "dc") {
      const words = (v.lt || []).map(([t, , st], i) => `<button class="w${kCls(i)}" data-i="${i}"${st ? ` data-st="${st}" data-s="${baseStrong(st)}"` : ""}>${esc(t)}</button>`).join(" ");
      return `<p class="orig grk" lang="grc">${vnumHTML(v)}${words}</p>`;
    }
    const heb = section === "ot";
    const words = (v.w || []).map((w, i) => (heb ? hebWordHTML(w, i) : grkWordHTML(w, i))).join("");
    return `<p class="orig ${heb ? "heb" : "grk"}" lang="${heb ? "he" : "grc"}" dir="${heb ? "rtl" : "ltr"}">${vnumHTML(v)}${words}</p>`;
  }

  // columns shown in polyglot, in order
  function columns(section) {
    const cols = [["orig", section === "ot" ? "Hebrew" : section === "nt" ? "Greek" : "Greek (Septuagint)"]];
    if (settings.english) cols.push(["eng", `English (${trInfo(section)[1]})${settings.lenses.order && section !== "dc" && trInfo(section)[2] ? ", in the original’s order" : ""}`]);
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
        if (k === "lxx") return `<div class="cell c-lxx" lang="grc">${v.lt ? (v.lr ? `<span class="lr">${esc(v.lr)}</span> ` : "") + lxxHTML(v) : none}</div>`;
        return `<div class="cell c-lat" lang="la">${v.lat ? latHTML(v) : none}</div>`;
      });
      return `<section class="verse row" id="${id}" data-v="${v.v}">${cells.join("")}</section>`;
    }
    const sup = [];
    if (settings.english && english[v.v]) sup.push(`<div class="eng" lang="en"><span class="tag">${esc(trInfo(section)[1])}</span>${englishHTML(v.v)}</div>`);
    if (section === "ot" && settings.lxx && v.lt) sup.push(`<div class="lxx" lang="grc"><span class="tag">LXX${v.lr ? " " + esc(v.lr) : ""}</span>${lxxHTML(v)}</div>`);
    if (settings.latin && v.lat) sup.push(`<div class="la" lang="la"><span class="tag">Vulgate</span>${latHTML(v)}</div>`);
    return `<section class="verse" id="${id}" data-v="${v.v}">${originalHTML(v, section)}${sup.length ? `<div class="support">${sup.join("")}</div>` : ""}</section>`;
  }

  async function renderChapter() {
    const el = $("#chapter");
    const info = bookInfo(current.book);
    const section = info.section;
    $("#placeLabel").textContent = `${info.name} ${current.ch}`;
    document.title = `${info.name} ${current.ch} · Ad Fontes`;
    trFallback = null;
    const tr = trChosen(section);
    const preferredFallback = section === "dc" ? "cpdv" : "bsb";
    const fallbackTr = trList(section).find((t) => t[0] !== tr[0] && t[0] === preferredFallback) || trList(section).find((t) => t[0] !== tr[0]);
    const enFor = (t) => fetchJSON(`${DATA}en/${t[0]}/${current.book}/${current.ch}.json`);
    try {
      const [ch, en] = await Promise.all([
        fetchJSON(`${DATA}${current.book}/${current.ch}.json`),
        tr[0] ? enFor(tr).catch(() => fallbackTr ? enFor(fallbackTr).then((d) => {
          trFallback = { section, info: [fallbackTr[0], `${fallbackTr[1]}; ${tr[1]} not yet made for this chapter`, fallbackTr[2]] };
          return d;
        }) : {}).catch(() => ({})) : Promise.resolve({}),
      ]);
      chapter = ch;
      english = en;
    } catch (e) {
      el.innerHTML = `<p class="error">This chapter could not be loaded. Check your connection, then reload the page.</p>`;
      return;
    }
    notes = section === "dc" ? { info: {}, threads: [] } : annotate(section);
    const headLang = section === "ot" ? "heb" : "grk";
    const note = section === "dc" ? `<p class="source-note">Read from the Septuagint Greek (Swete), the form in which the Church received this book.</p>` : "";
    const cols = columns(section);
    const poly = settings.view === "polyglot";
    el.className = `view-${settings.view} sec-${section} ${lensClasses()}` + (poly ? ` cols-${cols.length}` : "");
    el.style.setProperty("--cols", cols.map(([k]) => ({ orig: section === "ot" ? "1.35fr" : "1.25fr", eng: "1.1fr", lxx: "1fr", lat: ".95fr" }[k])).join(" "));
    el.innerHTML =
      `<header class="chap-head ${headLang}">
         <h1 class="orig ${headLang}" lang="${headLang === "heb" ? "he" : "grc"}">${esc(headLang === "heb" ? hebMarks(info.orig) : info.orig)}</h1>
         <div class="eng"><span>${esc(info.name)}</span><span class="num">${current.ch}</span></div>
       </header>${note}${lensBarHTML(section)}` +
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

  function lightIndex(verse, i) {
    const b = $(`.w[data-i="${i}"]`, verse);
    if (b) b.classList.add("lit");
    $$(`.tok[data-a~="${i}"], .x[data-a~="${i}"]`, verse).forEach((t) => t.classList.add("lit"));
  }
  function lightWord(btn) {
    clearLit();
    lightIndex(btn.closest(".verse"), btn.dataset.i);
  }
  function lightToken(tok) {
    clearLit();
    tok.classList.add("lit");
    for (const i of tok.dataset.a.split(" ")) lightIndex(tok.closest(".verse"), i);
  }

  function wordData(btn) {
    const v = chapter.verses.find((x) => x.v === +btn.closest(".verse").dataset.v);
    return { v, w: v.w[+btn.dataset.i], i: +btn.dataset.i };
  }
  const parsingOf = (w, section) => (section === "ot" ? Morph.hebrew(w[4] || "").join(" + ") : Morph.greek(w[4]).join("; "));
  const cleanForm = (w, heb) => (heb ? hebMarks(w[0].replace(/\//g, "")) : w[0].replace(/[,.;·:!?]+$/, ""));
  const glossOf = (w) => (w[2] || "").replace(/\//g, "").replace(/\s+/g, " ").trim().replace(/[,.;:·]+$/, "");

  function showBar(btn) {
    if (isTouch() || sectionOf(current.book) === "dc") return;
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
    const out = toks.map((t) => t.trim().replace(/^[“‘"(]+|[,.;:!?”’")]+$/g, "")).filter(Boolean);
    while (out.length > 1 && /^(and|or|of|the|a|an|to|but)$/i.test(out[out.length - 1])) out.pop();
    while (out.length > 1 && /^(and|or|but|then|now)$/i.test(out[0])) out.shift();
    return out.join(" ");
  }

  function openStudy(btn, tab) {
    if (sectionOf(current.book) === "dc") {
      $$(".w.sel").forEach((b) => b.classList.remove("sel"));
      btn.classList.add("sel");
      return btn.dataset.st ? openLemma(btn.dataset.st) : openPanel(`<div class="st-sub">${esc(bookInfo(current.book).name)} ${current.ch}</div>
        <h2 class="st-word grk" lang="grc">${esc(btn.textContent)}</h2><p class="study-hint">This form of the word could not be matched to a dictionary entry.</p>`);
    }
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
    studyCtx = { kind: "word", st, ds: dStrong(w, section), w, heb, v, i, section };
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

  async function latinEntry(lem) {
    if (!lem) return null;
    const d = await fetchJSON(`${DATA}latin/${lem.slice(0, 2) || "_"}.json`).catch(() => ({}));
    const e = d[lem];
    return e ? Object.assign({}, e, { g: (e.g || "").replace(/;\s*(plur|sing|gen|abl|acc|dat)\b.*$/i, "") }) : null;
  }
  const linkedTo = (tokens, i) => (tokens || []).filter((t) => t[1] === i || (Array.isArray(t[1]) && t[1].includes(i)));
  const stripP = (s) => s.replace(/^[“‘"(\[]+|[,.;:!?·”’")\]]+$/g, "");

  async function openLatin(lem, form) {
    const e = await latinEntry(lem);
    $$(".w.sel, .w.same").forEach((b) => b.classList.remove("sel", "same"));
    selected = null;
    studyCtx = null;
    openPanel(`<div class="st-sub">Latin (Vulgate)</div>
      <h2 class="st-word lat" lang="la">${esc(stripP(form || lem))}</h2>
      <div class="st-line"><span class="st-tl">dictionary form: ${esc(lem)}</span></div>
      ${e ? `<div class="st-gloss">${esc(e.g || "")}</div><details class="dict" open><summary>Lewis &amp; Short</summary><div class="dict-body">${e.h}</div>
        <p class="src-note">Lewis and Short, <i>A Latin Dictionary</i> (1879), via the Perseus Digital Library.</p></details>`
        : `<p class="study-hint">No Lewis &amp; Short entry was found for “${esc(lem)}”.</p>`}`);
  }

  // The four witnesses: the word in the original, the Septuagint, the Vulgate and English, with their meanings
  async function witnessesHTML(ctx) {
    const { v, i, w, heb } = ctx;
    const [c, brief] = await Promise.all([lookup("conc", ctx.st), lookup("lex", ctx.ds)]);
    const eq = (c && c.eq) || {};
    const senses = new Map();
    const addSense = (txt, src) => {
      for (let part of String(txt || "").split(/[;,]| or /)) {
        part = part.replace(/\(.*?\)|\[.*?\]|<[^>]*>/g, "").replace(/^\s*(to|a|an|the|of|be)\s+/i, "").replace(/\s+(and|or|of|the|to)$/i, "").trim().toLowerCase();
        if (part.length < 2 || part.length > 28 || /^(gen|plur|sing|etc|cf|i\.e)\b/.test(part)) continue;
        if (!senses.has(part)) senses.set(part, new Set());
        senses.get(part).add(src);
      }
    };
    const usualList = (items, fmt) => items && items.length ? `<div class="wt-usual">Across the Bible: ${items.slice(0, 3).map(fmt).join(", ")}</div>` : "";
    const rows = [];

    // 1. the original
    const lemma = brief ? brief[0].replace(/^\//, "") : "";
    const origGloss = brief ? brief[3] : glossOf(w);
    addSense(origGloss, heb ? "H" : "G");
    rows.push(["orig", heb ? "Hebrew" : "Greek", `<span class="${heb ? "heb" : "grk"}" lang="${heb ? "he" : "grc"}">${esc(cleanForm(w, heb))}</span>`,
      `${lemma ? `<span class="${heb ? "heb" : "grk"}">${esc(heb ? hebMarks(lemma) : lemma)}</span> ` : ""}${esc(origGloss || "")}`, ""]);

    // 2. Septuagint (OT) or the Hebrew behind the Greek (NT)
    if (heb) {
      const toks = linkedTo(v.lt, i);
      let meaning = "";
      for (const t of toks) {
        if (!t[2]) continue;
        const b = await lookup("lex", t[2]);
        if (b) { meaning = `<span class="grk">${esc(b[0])}</span> ${esc(b[3])}`; addSense(b[3], "G"); break; }
      }
      (eq.lxx || []).slice(0, 2).forEach((x) => addSense(x[3], "G"));
      rows.push(["lxx", "Septuagint", toks.length ? `<span class="grk" lang="grc">${esc(toks.map((t) => stripP(t[0])).join(" "))}</span>` : '<span class="none">not translated here</span>',
        meaning, usualList(eq.lxx, (x) => `<span class="grk">${esc(x[0])}</span> ${x[2]}×`)]);
    } else if (eq.heb && eq.heb.length) {
      const top = eq.heb[0];
      eq.heb.slice(0, 2).forEach((x) => addSense(x[3], "H"));
      rows.push(["heb", "Hebrew behind it", `<button class="as-link heb" data-strong="${esc(top[1])}" lang="he">${esc(hebMarks(top[0]))}</button>`,
        esc(top[3] || ""), usualList(eq.heb, (x) => `<span class="heb">${esc(hebMarks(x[0]))}</span> ${x[2]}×`) + '<div class="wt-usual">The Hebrew words this Greek word translates in the Septuagint.</div>']);
    }

    // 3. Vulgate
    const lt = linkedTo(v.lat, i);
    const lem = (lt.find((t) => t[2]) || [])[2];
    const le = await latinEntry(lem);
    if (le) addSense(le.g, "L");
    (eq.lat || []).slice(0, 2).forEach((x) => addSense(x[3], "L"));
    rows.push(["lat", "Vulgate", lt.length ? `<button class="as-link lat" data-lem="${esc(lem || "")}" lang="la">${esc(lt.map((t) => stripP(t[0])).join(" "))}</button>` : '<span class="none">not translated here</span>',
      lem ? `<i>${esc(lem)}</i> ${esc(le ? le.g : "")}` : "", usualList(eq.lat, (x) => `<i>${esc(x[0])}</i> ${x[2]}×`)]);

    // 4. English
    const engHere = englishFor(v.v, i);
    addSense(engHere, "E");
    ((c && c.r) || []).slice(0, 4).forEach(([e]) => addSense(e, "E"));
    rows.push(["eng", "English", engHere ? `<span class="eng-w">${esc(engHere)}</span>` : '<span class="none">not translated separately</span>', "",
      usualList(c && c.r, ([e, n]) => `${esc(e)} ${n}×`)]);

    const SRC = { H: "Hebrew", G: "Greek", L: "Latin", E: "English" };
    const chips = [...senses.entries()].sort((a, b) => b[1].size - a[1].size).slice(0, 14).map(([t, srcs]) =>
      `<span class="sense-chip" title="From the ${[...srcs].map((x) => SRC[x]).join(", ")}">${esc(t)}<span class="src-dots">${[...srcs].map((x) => `<i class="d-${x}"></i>`).join("")}</span></span>`).join("");
    const kc = kCls(i).trim();
    return `<div class="witnesses ${kc}">${rows.map(([k, label, here, meaning, usual]) =>
      `<div class="wt-row wt-${k}"><div class="wt-lang">${label}</div><div class="wt-body"><div class="wt-here">${here}</div>${meaning ? `<div class="wt-mean">${meaning}</div>` : ""}${usual}</div></div>`).join("")}</div>
      ${chips ? `<h3>Combined sense</h3><div class="senses">${chips}</div><p class="src-note">Meanings gathered from the Hebrew and Greek lexicons, Lewis &amp; Short, and how the word is translated; dots show which languages give each one, and the most widely shared come first.</p>` : ""}`;
  }

  async function wordTab(ctx) {
    const { w, heb } = ctx;
    let html = await witnessesHTML(ctx);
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
      html += `<h3>Brief definition</h3><div class="lex-head"><span class="lex-lemma ${heb ? "heb" : "grk"}" lang="${heb ? "he" : "grc"}">${esc(heb ? hebMarks(lem.replace(/^\//, "")) : lem)}</span>
        <span class="st-tl">${esc(tl)}</span></div><div class="st-gloss">${esc(lgloss)}</div>
        <div class="lex-def">${cleanLex(meaning)}</div>
        <p class="src-note">STEPBible brief lexicon, abridged from ${heb ? "Brown-Driver-Briggs" : "Abbott-Smith"}.</p>`;
    }
    const es = await essayFor(ctx);
    if (es) html += `<section class="essay-lead"><h3>The word in depth</h3><div class="essay">${es.rec.lead}</div>
        <p class="more"><button class="linkish" data-tab-go="dict">Read the full study of ${esc(es.rec.l)}</button></p></section>`;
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

  // ---------------------------------------------------------------- the word through the ages (800 BC – AD 200)
  let authorsP = null;
  const authors = () => (authorsP = authorsP || fetchJSON(`${DATA}authors.json`).catch(() => ({ grc: {}, la: {} })));
  const AGES = {
    grc: [["A", "Archaic", "800–480 BC"], ["C", "Classical", "480–323 BC"], ["H", "Hellenistic", "323–31 BC"], ["R", "Roman", "31 BC–AD 200"], ["L", "Later", "after AD 200"]],
    la: [["O", "Old Latin", "to 100 BC"], ["C", "Classical", "100 BC–AD 14"], ["R", "Early Empire", "AD 14–200"], ["L", "Later", "after AD 200"]],
    he: [["B", "Bible", ""], ["T", "Early Targums", "1st–3rd c. AD"], ["M", "Mishnah and early sages", "to c. AD 250"], ["L", "Later rabbinic", "Talmuds, midrash"]],
  };
  function century(y) {
    if (y == null) return "";
    if (y <= 0) { const c = Math.floor((-y - 1) / 100) + 1; return `${ordinal(c)} c. BC`; }
    const c = Math.floor((y - 1) / 100) + 1; return `${ordinal(c)} c. AD`;
  }
  const ordinal = (n) => n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th");

  async function agesHTML(chr, lang, title, src) {
    if (!chr || (!chr.s || !chr.s.length) && !chr.n) return "";
    const names = lang === "he" ? {} : (await authors())[lang] || {};
    const shortName = (a) => {
      const n = names[a[0]];
      if (!n) return a[0];
      return n[0].replace(/\s*\(.*\)$/, "").replace(/^(Homer|Gospel of \w+|Letter of \w+)\b.*$/, "$1").split(",")[0].trim();
    };
    const whoList = (list) => {
      if (lang === "he") return list.slice(0, 6).map((a) => `<span class="age-au" title="${esc(a[2] || "")}">${esc(a[0])}</span>`).join(", ");
      const seen = new Set();
      const out = [];
      for (const a of list) {
        const nm = shortName(a);
        if (seen.has(nm)) continue;
        seen.add(nm);
        const n = names[a[0]];
        out.push(`<span class="age-au" title="${esc(n ? `${n[0]}, ${century(a[1])}` : a[0])}">${esc(nm)}</span>`);
        if (out.length >= 6) break;
      }
      return out.join(", ");
    };
    const periods = AGES[lang];
    const total = Object.values(chr.p || {}).reduce((x, y) => x + y, 0);
    const bar = total ? `<div class="ages-bar" role="img" aria-label="Citations by period">${periods.map(([k, name, span]) => {
      const n = (chr.p || {})[k] || 0;
      return `<span class="ab p-${k}${n ? "" : " empty"}" style="flex-grow:${n ? Math.max(1, n) : 0.0001}" title="${esc(`${name}${span ? ` (${span})` : ""}: ${n} citation${n === 1 ? "" : "s"}`)}">${n && n / total > 0.08 ? `${esc(name)} <b>${n}</b>` : ""}</span>`;
    }).join("")}</div>
      <p class="ages-key">${periods.map(([k, name, span]) => `<span class="ak p-${k}">${esc(name)}${span ? ` <span>${esc(span)}</span>` : ""}</span>`).join("")}</p>` : "";
    const first = chr.f ? (lang === "he"
      ? `<p class="ages-first">Earliest source cited: <b>${esc(chr.f[0])}</b>${chr.f[1] && chr.f[0] !== chr.f[1] ? ` (${esc(chr.f[1])})` : ""}</p>`
      : `<p class="ages-first">First attested: <b>${esc(chr.f[1])}</b>, ${century(chr.f[2])}</p>`) : "";
    const row = (s) => `<li class="${s.late ? "late" : ""}"><span class="age-chip p-${periodOf(s.y, lang)}${s.y == null ? " none" : ""}">${s.y == null ? "" : lang === "he" ? esc(heStratum(s.y)) : century(s.y)}</span>
      <span class="age-n">${esc(s.n || "")}</span> <span class="age-g">${esc(s.g)}</span>
      ${s.a && s.a.length ? `<span class="age-a">${whoList(s.a)}</span>` : ""}</li>`;
    const glossed = (chr.s || []).filter((s) => s.g);
    const early = glossed.filter((s) => !s.late);
    const late = glossed.filter((s) => s.late);
    const head = early.slice(0, 14);
    const more = early.slice(14);
    return `<section class="ages lang-${lang}">
      <h3 class="ages-title">${title}</h3>
      ${chr.g ? `<p class="ages-gloss">${esc(chr.g)}</p>` : ""}
      ${first}${bar}
      ${head.length ? `<ol class="ages-senses">${head.map(row).join("")}</ol>` : ""}
      ${more.length ? `<details class="ages-more"><summary>${more.length} more sense${more.length === 1 ? "" : "s"} before AD ${lang === "he" ? 250 : 200}</summary><ol class="ages-senses">${more.map(row).join("")}</ol></details>` : ""}
      ${late.length ? `<details class="ages-more"><summary>${late.length} later sense${late.length === 1 ? "" : "s"} (after AD ${lang === "he" ? 250 : 200})</summary><ol class="ages-senses">${late.map(row).join("")}</ol></details>` : ""}
      <p class="src-note">${src}</p>
    </section>`;
  }
  function periodOf(y, lang) {
    if (y == null) return "x";
    if (lang === "he") return y <= -100 ? "B" : y <= 150 ? "T" : y <= 250 ? "M" : "L";
    const p = AGES[lang];
    const bounds = lang === "grc" ? [-480, -323, -31, 200] : [-100, 14, 200];
    for (let i = 0; i < bounds.length; i++) if (y <= bounds[i]) return p[i][0];
    return "L";
  }
  const heStratum = (y) => (y <= -100 ? "Bible" : y <= 150 ? "Targum" : y <= 250 ? "Tannaim" : y <= 450 ? "Yerushalmi" : "later");
  const bdbGloss = (d) => {
    const m = [...((d.bdb || [])[0] || "").matchAll(/<b>([^<]{2,80})<\/b>/g)].map((x) => x[1].trim()).filter(Boolean);
    return [...new Set(m)].slice(0, 5).join("; ");
  };

  // ---------------------------------------------------------------- the word in the authors' own words
  let worksP = null;
  const usageWorks = () => (worksP = worksP || fetchJSON(`${DATA}usage/works.json`).catch(() => ({ works: {}, canon: [] })));
  const scaife = (urn, p) => `https://scaife.perseus.org/reader/${urn}:${encodeURIComponent(p)}/`;
  function quoteHTML(text, full = false) {
    const words = text.split(" ");
    const at = Math.max(0, words.findIndex((w) => w.startsWith("*")));
    const lo = full ? 0 : Math.max(0, at - 13), hi = full ? words.length : Math.min(words.length, at + 14);
    const part = words.slice(lo, hi).map((w, i) => (lo + i === at ? `<b>${esc(w.slice(1))}</b>` : esc(w))).join(" ")
      .replace(/ ([,.;·:!?])/g, "$1");
    return `${lo > 0 ? "… " : ""}${part}${hi < words.length ? " …" : ""}`;
  }
  // Translation files contain plain text with paired ** markers for the English equivalent.
  // Escape every segment before adding markup; no HTML from the dataset is trusted.
  function usageEnglishHTML(value) {
    if (typeof value !== "string") return "";
    const parts = value.split("**");
    if (parts.length < 3 || parts.length % 2 !== 1) return "";
    return parts.map((part, i) => i % 2 ? "<strong>" + esc(part) + "</strong>" : esc(part)).join("");
  }
  async function usageHTML(u) {
    if (!u || !u.a || !u.a.length) return "";
    const meta = await usageWorks();
    const canon = meta.canon || [];
    const mid = (r) => (r[2] + r[3]) / 2;
    const pre = u.a.filter((r) => mid(r) <= 200);
    if (!pre.length) return "";
    const max = Math.max(...pre.map((r) => r[5]), 0.01);
    const voice = (r) => `<li class="${canon.includes(r[0]) ? "canon" : ""}">
        <span class="v-name">${esc(r[1])}</span><span class="v-date">${century(Math.round(mid(r)))}</span>
        <span class="v-bar" title="${esc(`${r[4]} time${r[4] === 1 ? "" : "s"}; ${r[5]} per 10,000 words of ${r[1]}`)}"><span class="p-${periodOf(mid(r), "grc")}" style="width:${Math.max(2, Math.round((r[5] / max) * 100))}%"></span></span>
        <span class="v-n">${r[4].toLocaleString()}</span></li>`;
    // the main voices in date order; authors who use the word only once or twice are folded away
    const top = new Set([...pre].sort((a, b) => b[4] - a[4]).slice(0, 12).map((r) => r[0]));
    const main = pre.filter((r) => canon.includes(r[0]) || top.has(r[0]) || pre.length <= 16);
    const minor = pre.filter((r) => !main.includes(r));
    const voices = main.map(voice).join("") + (minor.length ? `</ol><details class="ages-more"><summary>${minor.length} more author${minor.length === 1 ? "" : "s"}</summary><ol class="voices">${minor.map(voice).join("")}</ol></details><ol class="voices">` : "");
    const comps = (u.c || []).map(([w, n, g]) => `<span class="comp" title="${esc(`${n} times within five words`)}"><span class="grk" lang="grc">${esc(w)}</span>${g ? ` <span class="comp-g">${esc(g.split("; ")[0])}</span>` : ""}</span>`).join("");
    const byCount = new Map(pre.map((r) => [r[0], r]));
    const order = [...canon.filter((a) => byCount.has(a) && u.x[a]), ...pre.map((r) => r[0]).filter((a) => !canon.includes(a) && u.x[a])
      .sort((a, b) => byCount.get(b)[4] - byCount.get(a)[4])];
    const quote = (aid) => {
      const r = byCount.get(aid);
      return `<li><p class="q-who"><b>${esc(r[1])}</b> <span class="v-date">${century(Math.round(mid(r)))}</span></p>${u.x[aid].slice(0, 2).map((e) =>
        `<blockquote><span class="grk" lang="grc">${quoteHTML(e[2], Boolean(usageEnglishHTML(e[3])))}</span>
          ${usageEnglishHTML(e[3]) ? `<span class="q-en" lang="en">${usageEnglishHTML(e[3])}</span>${e[4] ? `<span class="src-note"><a href="${esc(scaife("urn:cts:greekLit:" + e[4][0], e[1]))}" target="_blank" rel="noopener">${esc(e[4][1])}, Perseus Digital Library</a></span>` : ""}` : `<span class="q-en-missing" lang="en">English translation not yet available.</span>`}
          <a class="q-ref" href="${scaife(e[0], e[1])}" target="_blank" rel="noopener" title="Read the passage with an English translation">${esc((meta.works || {})[e[0]] || "")} ${esc(e[1])}</a></blockquote>`).join("")}</li>`;
    };
    const first = order.slice(0, 12), rest = order.slice(12);
    const laterN = u.a.filter((r) => mid(r) > 200).reduce((x, r) => x + r[4], 0);
    return `<section class="ages lang-grc usage">
      <h3 class="ages-title">In the authors’ own words</h3>
      ${u.m ? `<p class="ages-gloss">${esc(u.m)}</p><p class="src-note ml-note">In brief, from Liddell and Scott’s <i>Intermediate Greek-English Lexicon</i>.</p>` : ""}
      <p class="ages-first">Used by <b>${pre.length}</b> author${pre.length === 1 ? "" : "s"} before AD 200${laterN ? `, and ${laterN.toLocaleString()} times in later writers` : ""}. Bars show how often each one uses it for the size of their surviving work.</p>
      <ol class="voices">${voices}</ol>
      ${comps ? `<p class="comp-head">Keeps company with</p><p class="comps">${comps}</p>` : ""}
      ${first.length ? `<ol class="quotes">${first.map(quote).join("")}</ol>` : ""}
      ${rest.length ? `<details class="ages-more"><summary>${rest.length} more voice${rest.length === 1 ? "" : "s"}</summary><ol class="quotes">${rest.map(quote).join("")}</ol></details>` : ""}
      <p class="src-note">Counted and quoted from the Perseus and First Thousand Years of Greek texts, lemmatized by Giuseppe Celano (CC BY-SA 4.0). Word identification is automatic, so an occasional sentence may belong to a look-alike word. English lines are original AI-assisted study translations or credited published translations from the <a href="https://www.perseus.tufts.edu/">Perseus Digital Library</a> (<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>). Bold marks the selected word’s equivalent. Published lines are matched automatically. References open the source passage at the Scaife Viewer; untranslated examples remain in Greek.</p>
    </section>`;
  }

  async function throughAges(ctx, d) {
    const out = [];
    const NOTE_G = "Senses and glosses from Liddell-Scott-Jones (Logeion edition), dated by the authors each sense cites.";
    const NOTE_L = "Senses and glosses from Lewis and Short, dated by the authors each sense cites.";
    const NOTE_H = "Senses from Jastrow’s <i>Dictionary of the Targumim, Talmud and Midrashic Literature</i> (1903), via Sefaria, dated by the sources each sense cites.";
    if (ctx.heb) {
      const bg = bdbGloss(d);
      if (bg) out.push(`<section class="ages lang-he"><h3 class="ages-title">In the Hebrew Bible</h3><p class="ages-gloss">${esc(bg)}</p><p class="src-note">Brown-Driver-Briggs.</p></section>`);
      if (d.jchr) out.push(await agesHTML(d.jchr, "he", "In the language of the sages", NOTE_H));
    } else {
      if (d.chr) out.push(await agesHTML(d.chr, "grc", "In Greek", NOTE_G));
      out.push(await usageHTML(await lookup("usage", ctx.st)));
    }
    if (ctx.kind === "word") {
      const c = await lookup("conc", ctx.st);
      const eq = (c && c.eq) || {};
      if (ctx.heb) {
        const here = contentToken(linkedTo(ctx.v.lt, ctx.i));
        const gst = here ? baseStrong(here[2]) : eq.lxx && eq.lxx[0] && eq.lxx[0][1];
        const gd = gst && (await lookup("dict", gst));
        if (gd && gd.chr) out.push(await agesHTML(gd.chr, "grc", `The Septuagint’s word, <span class="grk" lang="grc">${esc(gd.st ? gd.st.w : gst)}</span>, in Greek`, NOTE_G));
        if (gst) out.push(await usageHTML(await lookup("usage", gst)));
      } else if (eq.heb && eq.heb[0]) {
        const hd = await lookup("dict", eq.heb[0][1]);
        if (hd) {
          const bg = bdbGloss(hd);
          if (bg || hd.jchr) out.push(`<section class="ages lang-he"><h3 class="ages-title">The Hebrew behind it, <span class="heb" lang="he">${esc(hebMarks(eq.heb[0][0]))}</span></h3>${bg ? `<p class="ages-gloss">${esc(bg)}</p>` : ""}<p class="src-note">Brown-Driver-Briggs${hd.jchr ? "; Jastrow" : ""}.</p></section>`);
        }
      }
      const lt = contentToken(linkedTo(ctx.v.lat, ctx.i));
      const lem = lt ? lt[2] : eq.lat && eq.lat[0] && eq.lat[0][0];
      const le = await latinEntry(lem);
      if (le && le.chr) out.push(await agesHTML(le.chr, "la", `The Vulgate’s word, <i lang="la">${esc(lem)}</i>, in Latin`, NOTE_L));
    }
    return out.length ? `<div class="ages-wrap">${out.join("")}</div>` : "";
  }

  // among the Greek or Latin words linked to one original word, the one that carries the meaning:
  // skip articles, prepositions and conjunctions ("ἐν ἀρχῇ" -> ἀρχή, "in principio" -> principium)
  const FUNC_G = new Set(["G3588", "G1722", "G2532", "G1519", "G1537", "G575", "G4314", "G1909", "G1223", "G2596", "G3326", "G3844", "G5228", "G5259", "G4012", "G3754", "G1161", "G1063", "G846", "G3739"].map((x) => x.replace(/^G(\d+)$/, (m, d) => "G" + d.padStart(4, "0"))));
  const FUNC_L = new Set(["in", "et", "ad", "de", "ex", "e", "ab", "a", "cum", "per", "super", "sub", "pro", "que", "autem", "enim", "vero", "is", "qui", "ille", "hic", "sum"]);
  function contentToken(list) {
    const tagged = (list || []).filter((t) => t[2]);
    const good = tagged.filter((t) => !FUNC_G.has(baseStrong(String(t[2]))) && !FUNC_L.has(String(t[2]).toLowerCase()));
    return (good.length ? good : tagged).slice(-1)[0];
  }

  async function essayFor(ctx) {
    if (!ctx.heb) {
      const rec = await lookup("essay", ctx.st);
      return rec && { rec, via: "" };
    }
    if (ctx.kind !== "word") return null;
    const c = await lookup("conc", ctx.st);
    const eq = (c && c.eq) || {};
    const here = contentToken(linkedTo(ctx.v.lt, ctx.i));
    const gst = here ? baseStrong(here[2]) : eq.lxx && eq.lxx[0] && eq.lxx[0][1];
    const rec = gst && (await lookup("essay", gst));
    return rec && { rec, via: "The Septuagint renders this word with " };
  }

  async function dictTab(ctx) {
    const d = await lookup("dict", ctx.st);
    if (!d) return `<p class="study-hint">No dictionary entry for ${esc(ctx.st)}.</p>`;
    const parts = [];
    const es = await essayFor(ctx);
    if (es) parts.push(`<details class="dict essay-block" open><summary>The word in depth: <span class="grk" lang="grc">${esc(es.rec.l)}</span></summary><div class="dict-body">
        ${es.via ? `<p class="study-hint">${es.via}<span class="grk" lang="grc">${esc(es.rec.l)}</span>. This study traces that Greek word.</p>` : ""}
        <article class="essay">${es.rec.h}</article>
        <p class="src-note">A synthesis written for Ad Fontes from the passages gathered below and in the lexicons: the open Greek corpus to AD 200, Liddell-Scott-Jones, the Septuagint and the Vulgate. Each Greek reference opens the passage with an English translation; each biblical reference opens it here. <a href="#/studies">All word studies</a></p></div></details>`);
    const ages = await throughAges(ctx, d);
    if (ages) parts.push(`<details class="dict"${es ? "" : " open"}><summary>Through the ages, 800 BC – AD 200</summary><div class="dict-body">${ages}</div></details>`);
    const block = (title, body, open, src) => `<details class="dict"${open ? " open" : ""}><summary>${title}</summary><div class="dict-body">${body}</div>${src ? `<p class="src-note">${src}</p>` : ""}</details>`;
    if (ctx.heb) {
      if (d.bdb) parts.push(block("Brown-Driver-Briggs", d.bdb.map((b) => `<div class="entry">${b}</div>`).join(""), !ages,
        "Brown, Driver and Briggs, <i>A Hebrew and English Lexicon of the Old Testament</i> (1906), via Open Scriptures."));
      if (d.ja) parts.push(block("Jastrow, the language of the Targums, Mishnah and Talmud", d.ja.map((e) => `<div class="entry"><p class="lex-head"><span class="lex-lemma heb" lang="he">${esc(e.hw)}</span>${e.lc ? ` <span class="pos">${esc(e.lc)}</span>` : ""}${e.m ? ` <span class="pos">${esc(e.m)}</span>` : ""}</p>${e.h}</div>`).join(""), false,
        "Marcus Jastrow, <i>A Dictionary of the Targumim, the Talmud Babli and Yerushalmi, and the Midrashic Literature</i> (1903), via Sefaria’s open lexicon."));
    } else {
      if (d.as) parts.push(block("Abbott-Smith", d.as, !ages, "G. Abbott-Smith, <i>A Manual Greek Lexicon of the New Testament</i> (1922)."));
      if (d.lsj) parts.push(block("Liddell-Scott-Jones, classical Greek", d.lsj.map((b) => `<div class="entry">${b}</div>`).join(""), !d.as,
        "Liddell, Scott and Jones, <i>A Greek-English Lexicon</i> (1940), in the Logeion edition by Helma Dik, from the Perseus Digital Library."));
    }
    if (d.st) {
      const s = d.st;
      parts.push(block("Strong’s", `<div class="lex-head"><span class="lex-lemma ${ctx.heb ? "heb" : "grk"}">${esc(ctx.heb ? hebMarks(s.w || "") : s.w || "")}</span>
        <span class="st-tl">${esc(s.x || "")}</span>${s.p ? `<span class="st-tl">(${esc(s.p)})</span>` : ""}</div>
        ${s.s ? `<p>${s.s}</p>` : ""}${s.m ? `<p>${s.m}</p>` : ""}${s.u ? `<p><b>In the King James Version:</b> ${esc(s.u)}</p>` : ""}`,
        !parts.length, "James Strong, <i>Exhaustive Concordance of the Bible</i> (1890)."));
    }
    if (ctx.kind === "word") {
      const c = await lookup("conc", ctx.st);
      const eq = (c && c.eq) || {};
      if (ctx.heb) {
        const here = contentToken(linkedTo(ctx.v.lt, ctx.i));
        const gst = here ? baseStrong(here[2]) : eq.lxx && eq.lxx[0] && eq.lxx[0][1];
        const gd = gst && (await lookup("dict", gst));
        if (gd && (gd.as || gd.lsj)) {
          const name = gd.st ? gd.st.w : gst;
          parts.push(block(`The Septuagint’s word: <span class="grk">${esc(name)}</span>`, gd.as || gd.lsj[0], false,
            gd.as ? "Abbott-Smith, <i>Manual Greek Lexicon</i>." : "Liddell-Scott-Jones, <i>A Greek-English Lexicon</i>."));
        }
      } else if (eq.heb && eq.heb[0]) {
        const hd = await lookup("dict", eq.heb[0][1]);
        if (hd && hd.bdb) parts.push(block(`The Hebrew behind it: <span class="heb">${esc(hebMarks(eq.heb[0][0]))}</span>`, hd.bdb[0], false, "Brown-Driver-Briggs."));
      }
      const lt = contentToken(linkedTo(ctx.v.lat, ctx.i));
      const lem = lt ? lt[2] : eq.lat && eq.lat[0] && eq.lat[0][0];
      const le = await latinEntry(lem);
      if (le) parts.push(block(`The Vulgate’s word: <i>${esc(lem)}</i>`, le.h, false, "Lewis and Short, <i>A Latin Dictionary</i> (1879), via the Perseus Digital Library."));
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
        `<label><input type="radio" name="tr_${sec}" value="${id}"${settings.tr[sec] === id ? " checked" : ""}> ${esc(name)}${linked === 2 ? ' <span class="linked">linked by hand</span>' : linked ? ' <span class="linked">linked</span>' : ""}</label>`).join("")}</div>`;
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
    return renderChapter().then(() => {
      if (!sel) return;
      const b = $(`#v${sel.v} .w[data-i="${sel.i}"]`);
      if (b) openStudy(b, tabName);
    });
  }

  // ------------------------------------------------------------------ word studies
  function pageView(label, title) {
    closeStudy();
    chapter = null;
    $("#placeLabel").textContent = label;
    document.title = `${title} · Ad Fontes`;
    $("#chapter").className = "view-about";
    window.scrollTo(0, 0);
  }
  const STUDIES_INTRO = `Some New Testament words have no good English equivalent. Each study traces one of them through Greek literature from Homer to AD 200, through the Septuagint and the Vulgate, into the New Testament and the first Christian writers. Every Greek passage cited opens with an English translation; every biblical reference opens here.`;
  async function renderStudies() {
    pageView("Word studies", "Word studies");
    const list = await fetchJSON(`${DATA}essays/index.json`).catch(() => []);
    const item = ([st, lem, title]) => {
      const eng = title.split("—").slice(1).join("—").trim();
      return `<li><a href="#/study/${st}"><span class="grk" lang="grc">${esc(lem)}</span><span class="st-eng">${esc(eng)}</span></a></li>`;
    };
    $("#chapter").innerHTML = `<article class="about studies">
      <h1>Word studies</h1>
      <p>${STUDIES_INTRO}</p>
      <ul class="study-list">${list.map(item).join("")}</ul>
      <p class="src-note">Written for Ad Fontes from the passages each study cites: the open Greek corpus to AD 200 (Perseus and First Thousand Years of Greek, lemmatized by Giuseppe Celano), Liddell-Scott-Jones, the Septuagint and the Vulgate.</p>
    </article>`;
  }
  async function renderStudy(st) {
    const rec = await fetchJSON(`${DATA}essays/${st}.json`).catch(() => null);
    if (!rec) return renderStudies();
    pageView("Word study", rec.l);
    const [head, ...rest] = rec.t.split("—");
    $("#chapter").innerHTML = `<article class="about study-page">
      <p class="crumb"><a href="#/studies">Word studies</a></p>
      <h1><span class="grk" lang="grc">${esc(head.trim())}</span></h1>
      <p class="study-sub">${esc(rest.join("—").trim())}</p>
      <div class="essay">${rec.h}</div>
      <p class="crumb"><a href="#/studies">All word studies</a></p>
    </article>`;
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
      <p><a href="#/studies">Word studies</a>: the New Testament’s hardest words, traced from Homer to AD 200.</p>
      <h2>Colors across four languages</h2>
      <p>Each Hebrew or Greek word has its own color, and the English, Septuagint and Latin words that translate it share that color. Every English translation is linked to the original: the Berean Standard Bible and Young’s Literal through hand-made alignments (Clear Bible), and the Catholic Public Domain Version, King James, JPS 1917 and Douay-Rheims through statistical word alignment learned from the whole Bible, as are the Septuagint and Vulgate. Statistical links are right most of the time, not always. Select any word to see its four witnesses side by side, a combined sense gathered from all four, and each language’s dictionary.</p>
      <h2>English that shows the original</h2>
      <p>Above each chapter, lenses mark in the English what the Hebrew and Greek say and plain English hides: the original word order, words the translators supplied, roots repeated through the chapter, plural “you”, the kind of action a Greek verb describes, and commands. They are computed from the grammar of every word and from the word-by-word alignment of the English.</p>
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
        <dd>Berean Standard Bible (public domain) and Young’s Literal Translation, linked word by word through Clear Bible’s manual alignments (CC BY 4.0). Catholic Public Domain Version (Ronald L. Conte Jr., public domain, translated from the Vulgate), King James Version with Apocrypha, JPS 1917 (from Sefaria) and Douay-Rheims, linked by statistical alignment. The NRSVCE and ESV are copyrighted and can only be added here under a license from their publishers.</dd>
      </dl>
      <h2>Dictionaries and concordance</h2>
      <dl>
        <dt>Hebrew</dt><dd>Brown-Driver-Briggs (Open Scriptures, CC BY 4.0), Strong’s Hebrew Dictionary with its King James renderings, and STEPBible’s brief lexicon.</dd>
        <dt>Greek</dt><dd>Abbott-Smith’s <i>Manual Greek Lexicon of the New Testament</i> (CC BY-SA), Liddell-Scott-Jones for usage from Homer onward (the Logeion edition by Helma Dik, from the Perseus Digital Library, CC BY-SA 4.0), Strong’s Greek Dictionary and STEPBible’s brief lexicon.</dd>
        <dt>The word through the ages</dt><dd>Each sense in Liddell-Scott-Jones, Lewis and Short and Jastrow is dated by the authors and sources it cites, so the Dictionaries tab can show what a word meant from Homer to AD 200. The glosses are the dictionaries’ own words; the dates are approximate. Jastrow’s <i>Dictionary of the Targumim, Talmud and Midrashic Literature</i> (1903, public domain) comes through Sefaria’s open lexicon.</dd>
        <dt>Latin</dt><dd>Lewis and Short, <i>A Latin Dictionary</i> (1879), via the Perseus Digital Library (CC BY-SA 4.0); Vulgate words are reduced to dictionary form with simplemma.</dd>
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
    text.addEventListener("click", (e) => {
      const cm = e.target.closest("[data-color]");
      if (cm) {
        settings.color = cm.dataset.color;
        saveSettings();
        const y = window.scrollY;
        rerender().then(() => window.scrollTo(0, y));
        return;
      }
      const lens = e.target.closest("[data-lens]");
      if (lens) {
        const k = lens.dataset.lens;
        settings.lenses[k] = !settings.lenses[k];
        saveSettings();
        const y = window.scrollY;
        rerender().then(() => window.scrollTo(0, y));
        return;
      }
      const th = e.target.closest("[data-thread]");
      if (th) {
        const k = th.dataset.thread;
        const on = !th.classList.contains("on");
        $$(".thread.on").forEach((x) => x.classList.remove("on"));
        $$(".focus", text).forEach((x) => x.classList.remove("focus"));
        text.classList.toggle("focus-on", on);
        if (on) { th.classList.add("on"); $$(`.verse .th${k}`, text).forEach((x) => x.classList.add("focus")); }
      }
    });
    text.addEventListener("mouseover", (e) => {
      const w = e.target.closest(".w");
      if (w) { lightWord(w); showBar(w); return; }
      const t = e.target.closest(".tok, .x[data-a]");
      if (t) lightToken(t);
    });
    text.addEventListener("mouseout", (e) => {
      const to = e.relatedTarget;
      if (!to || !to.closest || !to.closest(".w, .tok, .x")) { clearLit(); hideBar(); }
    });
    text.addEventListener("focusin", (e) => { const w = e.target.closest(".w"); if (w) { lightWord(w); showBar(w); } });
    text.addEventListener("focusout", () => { clearLit(); hideBar(); });
    text.addEventListener("click", (e) => {
      const w = e.target.closest(".w");
      if (w) { openStudy(w); return; }
      const t = e.target.closest(".tok, .x");
      if (!t) return;
      if (t.dataset.a) {
        const b = $(`.w[data-i="${t.dataset.a.split(" ")[0]}"]`, t.closest(".verse"));
        if (b) return openStudy(b);
      }
      if (t.dataset.lem) return openLatin(t.dataset.lem, t.textContent);
      if (t.dataset.st) return openLemma(t.dataset.st);
    });

    const study = $("#study");
    study.addEventListener("click", (e) => {
      const tab = e.target.closest("[data-tab]");
      if (tab) return showTab(tab.dataset.tab);
      const goTab = e.target.closest("[data-tab-go]");
      if (goTab) return showTab(goTab.dataset.tabGo);
      const sref = e.target.closest("[data-strong]");
      if (sref) { e.preventDefault(); return openLemma(sref.dataset.strong); }
      const lref = e.target.closest("[data-lem]");
      if (lref && lref.dataset.lem) return openLatin(lref.dataset.lem, lref.textContent);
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
