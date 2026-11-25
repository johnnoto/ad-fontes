/* Plain-English decoding of morphology codes.
   Hebrew: OpenScriptures (OSHB) scheme as used by STEPBible TAHOT, e.g. "HVqp3ms", "HR/Ncfsa".
   Greek: Robinson scheme as used by STEPBible TAGNT, e.g. "V-AAI-3S", "N-GSM". */
(function () {
  const GENDER = { m: "masculine", f: "feminine", b: "common gender", c: "common gender", n: "neuter" };
  const NUMBER = { s: "singular", p: "plural", d: "dual" };
  const STATE = { a: "absolute", c: "construct", d: "determined" };
  const PERSON = { 1: "1st person", 2: "2nd person", 3: "3rd person" };

  const HEB_STEM = {
    q: "Qal", N: "Niphal", p: "Piel", P: "Pual", h: "Hiphil", H: "Hophal", t: "Hithpael", o: "Polel", O: "Polal",
    r: "Hithpolel", m: "Poel", M: "Poal", k: "Palel", K: "Pulal", Q: "Qal passive", l: "Pilpel", L: "Polpal",
    f: "Hithpalpel", D: "Nithpael", j: "Pealal", i: "Pilel", u: "Hothpaal", c: "Tiphil", v: "Hishtaphel",
    w: "Nithpalel", y: "Nithpoel", z: "Hithpoel",
  };
  const ARC_STEM = {
    q: "Peal", Q: "Peil", u: "Hithpeel", p: "Pael", P: "Ithpaal", M: "Hithpaal", a: "Aphel", h: "Haphel",
    s: "Saphel", e: "Shaphel", H: "Hophal", i: "Ithpeel", t: "Hishtaphel", v: "Ishtaphel", w: "Hithaphel",
    o: "Polel", z: "Ithpoel", r: "Hithpolel", f: "Hithpalpel", b: "Hephal", c: "Tiphel", m: "Poel", l: "Shaphel",
  };
  const HEB_VTYPE = {
    p: "perfect", q: "sequential perfect (weqatal)", i: "imperfect", w: "sequential imperfect (wayyiqtol)",
    h: "cohortative", j: "jussive", v: "imperative", r: "participle", s: "passive participle",
    a: "infinitive absolute", c: "infinitive construct",
  };
  const PARTICLE = {
    a: "affirmation", d: "definite article", e: "exhortation", i: "interrogative", j: "interjection",
    m: "demonstrative", n: "negative", o: "direct object marker", r: "relative",
  };
  const PRON = { d: "demonstrative", f: "indefinite", i: "interrogative", p: "personal", r: "relative" };
  const SUFFIX = { d: "directional he", h: "paragogic he", n: "paragogic nun", p: "pronominal suffix" };
  const ADJ = { a: "adjective", c: "cardinal number", g: "gentilic", o: "ordinal number" };
  const NOUN = { c: "noun", g: "gentilic noun", p: "proper noun", x: "noun" };

  function pgn(s) {
    const out = [];
    for (const ch of s) {
      if (PERSON[ch]) out.push(PERSON[ch]);
      else if (GENDER[ch]) out.push(GENDER[ch]);
      else if (NUMBER[ch]) out.push(NUMBER[ch]);
    }
    return out;
  }

  function hebSegment(seg, lang) {
    const pos = seg[0], rest = seg.slice(1);
    switch (pos) {
      case "V": {
        const stems = lang === "A" ? ARC_STEM : HEB_STEM;
        const stem = stems[rest[0]] || rest[0];
        const vt = rest[1];
        const parts = [stem, HEB_VTYPE[vt] || vt];
        const tail = rest.slice(2);
        if (vt === "r" || vt === "s") {
          if (GENDER[tail[0]]) parts.push(GENDER[tail[0]]);
          if (NUMBER[tail[1]]) parts.push(NUMBER[tail[1]]);
          if (STATE[tail[2]]) parts.push(STATE[tail[2]]);
        } else parts.push(...pgn(tail));
        return "Verb: " + parts.filter(Boolean).join(", ");
      }
      case "N": {
        const parts = [NOUN[rest[0]] || "noun"];
        if (rest[0] !== "p") {
          if (GENDER[rest[1]]) parts.push(GENDER[rest[1]]);
          if (NUMBER[rest[2]]) parts.push(NUMBER[rest[2]]);
          if (STATE[rest[3]]) parts.push(STATE[rest[3]]);
        } else if (GENDER[rest[1]]) parts.push(rest[1] === "l" ? "place" : GENDER[rest[1]]);
        if (rest[0] === "p" && rest[1] === "l") parts[1] = "place name";
        return cap(parts.join(", "));
      }
      case "A": {
        const parts = [ADJ[rest[0]] || "adjective"];
        if (GENDER[rest[1]]) parts.push(GENDER[rest[1]]);
        if (NUMBER[rest[2]]) parts.push(NUMBER[rest[2]]);
        if (STATE[rest[3]]) parts.push(STATE[rest[3]]);
        return cap(parts.join(", "));
      }
      case "P": return cap([(PRON[rest[0]] || "") + " pronoun", ...pgn(rest.slice(1))].join(", ").trim());
      case "S": return cap([SUFFIX[rest[0]] || "suffix", ...pgn(rest.slice(1))].join(", "));
      case "T": return cap(PARTICLE[rest[0]] ? "particle: " + PARTICLE[rest[0]] : "particle");
      case "R": return rest[0] === "d" ? "Preposition with definite article" : "Preposition";
      case "C": return "Conjunction";
      case "D": return "Adverb";
      default: return seg;
    }
  }

  function hebrew(code) {
    if (!code) return [];
    const lang = code[0] === "A" ? "A" : "H";
    const segs = code.replace(/^[HA]/, "").split("/");
    return segs.map((s) => hebSegment(s, lang)).map((s, i) => (i === 0 && lang === "A" ? s + " (Aramaic)" : s));
  }

  const G_POS = {
    N: "Noun", A: "Adjective", T: "Article", V: "Verb", P: "Personal pronoun", R: "Relative pronoun",
    C: "Reciprocal pronoun", D: "Demonstrative pronoun", K: "Correlative pronoun", I: "Interrogative pronoun",
    X: "Indefinite pronoun", Q: "Correlative or interrogative pronoun", F: "Reflexive pronoun", S: "Possessive pronoun",
  };
  const G_WORD = {
    ADV: "Adverb", CONJ: "Conjunction", COND: "Conditional particle", PRT: "Particle", PREP: "Preposition",
    INJ: "Interjection", ARAM: "Aramaic word", HEB: "Hebrew word", "N-PRI": "Proper noun, indeclinable",
    "A-NUI": "Number, indeclinable", "N-LI": "Letter, indeclinable", "N-OI": "Noun, indeclinable",
  };
  const CASE = { N: "nominative", G: "genitive", D: "dative", A: "accusative", V: "vocative" };
  const G_NUM = { S: "singular", P: "plural" };
  const G_GEN = { M: "masculine", F: "feminine", N: "neuter" };
  const TENSE = { P: "present", I: "imperfect", F: "future", A: "aorist", R: "perfect", L: "pluperfect", X: "no tense" };
  const VOICE = {
    A: "active", M: "middle", P: "passive", E: "middle or passive", D: "middle deponent", O: "passive deponent",
    N: "middle or passive deponent", Q: "impersonal active", X: "no voice",
  };
  const MOOD = { I: "indicative", S: "subjunctive", O: "optative", M: "imperative", N: "infinitive", P: "participle", R: "imperative participle" };
  const G_SUFFIX = { P: "person", L: "location", T: "title", G: "gentilic", C: "comparative", S: "superlative", ATT: "Attic form", ABB: "abbreviated" };

  function cng(s) {
    const out = [];
    if (CASE[s[0]]) out.push(CASE[s[0]]);
    if (G_NUM[s[1]]) out.push(G_NUM[s[1]]);
    if (G_GEN[s[2]]) out.push(G_GEN[s[2]]);
    return out;
  }

  function greek(code) {
    if (!code) return [];
    if (G_WORD[code]) return [G_WORD[code]];
    const parts = code.split("-");
    const pos = parts[0];
    if (G_WORD[pos]) return [G_WORD[pos]];
    if (pos === "V") {
      let t = parts[1] || "";
      let second = "";
      if (/^\d/.test(t)) { second = "second "; t = t.slice(1); }
      const out = [second + (TENSE[t[0]] || t[0]), VOICE[t[1]] || t[1], MOOD[t[2]] || t[2]].filter(Boolean);
      const rest = parts[2] || "";
      if (/^\d/.test(rest)) out.push(PERSON[rest[0]], G_NUM[rest[1]]);
      else if (rest) out.push(...cng(rest));
      return ["Verb: " + out.filter(Boolean).join(", ")];
    }
    const label = G_POS[pos] || pos;
    let rest = parts[1] || "";
    const out = [];
    if (/^[123]/.test(rest)) {
      out.push(PERSON[rest[0]]);
      rest = rest.slice(1);
      if (rest.length === 2) { if (CASE[rest[0]]) out.push(CASE[rest[0]]); if (G_NUM[rest[1]]) out.push(G_NUM[rest[1]]); }
      else out.push(...cng(rest));
    } else out.push(...cng(rest));
    for (const extra of parts.slice(2)) if (G_SUFFIX[extra]) out.push(G_SUFFIX[extra]);
    if (rest === "PRI") return [label + ", indeclinable"];
    return [[label, ...out.filter(Boolean)].join(", ")];
  }

  function cap(s) { return s ? s[0].toUpperCase() + s.slice(1) : s; }

  window.Morph = { hebrew, greek };
})();
