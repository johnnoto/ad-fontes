"""Canonical book table for Ad Fontes.

Columns:
  code     STEPBible book code (used everywhere internally and in URLs)
  name     English display name
  orig     Name in the original language (Hebrew for OT, Greek for NT/deuterocanon)
  section  'ot' | 'dc' (deuterocanon) | 'nt'
  swete    file stem in jtauber/lxx-swete (None = no LXX)
  eng      book name used in the scrollmapper English CSVs
  sefaria  book title in Sefaria's export (OT only)
"""

BOOKS = [
    # code   name               orig                     section swete       eng                     sefaria
    ("Gen", "Genesis",          "בְּרֵאשִׁית",              "ot", "01.Gen", "Genesis",              "Genesis"),
    ("Exo", "Exodus",           "שְׁמוֹת",                 "ot", "02.Exo", "Exodus",               "Exodus"),
    ("Lev", "Leviticus",        "וַיִּקְרָא",               "ot", "03.Lev", "Leviticus",            "Leviticus"),
    ("Num", "Numbers",          "בְּמִדְבַּר",              "ot", "04.Num", "Numbers",              "Numbers"),
    ("Deu", "Deuteronomy",      "דְּבָרִים",               "ot", "05.Deu", "Deuteronomy",          "Deuteronomy"),
    ("Jos", "Joshua",           "יְהוֹשֻׁעַ",               "ot", "06.Jos", "Joshua",               "Joshua"),
    ("Jdg", "Judges",           "שׁוֹפְטִים",              "ot", "07.Jdg", "Judges",               "Judges"),
    ("Rut", "Ruth",             "רוּת",                  "ot", "08.Rut", "Ruth",                 "Ruth"),
    ("1Sa", "1 Samuel",         "שְׁמוּאֵל א",             "ot", "09.1Sa", "I Samuel",             "I Samuel"),
    ("2Sa", "2 Samuel",         "שְׁמוּאֵל ב",             "ot", "10.2Sa", "II Samuel",            "II Samuel"),
    ("1Ki", "1 Kings",          "מְלָכִים א",              "ot", "11.1Ki", "I Kings",              "I Kings"),
    ("2Ki", "2 Kings",          "מְלָכִים ב",              "ot", "12.2Ki", "II Kings",             "II Kings"),
    ("1Ch", "1 Chronicles",     "דִּבְרֵי הַיָּמִים א",       "ot", "13.1Ch", "I Chronicles",         "I Chronicles"),
    ("2Ch", "2 Chronicles",     "דִּבְרֵי הַיָּמִים ב",       "ot", "14.2Ch", "II Chronicles",        "II Chronicles"),
    ("Ezr", "Ezra",             "עֶזְרָא",                "ot", "16.Ezr", "Ezra",                 "Ezra"),
    ("Neh", "Nehemiah",         "נְחֶמְיָה",               "ot", "17.Neh", "Nehemiah",             "Nehemiah"),
    ("Est", "Esther",           "אֶסְתֵּר",                "ot", "26.Est", "Esther",               "Esther"),
    ("Job", "Job",              "אִיּוֹב",                 "ot", "22.Job", "Job",                  "Job"),
    ("Psa", "Psalms",           "תְּהִלִּים",               "ot", "18.Psa", "Psalms",               "Psalms"),
    ("Pro", "Proverbs",         "מִשְׁלֵי",                "ot", "19.Pro", "Proverbs",             "Proverbs"),
    ("Ecc", "Ecclesiastes",     "קֹהֶלֶת",                "ot", "20.Ecc", "Ecclesiastes",         "Ecclesiastes"),
    ("Sng", "Song of Songs",    "שִׁיר הַשִּׁירִים",          "ot", "21.Sol", "Song of Solomon",      "Song of Songs"),
    ("Isa", "Isaiah",           "יְשַׁעְיָהוּ",              "ot", "42.Isa", "Isaiah",               "Isaiah"),
    ("Jer", "Jeremiah",         "יִרְמְיָהוּ",              "ot", "43.Jer", "Jeremiah",             "Jeremiah"),
    ("Lam", "Lamentations",     "אֵיכָה",                 "ot", "45.Lam", "Lamentations",         "Lamentations"),
    ("Ezk", "Ezekiel",          "יְחֶזְקֵאל",               "ot", "47.Eze", "Ezekiel",              "Ezekiel"),
    ("Dan", "Daniel",           "דָּנִיֵּאל",               "ot", "49.Dat", "Daniel",               "Daniel"),
    ("Hos", "Hosea",            "הוֹשֵׁעַ",                "ot", "30.Hos", "Hosea",                "Hosea"),
    ("Jol", "Joel",             "יוֹאֵל",                 "ot", "33.Joe", "Joel",                 "Joel"),
    ("Amo", "Amos",             "עָמוֹס",                 "ot", "31.Amo", "Amos",                 "Amos"),
    ("Oba", "Obadiah",          "עֹבַדְיָה",               "ot", "34.Oba", "Obadiah",              "Obadiah"),
    ("Jon", "Jonah",            "יוֹנָה",                 "ot", "35.Jon", "Jonah",                "Jonah"),
    ("Mic", "Micah",            "מִיכָה",                 "ot", "32.Mic", "Micah",                "Micah"),
    ("Nam", "Nahum",            "נַחוּם",                 "ot", "36.Nah", "Nahum",                "Nahum"),
    ("Hab", "Habakkuk",         "חֲבַקּוּק",               "ot", "37.Hab", "Habakkuk",             "Habakkuk"),
    ("Zep", "Zephaniah",        "צְפַנְיָה",               "ot", "38.Zep", "Zephaniah",            "Zephaniah"),
    ("Hag", "Haggai",           "חַגַּי",                  "ot", "39.Hag", "Haggai",               "Haggai"),
    ("Zec", "Zechariah",        "זְכַרְיָה",               "ot", "40.Zec", "Zechariah",            "Zechariah"),
    ("Mal", "Malachi",          "מַלְאָכִי",               "ot", "41.Mal", "Malachi",              "Malachi"),
    # Deuterocanon: Septuagint Greek is the primary text
    ("Tob", "Tobit",            "Τωβιτ",                 "dc", "28.Tob", "Tobit",                None),
    ("Jdt", "Judith",           "Ιουδιθ",                "dc", "27.Jdt", "Judith",               None),
    ("Wis", "Wisdom",           "Σοφία Σαλωμῶνος",        "dc", "23.Wis", "Wisdom",               None),
    ("Sir", "Sirach",           "Σοφία Σειράχ",           "dc", "25.Sir", "Sirach",               None),
    ("Bar", "Baruch",           "Βαρούχ",                "dc", "44.Bar", "Baruch",               None),
    ("1Ma", "1 Maccabees",      "Μακκαβαίων Α΄",          "dc", "54.1Ma", "I Maccabees",          None),
    ("2Ma", "2 Maccabees",      "Μακκαβαίων Β΄",          "dc", "55.2Ma", "II Maccabees",         None),
    # New Testament (Textus Receptus)
    ("Mat", "Matthew",          "Κατὰ Ματθαῖον",          "nt", None, "Matthew",                  None),
    ("Mrk", "Mark",             "Κατὰ Μᾶρκον",            "nt", None, "Mark",                     None),
    ("Luk", "Luke",             "Κατὰ Λουκᾶν",            "nt", None, "Luke",                     None),
    ("Jhn", "John",             "Κατὰ Ἰωάννην",           "nt", None, "John",                     None),
    ("Act", "Acts",             "Πράξεις",               "nt", None, "Acts",                     None),
    ("Rom", "Romans",           "Πρὸς Ῥωμαίους",          "nt", None, "Romans",                   None),
    ("1Co", "1 Corinthians",    "Πρὸς Κορινθίους Α΄",      "nt", None, "I Corinthians",            None),
    ("2Co", "2 Corinthians",    "Πρὸς Κορινθίους Β΄",      "nt", None, "II Corinthians",           None),
    ("Gal", "Galatians",        "Πρὸς Γαλάτας",           "nt", None, "Galatians",                None),
    ("Eph", "Ephesians",        "Πρὸς Ἐφεσίους",          "nt", None, "Ephesians",                None),
    ("Php", "Philippians",      "Πρὸς Φιλιππησίους",      "nt", None, "Philippians",              None),
    ("Col", "Colossians",       "Πρὸς Κολοσσαεῖς",        "nt", None, "Colossians",               None),
    ("1Th", "1 Thessalonians",  "Πρὸς Θεσσαλονικεῖς Α΄",   "nt", None, "I Thessalonians",          None),
    ("2Th", "2 Thessalonians",  "Πρὸς Θεσσαλονικεῖς Β΄",   "nt", None, "II Thessalonians",         None),
    ("1Ti", "1 Timothy",        "Πρὸς Τιμόθεον Α΄",       "nt", None, "I Timothy",                None),
    ("2Ti", "2 Timothy",        "Πρὸς Τιμόθεον Β΄",       "nt", None, "II Timothy",               None),
    ("Tit", "Titus",            "Πρὸς Τίτον",             "nt", None, "Titus",                    None),
    ("Phm", "Philemon",         "Πρὸς Φιλήμονα",          "nt", None, "Philemon",                 None),
    ("Heb", "Hebrews",          "Πρὸς Ἑβραίους",          "nt", None, "Hebrews",                  None),
    ("Jas", "James",            "Ἰακώβου",               "nt", None, "James",                    None),
    ("1Pe", "1 Peter",          "Πέτρου Α΄",              "nt", None, "I Peter",                  None),
    ("2Pe", "2 Peter",          "Πέτρου Β΄",              "nt", None, "II Peter",                 None),
    ("1Jn", "1 John",           "Ἰωάννου Α΄",             "nt", None, "I John",                   None),
    ("2Jn", "2 John",           "Ἰωάννου Β΄",             "nt", None, "II John",                  None),
    ("3Jn", "3 John",           "Ἰωάννου Γ΄",             "nt", None, "III John",                 None),
    ("Jud", "Jude",             "Ἰούδα",                 "nt", None, "Jude",                     None),
    ("Rev", "Revelation",       "Ἀποκάλυψις Ἰωάννου",     "nt", None, "Revelation of John",       None),
]

BY_CODE = {b[0]: b for b in BOOKS}
