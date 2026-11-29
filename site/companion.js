/* Ad Fontes — AI reading companion.
   Uses the reader's own Claude or ChatGPT. The guiding prompts live in site/prompts/*.md. */
(function () {
  "use strict";

  const $ = (s, el = document) => el.querySelector(s);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const store = {
    get(k, d) { try { const v = localStorage.getItem("adfontes:" + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem("adfontes:" + k, JSON.stringify(v)); } catch (e) { /* storage unavailable */ } },
  };

  const PROVIDERS = {
    claude: { name: "Claude", defaultModel: "claude-sonnet-5-5", openUrl: "https://claude.ai/new?q=" },
    openai: { name: "ChatGPT", defaultModel: "gpt-6.2-sol", openUrl: "https://chatgpt.com/?q=" },
  };
  const ai = Object.assign({ provider: "claude", keys: {}, models: {} }, store.get("ai", {}));
  const saveAI = () => store.set("ai", ai);
  const model = () => ai.models[ai.provider] || PROVIDERS[ai.provider].defaultModel;
  const hasKey = () => !!(ai.keys[ai.provider] || "").trim();

  // ------------------------------------------------------------------ prompts
  const promptCache = {};
  async function prompt(name) {
    if (!promptCache[name]) promptCache[name] = fetch("prompts/" + name + ".md").then((r) => r.text());
    return promptCache[name];
  }
  const fill = (tpl, vars) => tpl.replace(/\{\{(\w+)\}\}/g, (_, k) => (vars[k] != null ? vars[k] : ""));

  // ------------------------------------------------------------------ reading path
  function trail() { return store.get("trail", []); }
  function addTrail(item) {
    const t = trail().filter((x) => !(x.href === item.href && x.label === item.label));
    t.push(item);
    store.set("trail", t.slice(-15));
  }
  function trailText() {
    const t = trail();
    return t.length ? t.map((x) => `- ${x.ref}: ${x.label}`).join("\n") : "(this is the first thing they have studied)";
  }
  function trailHTML() {
    const t = trail().slice(-8).reverse();
    if (!t.length) return "";
    return `<div class="st-sec trail"><h3>Your path</h3><ol>${t.map((x) =>
      `<li><a href="${esc(x.href)}">${esc(x.ref)}</a> <span>${esc(x.label)}</span></li>`).join("")}</ol></div>`;
  }

  // ------------------------------------------------------------------ markdown + references
  const REF = /\[\[([1-3]?[A-Za-z]{2,3})\s+(\d+):(\d+)(?:\s*[-–]\s*(\d+))?\]\]/g;
  function linkRefs(html) {
    return html.replace(REF, (m, b, c, v, v2) => {
      const known = window.AdFontes && AdFontes.bookName(b);
      if (!known) return esc(`${b} ${c}:${v}${v2 ? "–" + v2 : ""}`);
      return `<a class="ref" href="#/${b}/${c}/${v}">${esc(known)} ${c}:${v}${v2 ? "–" + v2 : ""}</a>`;
    });
  }
  function inline(s) {
    return linkRefs(esc(s))
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[^*])\*(?!\s)(.+?)\*(?!\*)/g, "$1<em>$2</em>");
  }
  function markdown(text) {
    const out = [];
    let list = null, para = [];
    const flush = () => {
      if (para.length) { out.push(`<p>${inline(para.join(" "))}</p>`); para = []; }
      if (list) { out.push(`<${list.tag}>${list.items.map((i) => `<li>${inline(i)}</li>`).join("")}</${list.tag}>`); list = null; }
    };
    for (const raw of text.split("\n")) {
      const line = raw.trimEnd();
      let m;
      if (!line.trim()) { flush(); continue; }
      if ((m = /^#{1,4}\s+(.*)$/.exec(line))) { flush(); out.push(`<h3>${inline(m[1])}</h3>`); continue; }
      if ((m = /^\s*[-*•]\s+(.*)$/.exec(line))) {
        if (para.length) { out.push(`<p>${inline(para.join(" "))}</p>`); para = []; }
        if (!list || list.tag !== "ul") { flush(); list = { tag: "ul", items: [] }; }
        list.items.push(m[1]); continue;
      }
      if ((m = /^\s*\d+[.)]\s+(.*)$/.exec(line))) {
        if (para.length) { out.push(`<p>${inline(para.join(" "))}</p>`); para = []; }
        if (!list || list.tag !== "ol") { flush(); list = { tag: "ol", items: [] }; }
        list.items.push(m[1]); continue;
      }
      if (list) flush();
      para.push(line.trim());
    }
    flush();
    return out.join("");
  }

  // ------------------------------------------------------------------ the Rosetta card
  const ROWS = [["HEB", "Hebrew", "heb"], ["GRK", "Greek", "grk"], ["LAT", "Latin", "lat"], ["ENG", "English", "eng"]];

  function splitAnswer(text) {
    const rows = {};
    const lines = text.split("\n");
    let i = 0;
    while (i < lines.length && (lines[i].trim() === "" || /^\s*(HEB|GRK|LAT|ENG)\s*:/.test(lines[i]))) {
      const m = /^\s*(HEB|GRK|LAT|ENG)\s*:\s*(.*)$/.exec(lines[i]);
      if (m) rows[m[1]] = m[2].replace(/^[*_]+|[*_]+$/g, "").trim();
      i++;
    }
    return { rows, rest: lines.slice(i).join("\n") };
  }

  function rosettaHTML(rows, known, pending) {
    const shown = pending || Object.keys(rows).length ? ROWS : ROWS.filter(([key]) => rows[key] || known[key]);
    return `<div class="rosetta" role="table" aria-label="The word in four languages">${shown.map(([key, label, cls]) => {
      let cell = rows[key];
      if (!cell && known[key]) cell = known[key];
      const parts = (cell || "").split("|").map((s) => s.trim());
      const [word, a, b] = parts;
      const tl = key === "LAT" || key === "ENG" ? "" : a;
      const gl = key === "LAT" ? a : key === "ENG" ? "" : b;
      const body = cell
        ? `<span class="r-word ${cls}" lang="${cls === "heb" ? "he" : cls === "grk" ? "grc" : cls === "lat" ? "la" : "en"}">${esc(word)}</span>` +
          (tl ? `<span class="r-tl">${esc(tl)}</span>` : "") + (gl ? `<span class="r-gl">${esc(gl)}</span>` : "")
        : `<span class="r-wait">${pending ? "…" : "—"}</span>`;
      return `<div class="r-row" role="row"><span class="r-lang" role="rowheader">${label}</span><span class="r-cell" role="cell">${body}</span></div>`;
    }).join("")}</div>`;
  }

  // ------------------------------------------------------------------ model calls (streaming)
  async function stream(system, messages, onText, signal) {
    const key = (ai.keys[ai.provider] || "").trim();
    let res;
    if (ai.provider === "claude") {
      res = await fetch("https://api.anthropic.com/v1/messages", {
        method: "POST", signal,
        headers: {
          "content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01",
          "anthropic-dangerous-direct-browser-access": "true",
        },
        body: JSON.stringify({ model: model(), max_tokens: 2000, system, messages, stream: true }),
      });
    } else {
      res = await fetch("https://api.openai.com/v1/chat/completions", {
        method: "POST", signal,
        headers: { "content-type": "application/json", authorization: "Bearer " + key },
        body: JSON.stringify({ model: model(), max_completion_tokens: 2000, stream: true,
          messages: [{ role: "system", content: system }, ...messages] }),
      });
    }
    if (!res.ok) {
      let detail = "";
      try { const j = await res.json(); detail = (j.error && (j.error.message || j.error.type)) || ""; } catch (e) { /* not JSON */ }
      const err = new Error(detail || res.statusText);
      err.status = res.status;
      throw err;
    }
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = "", full = "";
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let nl;
      while ((nl = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, nl).trim();
        buf = buf.slice(nl + 1);
        if (!line.startsWith("data:")) continue;
        const data = line.slice(5).trim();
        if (data === "[DONE]") continue;
        let j;
        try { j = JSON.parse(data); } catch (e) { continue; }
        let piece = "";
        if (ai.provider === "claude") {
          if (j.type === "content_block_delta" && j.delta && j.delta.type === "text_delta") piece = j.delta.text;
          if (j.type === "error") throw new Error(j.error && j.error.message);
        } else piece = (j.choices && j.choices[0] && j.choices[0].delta && j.choices[0].delta.content) || "";
        if (piece) { full += piece; onText(full); }
      }
    }
    return full;
  }

  function errorText(e) {
    const who = PROVIDERS[ai.provider].name;
    if (e.status === 401 || e.status === 403) return `${who} rejected the API key. Check the key under Display → AI companion.`;
    if (e.status === 404) return `${who} doesn't recognize the model “${model()}”. Change it under Display → AI companion.`;
    if (e.status === 429) return `${who} says you've hit a rate or spending limit. Wait a moment, or check your account.`;
    if (e.status) return `${who} returned an error: ${e.message}`;
    return `This page couldn't reach ${who}. Check your connection, or use “Open in ${who}” below instead.`;
  }

  // ------------------------------------------------------------------ sessions
  let session = null;  // { system, messages, known, kind, abort }

  async function start(kind, ctx) {
    if (session && session.abort) session.abort.abort();
    const guide = fill(await prompt("guide"), { book_codes: AdFontes.bookCodes() });
    const userPrompt = fill(await prompt(kind), Object.assign({ trail: trailText() }, ctx.vars));
    session = { system: guide, messages: [{ role: "user", content: userPrompt }], known: ctx.known || {}, kind, abort: null, finished: [] };
    addTrail({ ref: ctx.ref, label: ctx.label, href: ctx.href });
    render();
    if (hasKey()) run();
  }

  async function run() {
    const s = session;
    s.abort = new AbortController();
    s.pending = "";
    s.error = "";
    render();
    try {
      const answer = await stream(s.system, s.messages, (t) => { s.pending = t; schedule(); }, s.abort.signal);
      s.messages.push({ role: "assistant", content: answer });
      s.pending = null;
    } catch (e) {
      if (e.name === "AbortError") return;
      s.error = errorText(e);
      s.pending = null;
      if (s.messages[s.messages.length - 1].role === "user" && s.messages.length > 1) s.messages.pop();
    }
    if (session === s) render();
  }

  let raf = 0;
  function schedule() { if (!raf) raf = requestAnimationFrame(() => { raf = 0; render(); }); }

  function render() {
    const box = $("#companion");
    if (!box || !session) return;
    const s = session;
    const answers = s.messages.filter((m) => m.role === "assistant").map((m) => m.content);
    const first = answers.length ? answers[0] : (s.pending != null && s.messages.length === 1 ? s.pending : "");
    const parts = [];

    if (s.kind === "word") {
      const { rows, rest } = splitAnswer(first || "");
      parts.push(rosettaHTML(rows, s.known, hasKey() && !answers.length && !s.error));
      if (rest.trim()) parts.push(`<div class="ai-text">${markdown(rest)}</div>`);
    } else if (first) {
      parts.push(`<div class="ai-text">${markdown(first)}</div>`);
    }

    // follow-up conversation
    s.messages.slice(1).forEach((m, i) => {
      if (m.role === "user") parts.push(`<div class="q">${esc(m.content)}</div>`);
      else if (i > 0) parts.push(`<div class="ai-text">${markdown(m.content)}</div>`);
    });
    if (s.pending != null && s.messages.length > 1) parts.push(`<div class="ai-text">${markdown(s.pending) || '<p class="study-hint">Thinking…</p>'}</div>`);
    if (s.pending != null && s.messages.length === 1 && !first) parts.push(`<p class="study-hint">${PROVIDERS[ai.provider].name} is reading the verse…</p>`);
    if (s.error) parts.push(`<p class="ai-error" role="alert">${esc(s.error)}</p>`);

    if (hasKey()) {
      const busy = s.pending != null;
      parts.push(`<form class="ask" id="askForm">
        <label class="sr" for="askInput">Ask a follow-up question</label>
        <textarea id="askInput" rows="2" placeholder="Ask about this word, this verse, or where it leads…" ${busy ? "disabled" : ""}></textarea>
        <button class="btn primary" type="submit" ${busy ? "disabled" : ""}>Ask</button>
      </form>`);
    } else {
      const who = PROVIDERS[ai.provider].name;
      parts.push(`<div class="no-key">
        <p>Open this study in your own AI with the guiding prompt filled in, or add an API key under Display to see answers here.</p>
        <div class="row">
          <button class="btn primary" data-open="claude">Open in Claude</button>
          <button class="btn" data-open="openai">Open in ChatGPT</button>
          <button class="btn" data-copy>Copy prompt</button>
        </div>
        <p class="fine-print" id="copyNote" aria-live="polite"></p>
      </div>`);
      void who;
    }
    parts.push(trailHTML());

    const atBottom = box.parentElement && box.closest("#study") && (box.closest("#study").scrollHeight - box.closest("#study").scrollTop - box.closest("#study").clientHeight < 40);
    box.innerHTML = parts.join("");
    if (atBottom && s.messages.length > 1) box.closest("#study").scrollTop = box.closest("#study").scrollHeight;
  }

  function fullPromptText() {
    return session.system + "\n\n---\n\n" + session.messages[0].content;
  }

  async function copy(text) {
    try { await navigator.clipboard.writeText(text); return true; } catch (e) { return false; }
  }

  function bind() {
    document.addEventListener("submit", (e) => {
      if (e.target.id !== "askForm") return;
      e.preventDefault();
      const q = $("#askInput").value.trim();
      if (!q || !session) return;
      session.messages.push({ role: "user", content: q });
      run();
    });
    document.addEventListener("keydown", (e) => {
      if (e.target.id === "askInput" && e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("#askForm").requestSubmit(); }
    });
    document.addEventListener("click", async (e) => {
      const open = e.target.closest("[data-open]");
      if (open && session) {
        const text = fullPromptText();
        const copied = await copy(text);
        const p = PROVIDERS[open.dataset.open];
        window.open(p.openUrl + encodeURIComponent(text.length > 7000 ? session.messages[0].content : text), "_blank", "noopener");
        const note = $("#copyNote");
        if (note) note.textContent = copied ? `The full prompt is also on your clipboard; paste it into ${p.name} if it didn't fill in.` : "";
      }
      if (e.target.closest("[data-copy]") && session) {
        const ok = await copy(fullPromptText());
        const note = $("#copyNote");
        if (note) note.textContent = ok ? "Prompt copied. Paste it into Claude or ChatGPT." : "Your browser blocked copying.";
      }
    });

    // settings fieldset
    const prov = document.querySelectorAll("[data-ai-provider]");
    const keyIn = $("#aiKey"), modelIn = $("#aiModel");
    const sync = () => {
      prov.forEach((r) => { r.checked = r.value === ai.provider; });
      keyIn.value = ai.keys[ai.provider] || "";
      modelIn.value = ai.models[ai.provider] || "";
      modelIn.placeholder = PROVIDERS[ai.provider].defaultModel;
      $("#aiKeyLabel").textContent = ai.provider === "claude" ? "Anthropic API key" : "OpenAI API key";
    };
    prov.forEach((r) => r.addEventListener("change", () => { ai.provider = r.value; saveAI(); sync(); render(); }));
    keyIn.addEventListener("input", () => { ai.keys[ai.provider] = keyIn.value.trim(); saveAI(); render(); });
    modelIn.addEventListener("input", () => { ai.models[ai.provider] = modelIn.value.trim(); saveAI(); });
    $("#settingsBtn").addEventListener("click", sync);
    sync();
  }

  window.Companion = {
    word: (ctx) => start("word", ctx),
    verse: (ctx) => start("verse", ctx),
    stop() { if (session && session.abort) session.abort.abort(); session = null; },
    hasKey,
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", bind); else bind();
})();
