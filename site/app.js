/* Ad Fontes — a reader for the Bible in its original languages. */
(function () {
  "use strict";

  const $ = (s, el = document) => el.querySelector(s);
  const DATA = "data/";

  // ------------------------------------------------------------------ settings
  const DEFAULTS = {
    marks: "full", interlinear: false, translit: false, lxx: true, latin: false, english: true,
    engSource: "ai", otEng: "jps", ntEng: "kjv", dcEng: "kjv", size: 1,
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
  let keepStudy = false;
  let aiEnglish = {};       // verse -> English rendered live by the reader's AI
  let aiDirty = false;      // AI settings changed while the Display dialog was open
  const SRC_LANG = { ot: "Hebrew", nt: "Greek", dc: "Greek of the Septuagint" };
  const aiEnglishOn = () => settings.engSource === "ai" && window.Companion && Companion.hasKey();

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
    const num = `<a class="vnum" href="#/${book}/${ch}/${v.v}" aria-label="Study verse ${v.v}" title="Study this verse">${v.v}${alt}</a>`;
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
    if (settings.latin && v.la) {
      sup.push(`<div class="la" lang="la"><span class="tag">Vulgate</span>${esc(v.la)}</div>`);
    }
    if (settings.english) {
      if (aiEnglishOn()) {
        sup.push(`<div class="eng ai" data-tr="${v.v}"><span class="tag">From the ${section === "ot" ? "Hebrew" : "Greek"}</span><span class="tr-text"><span class="r-wait">…</span></span></div>`);
      } else {
        const e = englishFor(v, section);
        if (e) sup.push(`<div class="eng"><span class="tag">${ENG_LABEL[e[0]] || e[0].toUpperCase()}</span>${esc(e[1])}</div>`);
      }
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
       </header>${note}<div class="tr-status" id="trStatus" aria-live="polite"></div>` +
      chapter.verses.map((v) => verseHTML(v, section, current.book, current.ch)).join("");
    if (keepStudy) { keepStudy = false; document.querySelectorAll(".w.sel").forEach((b) => b.classList.remove("sel")); }
    else closeStudy();
    if (current.verse) {
      const t = document.getElementById("v" + current.verse);
      if (t) { t.classList.add("target"); t.scrollIntoView({ block: "start" }); }
    } else window.scrollTo(0, 0);
    startTranslation();
    // warm the cache for the next chapter
    const n = neighbor(1);
    loadChapter(n.book, n.ch).catch(() => {});
  }

  // ------------------------------------------------------------------ live English from the originals
  const stripAccents = (h) => h.replace(/[֑-ֽ֯]/g, "");

  function verseForTranslation(v, section) {
    const lines = [`${v.v}`];
    if (section === "dc") lines.push("Greek (Septuagint): " + v.lxx);
    else {
      const words = v.w.map((w) => {
        const t = section === "ot" ? stripAccents(w[0].replace(/\//g, "") + (w[5] || "").replace(/\//g, "")) : w[0];
        return `${t} [${(w[2] || "").replace(/\s+/g, " ").trim()}; ${(w[3] || "").replace(/[{}]/g, "")}; ${w[4] || ""}]`;
      });
      lines.push((section === "ot" ? "Hebrew: " : "Greek: ") + words.join(" "));
      if (section === "ot" && v.lxx) lines.push(`Septuagint${v.lr ? " (" + v.lr + ")" : ""}: ` + v.lxx);
    }
    if (v.la) lines.push("Vulgate: " + v.la);
    return lines.join("\n");
  }

  function fillVerse(vnum, data) {
    aiEnglish[vnum] = data.en;
    const el = document.querySelector(`[data-tr="${vnum}"] .tr-text`);
    if (!el) return;
    const open = el.querySelector("details[open]") ? " open" : "";
    el.innerHTML = esc(data.en) + (data.why
      ? `<details class="why"${open}><summary>How this was rendered</summary><div>${Companion.inline(data.why)}</div></details>` : "");
  }

  function trStatus(st) {
    const box = $("#trStatus");
    if (!box) return;
    const section = sectionOf(current.book);
    const lang = SRC_LANG[section];
    if (st.state === "working") box.innerHTML = `<p>${esc(st.provider)} is translating verses ${st.from}–${st.to} from the ${esc(lang)}…</p>`;
    else if (st.state === "done") box.innerHTML = `<p>English translated from the ${esc(lang)} by ${esc(st.provider)} (${esc(st.model)}). <button class="linkish" data-retranslate>Translate again</button></p>`;
    else if (st.state === "error") box.innerHTML = `<p class="ai-error">${esc(st.message)}</p>`;
    else if (st.state === "nokey") {
      const e = chapter.verses.map((v) => englishFor(v, section)).find(Boolean);
      const FULL = { jps: "the JPS 1917 translation", kjv: "the King James Version", ylt: "Young’s Literal Translation", drc: "the Douay-Rheims" };
      const pub = e ? FULL[e[0]] : "a published translation";
      box.innerHTML = `<div class="no-key"><p>The English below is ${esc(pub)}. To read English translated live from the ${esc(lang)}, add an AI key under Display (a Gemini key from Google AI Studio is free), or open this chapter in your own AI.</p>
        <div class="row"><button class="btn primary" data-chapter-open="claude">Translate in Claude</button><button class="btn" data-chapter-open="openai">Translate in ChatGPT</button><button class="btn" data-chapter-open="copy">Copy prompt</button></div>
        <p class="fine-print" id="chapNote" aria-live="polite"></p></div>`;
    }
  }

  function translationCtx() {
    const section = sectionOf(current.book);
    return {
      book: current.book, ch: current.ch, ref: `${bookInfo(current.book).name} ${current.ch}`,
      sourceLanguage: SRC_LANG[section],
      verses: chapter.verses.map((v) => ({ v: v.v, text: verseForTranslation(v, section) })),
      onVerse: fillVerse, onState: trStatus,
    };
  }

  function startTranslation() {
    aiEnglish = {};
    if (!window.Companion) return;
    Companion.stopTranslation();
    if (!settings.english || settings.engSource !== "ai") return;
    Companion.translateChapter(translationCtx());
  }

  // ------------------------------------------------------------------ word study
  function closeStudy() {
    if (window.Companion) Companion.stop();
    $("#study").hidden = true;
    $(".layout").classList.remove("studying");
    document.querySelectorAll(".w.sel").forEach((b) => b.classList.remove("sel"));
  }

  const ENG_NAME = { jps: "English (JPS 1917, from the Hebrew)", kjv: "English (King James)", ylt: "English (Young's Literal)", drc: "English (Douay-Rheims)" };

  function verseTexts(v, section) {
    const lines = [];
    if (section === "ot") lines.push("Hebrew (Westminster Leningrad Codex): " + v.w.map((w) => w[0].replace(/\//g, "") + (w[5] || "").replace(/\//g, "")).join(" "));
    if (section === "nt") lines.push("Greek (Textus Receptus, Scrivener 1894): " + v.w.map((w) => w[0]).join(" "));
    if (v.lxx) lines.push(`Greek (Septuagint, Swete${v.lr ? ", numbered " + v.lr : ""}): ` + v.lxx);
    if (v.la) lines.push("Latin (Clementine Vulgate): " + v.la);
    if (aiEnglish[v.v] && current) lines.push(`English (translated from the original by the companion): ${aiEnglish[v.v]}`);
    const en = v.en || {};
    for (const k of ["jps", "kjv", "drc", "ylt"]) if (en[k]) lines.push(`${ENG_NAME[k]} (for comparison): ${en[k]}`);
    return lines.join("\n");
  }

  function studyShell(headHTML) {
    const study = $("#study");
    study.hidden = false;
    $(".layout").classList.add("studying");
    $("#studyBody").innerHTML = headHTML + `<div id="companion"></div><details class="st-sec gram" id="gramSec"${Companion.hasKey() ? "" : " open"}><summary>Grammar and lexicon</summary><div id="gramBody"></div></details>`;
    study.scrollTop = 0;
  }

  async function openStudy(btn) {
    const verseEl = btn.closest(".verse");
    const v = chapter.verses.find((x) => x.v === +verseEl.dataset.v);
    const wi = +btn.dataset.i;
    const w = v.w[wi];
    const section = sectionOf(current.book);
    const lang = section === "ot" ? "heb" : "grk";
    document.querySelectorAll(".w.sel").forEach((b) => b.classList.remove("sel"));
    btn.classList.add("sel");

    const ref = `${bookInfo(current.book).name} ${current.ch}:${v.v}`;
    const text = lang === "heb" ? w[0].replace(/\//g, "") : w[0].replace(/[,.;·:!?]+$/, "");
    const gloss = (w[2] || "").replace(/\//g, "").replace(/\s+/g, " ").trim().replace(/[,.;:·]+$/, "");
    const translit = (w[1] || "").replace(/\//g, "");
    studyShell(`<div class="st-sub">${esc(ref)}</div>
      <h2 class="st-word ${lang}" lang="${lang === "heb" ? "he" : "grc"}">${esc(lang === "heb" ? hebMarks(text) : text)}</h2>
      ${translit ? `<div class="st-sub">${esc(translit)}</div>` : ""}`);

    // grammar
    let html = "";
    let mainStrong = "";
    let parsing = "";
    if (lang === "heb") {
      const segs = w[0].split("/");
      const strongs = (w[3] || "").split("/");
      const glosses = (w[2] || "").split("/");
      const parses = Morph.hebrew(w[4] || "");
      parsing = parses.join("; ");
      const items = segs.map((sg, i) => {
        const st = (strongs[i] || "").replace(/[{}+]/g, "");
        if ((strongs[i] || "").includes("{")) mainStrong = st;
        return `<li><span class="p-heb" lang="he">${esc(hebMarks(sg))}</span>
          <span class="p-info">${esc((glosses[i] || "").trim())} ${st ? `<span class="strong">${esc(st)}</span>` : ""}
          <span class="p-parse">${esc(parses[i] || "")}</span></span></li>`;
      });
      if (!mainStrong) mainStrong = (strongs.find((x) => /H\d{4}/.test(x) && !/^H9\d{3}/.test(x)) || strongs[0] || "").replace(/[{}+]/g, "");
      html += `<h3>${segs.length > 1 ? "Parts of the word" : "Grammar"}</h3><ul class="parts">${items.join("")}</ul>`;
      if (w[6] && w[6].includes("q")) html += `<p class="study-hint">This word follows the Qere, the reading the Masoretes noted in the margin; the consonants written in the text (Ketiv) differ.</p>`;
    } else {
      mainStrong = w[3] || "";
      parsing = Morph.greek(w[4]).join("; ");
      html += `<h3>Grammar</h3><ul class="parts"><li><span class="p-grk" lang="grc">${esc(text)}</span>
        <span class="p-info">${esc(gloss)} <span class="strong">${esc(mainStrong)}</span><span class="p-parse">${esc(parsing)}</span></span></li></ul>`;
    }
    $("#gramBody").innerHTML = html + `<div id="lexSec"><h3>Lexicon</h3><p class="study-hint">Looking up ${esc(mainStrong)}…</p></div>`;

    const entry = await lexEntry(mainStrong);
    const sec = $("#lexSec");
    let lexText = "none found";
    let lemma = w[7] || "";
    if (sec && entry) {
      const [lem, tl, , lgloss, meaning] = entry;
      lemma = lemma || lem;
      lexText = `${lem} (${tl}) “${lgloss}”: ` + meaning.replace(/<[^>]+>/g, " ").replace(/__/g, "").replace(/\s+/g, " ").trim().slice(0, 700);
      sec.innerHTML = `<h3>Lexicon</h3>
        <div class="lex-head"><span class="lex-lemma ${lang}" lang="${lang === "heb" ? "he" : "grc"}">${esc(lang === "heb" ? hebMarks(lem.replace(/^\//, "")) : lem)}</span>
        <span class="st-sub">${esc(tl)}</span><span class="strong">${esc(mainStrong)}</span></div>
        <div class="st-gloss">${esc(lgloss)}</div>
        <div class="lex-def">${safeHtml(meaning)}</div>`;
    } else if (sec) sec.innerHTML = `<h3>Lexicon</h3><p class="study-hint">No lexicon entry for ${esc(mainStrong || "this word")}.</p>`;

    // the companion: a Rosetta Stone for this word
    const words = v.w.map((x, i) => {
      const t = lang === "heb" ? x[0].replace(/\//g, "") : x[0];
      return i === wi ? `⟦${t}⟧` : t;
    });
    const context = words.slice(Math.max(0, wi - 8), wi + 9).join(" ");
    const knownRow = `${text} | ${translit} | ${gloss}`;
    Companion.word({
      ref, label: `${text} “${gloss}”`, href: `#/${current.book}/${current.ch}/${v.v}`,
      known: lang === "heb" ? { HEB: knownRow } : { GRK: knownRow },
      vars: {
        ref, word: text, translit, gloss, strong: mainStrong, parsing, lemma: lemma || "—", lexicon: lexText,
        context, verses: verseTexts(v, section),
        hebrew_note: lang === "heb" ? "" : "This is a Greek text, so for HEB give the Hebrew word the Septuagint uses for this Greek word (its Hebrew background) and say so in the gloss.",
      },
    });
  }

  function openVerseStudy(vnum) {
    const v = chapter.verses.find((x) => x.v === vnum);
    if (!v) return;
    const section = sectionOf(current.book);
    const ref = `${bookInfo(current.book).name} ${current.ch}:${v.v}`;
    document.querySelectorAll(".w.sel").forEach((b) => b.classList.remove("sel"));
    document.querySelectorAll(".verse.target").forEach((b) => b.classList.remove("target"));
    document.getElementById("v" + vnum).classList.add("target");
    studyShell(`<div class="st-sub">Studying the whole verse</div><h2 class="st-verse">${esc(ref)}</h2>`);
    $("#gramSec").remove();
    const i = chapter.verses.indexOf(v);
    const around = [chapter.verses[i - 1], chapter.verses[i + 1]].filter(Boolean).map((x) => {
      const e = englishFor(x, section);
      return `${current.ch}:${x.v} ${e ? e[1] : ""}`;
    }).join("\n");
    Companion.verse({
      ref, label: "the whole verse", href: `#/${current.book}/${current.ch}/${v.v}`,
      vars: { ref, verses: verseTexts(v, section), surrounding: around || "(none)" },
    });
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
      if (!el.name || el.name.startsWith("ai")) continue;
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
      <p>A Bible read in the languages it was written in. The Hebrew of the Old Testament and the Greek of the New are the text; the Septuagint, the Latin Vulgate and English sit beneath them as support.</p>
      <h2>The English</h2>
      <p>The English beneath each verse is translated live from the Hebrew or Greek by your own AI, word by word, with the Septuagint and the Vulgate as witnesses. Open “How this was rendered” under any verse to see the key word choices. Without an AI key, a published translation is shown instead.</p>
      <h2>The companion</h2>
      <p>Tap any Hebrew or Greek word and the companion sets it beside its Greek, Latin and English counterparts, like the Rosetta Stone, and explains it: its meaning in this verse, the Greek word from Homer to Irenaeus, the Hebrew beneath it, St. Jerome’s Latin, and threads to related passages. Tap a verse number to study the whole verse, and ask follow-up questions as you go.</p>
      <p>It reads as the Church reads: all of Sacred Scripture is inspired and true. It clears away misreadings so you reach the substance, and it always sends you back into the text. The aim is that each reader meets Jesus Christ in His word, buys from Him gold tried in the fire and white raiment (<a href="#/Rev/3/18">Revelation 3:18</a>), and is clothed for the wedding feast of the Lamb.</p>
      <p>It runs on your own AI. A Gemini key from Google AI Studio is free; Claude and ChatGPT keys are billed per use. Add a key under Display to see answers here, or open any study in your own Claude or ChatGPT with the guiding prompt filled in.</p>
      <h2>Texts</h2>
      <dl>
        <dt>Hebrew Old Testament</dt>
        <dd>Westminster Leningrad Codex, with word glosses, Strong’s numbers and morphology from STEPBible’s Translators Amalgamated Hebrew OT (TAHOT), Tyndale House Cambridge, CC BY 4.0. Ketiv/Qere follows the Qere.</dd>
        <dt>Greek New Testament</dt>
        <dd>Textus Receptus, Scrivener 1894, verified word-for-word against Dr. Maurice Robinson’s public-domain edition. Accents, glosses and parsing from STEPBible’s TAGNT (CC BY 4.0).</dd>
        <dt>Latin Vulgate</dt>
        <dd>Clementine Vulgate (1592), public domain, aligned to the Hebrew verse numbering using STEPBible’s versification tables.</dd>
        <dt>Septuagint</dt>
        <dd>H. B. Swete, <i>The Old Testament in Greek according to the Septuagint</i> (1887–1894), public domain, via jtauber/lxx-swete. Verses are aligned to the Hebrew using STEPBible’s versification tables (TVTMS), so Psalm numbering, Jeremiah’s order and similar differences are matched.</dd>
        <dt>English</dt>
        <dd>Translated live by your AI from the original. Published translations for comparison and as a fallback: JPS 1917 (from Sefaria’s export), King James Version with Apocrypha, Young’s Literal Translation and Douay-Rheims, all public domain.</dd>
        <dt>Lexicons</dt>
        <dd>STEPBible Translators Brief lexicons of Extended Strong’s (TBESH, TBESG), CC BY 4.0, based on Brown-Driver-Briggs and Abbott-Smith.</dd>
      </dl>
      <h2>Reading</h2>
      <p>Verse numbers follow the Hebrew for the Old Testament. Where the English or the Septuagint numbers a verse differently, the other number is shown beside it. Use the arrow keys to move between chapters, and Escape to close a study.</p>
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
    $("#settings").addEventListener("close", () => {
      $("#settingsBtn").setAttribute("aria-expanded", "false");
      if (aiDirty) { aiDirty = false; if (!parseHash()?.about) renderChapter(); }
    });
    document.addEventListener("adfontes:ai", () => { aiDirty = true; });
    $("#chapter").addEventListener("click", async (e) => {
      if (e.target.closest("[data-retranslate]")) {
        await Companion.clearTranslation(current.book, current.ch);
        renderChapter();
        return;
      }
      const o = e.target.closest("[data-chapter-open]");
      if (o) {
        const copied = await Companion.openChapterPrompt(translationCtx(), o.dataset.chapterOpen);
        const note = $("#chapNote");
        if (note) note.textContent = copied ? "The full prompt is on your clipboard. Paste it into your AI if it didn't fill in." : "Your browser blocked copying.";
      }
    });
    $("#settingsForm").addEventListener("input", (e) => {
      const el = e.target;
      if (!el.name || el.name.startsWith("ai")) return;
      settings[el.name] = el.type === "checkbox" ? el.checked : el.type === "range" ? +el.value : el.value;
      store.set("settings", settings);
      applySettings();
      syncForm();
      if (el.type !== "range" && el.name !== "night" && !parseHash()?.about) renderChapter();
    });

    $("#chapter").addEventListener("click", (e) => {
      const vn = e.target.closest(".vnum");
      if (vn && !e.metaKey && !e.ctrlKey) {
        e.preventDefault();
        const vv = +vn.closest(".verse").dataset.v;
        history.replaceState(null, "", `#/${current.book}/${current.ch}/${vv}`);
        openVerseStudy(vv);
        return;
      }
      const btn = e.target.closest(".w");
      if (btn) openStudy(btn);
    });
    $("#study").addEventListener("click", (e) => {
      const a = e.target.closest("a[href^='#/']");
      if (a) {
        keepStudy = true;
        const r = a.getAttribute("href").split("/");
        if (r[1] === current.book && +r[2] === current.ch) {   // same chapter: just scroll to it
          e.preventDefault();
          keepStudy = false;
          history.replaceState(null, "", a.getAttribute("href"));
          document.querySelectorAll(".verse.target").forEach((x) => x.classList.remove("target"));
          const t = document.getElementById("v" + r[3]);
          if (t) { t.classList.add("target"); t.scrollIntoView({ block: "start", behavior: "smooth" }); }
        }
      }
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

  window.AdFontes = {
    bookName(code) { const b = index && bookInfo(code); return b ? b.name : null; },
    bookCodes() { return index ? index.books.map((b) => `${b.code}=${b.name}`).join(", ") : ""; },
  };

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
