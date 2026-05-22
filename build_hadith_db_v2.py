#!/usr/bin/env python3
"""
Rebuild hadith_DB.csv with ALL available metadata from every source.
Merges: Arabic-only files, Kaggle hadiths (+ narrator join), Thaqalayn, Sanadset samples.
"""
import csv
import os
import re
import json
from pathlib import Path
from collections import Counter

DATA_DIR = Path("/home/heavenly-dev/TermProj/Quran_Hadith_DB/QURAN-NLP/data/hadith")
OUTPUT = Path("/home/heavenly-dev/TermProj/Quran_Hadith_DB/hadith_DB.csv")

# ── Unified schema ──────────────────────────────────────────────
FIELDS = [
    # Identity
    "id",                      # Sequential unique ID
    "hadith_index",            # Number within source book
    "source_book",             # Collection name
    "collection_type",         # Sunni / Shia
    # Chapter / Topic
    "chapter",                 # Chapter heading
    "chapter_no",              # Chapter number
    "topic",                   # Normalized topic
    # Hadith texts
    "text_ar",                 # Full Arabic (sanad + matn)
    "text_en",                 # English translation
    "matn_only_ar",            # Arabic matn (body) only, sans sanad
    # Narrator / Sanad
    "narrator_count",          # Number of narrators in chain
    "chain_indices",           # Narrator index list (kaggle)
    "narrator_names",          # Resolved narrator names
    "narrator_grades",         # Grades of narrators in chain
    "sanad_length",            # Sanad length from Sanadset
    # Source metadata (Kaggle)
    "hadith_id",               # Original ID in source
    "chapter_no",              # Chapter number
    "hadith_no",               # Hadith number within chapter
    # Source metadata (Thaqalayn)
    "volume",                  # Volume number
    "author",                  # Author/compiler
    "translator",              # Translator
    "hadees_number",           # Hadith number in thaqalayn
    "book_name",               # Book within collection
    # Authenticity
    "strength",                # Authenticity grade
]

# Remove duplicate field entries
seen = []
FIELDS = [f for f in FIELDS if not (f in seen or seen.append(f))]

# ── Narrator lookup ─────────────────────────────────────────────
def load_narrators():
    nf = DATA_DIR / "kaggle_rawis.csv"
    narrators = {}
    if nf.exists():
        with open(nf, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for r in reader:
                idx = r.get('scholar_indx', '').strip()
                name = r.get('name', '').strip()
                grade = r.get('grade', '').strip()
                if idx:
                    narrators[idx] = {'name': name, 'grade': grade}
    return narrators

NARRATORS = load_narrators()
print(f"Loaded {len(NARRATORS)} narrators from kaggle_rawis.csv")

# ── Strength / authenticity ─────────────────────────────────────
def strength_of_book(book_name):
    bl = book_name.lower()
    # Arabic names
    if "صحيح البخاري" in book_name or "صحيح مسلم" in book_name: return "Sahih"
    if "سنن أبي داود" in book_name or "سنن ابن ماجه" in book_name: return "Sahih/Da'if"
    if "سُنَن" in book_name: return "Sahih/Hasan"
    # English names
    if "sahih bukhari" in bl: return "Sahih"
    if "sahih muslim" in bl: return "Sahih"
    if "muwatta" in bl: return "Sahih"
    if "tirmidhi" in bl or "jami' al-tirmidhi" in bl: return "Sahih/Hasan"
    if "sunan abu dawud" in bl or "abu dawud" in bl or "abi da'ud" in bl: return "Sahih/Hasan"
    if "sunan al-nasai" in bl or "nasai" in bl or "nasa'i" in bl or "an-nasa'i" in bl: return "Da'if"
    if "sunan ibn maja" in bl or "ibn maja" in bl or "ibn majah" in bl: return "Da'if"
    if "musnad ahmad" in bl or "ahmad ibn" in bl: return "Sahih/Da'if"
    if "sunan al darami" in bl or "darami" in bl: return "Hasan/Da'if"
    return "Varied"

def strength_of_thaqalayn(book_name):
    bl = book_name.lower()
    if "alkafi" in bl or "al-kafi" in bl: return "Sahih (Shia)"
    if "nahj" in bl or "balagha" in bl: return "Sahih (Shia)"
    if "ghayba" in bl: return "Hasan (Shia)"
    if "duafa" in bl: return "Da'if (Shia)"
    return "Varied (Shia)"

# ── Topic classification ────────────────────────────────────────
def classify_topic(chapter_str, source_book=""):
    if not chapter_str:
        return classify_topic_from_book(source_book)
    ch = chapter_str.strip().lower()
    # (same mappings as before)
    if "revelation" in ch or "وحي" in ch: return "Revelation"
    if "faith" in ch or "iman" in ch or "belief" in ch or "إيمان" in ch: return "Aqeedah (Faith)"
    if "prayer" in ch or "صلاة" in ch or "salah" in ch: return "Salah (Prayer)"
    if "fasting" in ch or "صوم" in ch or "sawm" in ch or "ramadan" in ch: return "Fasting"
    if "zakat" in ch or "زكاة" in ch or "charity" in ch: return "Zakat (Charity)"
    if "hajj" in ch or "حج" in ch: return "Hajj (Pilgrimage)"
    if "marriage" in ch or "نكاح" in ch or "divorce" in ch or "طلاق" in ch: return "Marriage & Divorce"
    if "business" in ch or "بيع" in ch or "trade" in ch: return "Business & Trade"
    if "food" in ch or "طعام" in ch or "drink" in ch or "شراب" in ch: return "Food & Drink"
    if "jihad" in ch or "جهاد" in ch: return "Jihad"
    if "knowledge" in ch or "علم" in ch: return "Knowledge"
    if "purification" in ch or "طهارة" in ch or "wudu" in ch: return "Purification"
    if "funeral" in ch or "جنائز" in ch or "death" in ch or "موت" in ch: return "Funerals & Death"
    if "oaths" in ch or "أيمان" in ch or "vows" in ch: return "Oaths & Vows"
    if "hudud" in ch or "حدود" in ch or "punishment" in ch: return "Hudud (Penalties)"
    if "manners" in ch or "أدب" in ch or "etiquette" in ch: return "Manners & Etiquette"
    if "dream" in ch or "رؤيا" in ch: return "Dreams"
    if "medicine" in ch or "طب" in ch or "health" in ch: return "Medicine & Health"
    if "clothing" in ch or "لباس" in ch: return "Clothing & Adornment"
    if "virtues" in ch or "فضائل" in ch: return "Virtues & Merits"
    if "hypocrite" in ch or "نفاق" in ch: return "Hypocrisy"
    if "tafsir" in ch or "quran" in ch or "قرآن" in ch: return "Quran & Tafsir"
    if "eclipses" in ch or "كسوف" in ch: return "Eclipses & Signs"
    if "leadership" in ch or "امارة" in ch: return "Leadership & Rulership"
    if "expedition" in ch or "مغازي" in ch or "غزوة" in ch: return "Expeditions (Maghazi)"
    if "peace" in ch or "صلح" in ch: return "Peace & Treaties"
    if "jizyah" in ch or "جزية" in ch: return "Jizyah & Taxation"
    if "gifts" in ch or "هبة" in ch: return "Gifts"
    if "rain" in ch or "استسقاء" in ch: return "Rain & Drought"
    return classify_topic_from_book(source_book)

def classify_topic_from_book(source_book):
    sb = source_book.lower()
    if "tawhid" in sb: return "Tawheed (Monotheism)"
    if "iman" in sb or "kufr" in sb: return "Aqeedah (Faith)"
    if "intelligence" in sb or "عقل" in sb: return "Intellect & Knowledge"
    if "dua" in sb or "supplication" in sb or "دعاء" in sb: return "Supplication"
    if "zuhd" in sb or "asceticism" in sb: return "Asceticism (Zuhd)"
    if "right" in sb or "huquq" in sb: return "Rights & Duties"
    if "imam" in sb or "rida" in sb or "ولاية" in sb: return "Imamate & Wilayah"
    if "shia" in sb or "شيعة" in sb: return "Shia Identity"
    if "ethic" in sb or "akhlaq" in sb or "khisal" in sb: return "Ethics & Character"
    if "believer" in sb or "مؤمن" in sb: return "Believers"
    if "history" in sb or "تاريخ" in sb: return "History"
    if "balagha" in sb or "eloquence" in sb: return "Sermons & Eloquence"
    if "maani" in sb or "akhbar" in sb or "meanings" in sb: return "Meanings of Reports"
    if "pilgrimage" in sb or "ziyarat" in sb or "زيارة" in sb: return "Pilgrimage (Ziyarat)"
    if "virtues" in sb or "fadail" in sb: return "Virtues & Merits"
    if "sin" in sb or "reward" in sb or "ثواب" in sb: return "Rewards & Punishments"
    if "occultation" in sb or "ghayba" in sb: return "Occultation (Ghayba)"
    if "quran" in sb: return "Quran & Tafsir"
    # Arabic book topic words
    if "صلاة" in sb or "salah" in sb: return "Salah (Prayer)"
    if "زكاة" in sb or "zakat" in sb: return "Zakat (Charity)"
    if "صوم" in sb or "صيام" in sb: return "Fasting"
    if "حج" in sb: return "Hajj (Pilgrimage)"
    if "نكاح" in sb or "طلاق" in sb: return "Marriage & Divorce"
    if "جهاد" in sb: return "Jihad"
    if "طهارة" in sb: return "Purification"
    if "جنائز" in sb: return "Funerals & Death"
    if "بيوع" in sb or "تجارة" in sb: return "Business & Trade"
    if "أطعمة" in sb or "طعام" in sb or "شراب" in sb: return "Food & Drink"
    if "حدود" in sb: return "Hudud (Penalties)"
    if "أدب" in sb: return "Manners & Etiquette"
    if "طب" in sb: return "Medicine & Health"
    if "لباس" in sb: return "Clothing & Adornment"
    if "فضائل" in sb: return "Virtues & Merits"
    if "تفسير" in sb: return "Quran & Tafsir"
    if "فتن" in sb: return "Trials & Tribulations"
    if "أيمان" in sb or "نذور" in sb: return "Oaths & Vows"
    if "مغازي" in sb or "سير" in sb: return "Expeditions (Maghazi)"
    if "رؤيا" in sb or "رؤية" in sb: return "Dreams"
    return "General"

# ── Extract sanad count from Arabic text ──────────────────────
def count_narrators(text_ar):
    if not text_ar:
        return 0
    count = len(re.findall(r'حَدَّثَنَا|حَدَّثَنِي|أَخْبَرَنَا|أَخْبَرَنِي|سَمِعْتُ|أَنْبَأَنَا|أَنْبَأَنِي', text_ar))
    return count

def extract_matn_and_count(text_ar):
    """Try to separate sanad from matn and count narrators."""
    if not text_ar:
        return "", 0
    narrator_count = count_narrators(text_ar)
    # Try to find the matn - it's usually after the last نَّ or after the chain
    # The matn typically starts with a direct quote marker or after last narrator reaches the Prophet (SAW)
    # Simple heuristic: remove up to the last occurrence of narrator transition markers
    matn = text_ar
    # Find the last clear transition pattern before the actual hadith text
    patterns = [
        r'عَنِ النَّبِيِّ صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ قَالَ',
        r'عَنْ رَسُولِ اللَّهِ صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ قَالَ',
        r'أَنَّ رَسُولَ اللَّهِ صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ قَالَ',
        r'أَنَّ النَّبِيَّ صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ قَالَ',
        r'عَنِ النَّبِيِّ صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ أَنَّهُ قَالَ',
        r'يَقُولُ سَمِعْتُ رَسُولَ اللَّهِ صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ يَقُولُ',
        r'سَمِعْتُ رَسُولَ اللَّهِ صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ يَقُولُ',
    ]
    for p in patterns:
        match = re.search(p, text_ar)
        if match:
            matn = text_ar[match.start():]
            break
    return matn, narrator_count

# ── Parse Arabic-only CSV ──────────────────────────────────────
def parse_arabic_only(filepath):
    book_name = filepath.stem
    source = re.sub(r'\s+Without_Tashkel', '', book_name)
    strength = strength_of_book(source)
    topic = classify_topic("", source)

    rows = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        header = next(reader, None)
        for i, row in enumerate(reader, 1):
            if not row:
                continue
            text_ar = row[0].strip()
            matn, narr_count = extract_matn_and_count(text_ar)
            rows.append({
                'source_book': source,
                'collection_type': 'Sunni',
                'chapter': '',
                'chapter_no': '',
                'topic': topic,
                'text_ar': text_ar,
                'text_en': '',
                'matn_only_ar': matn,
                'narrator_count': narr_count,
                'hadith_index': i,
                'strength': strength,
            })
    return rows

# ── Parse Kaggle hadiths ───────────────────────────────────────
def parse_kaggle(filepath):
    rows = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, 1):
            source = row.get('source', '').strip()
            chapter = row.get('chapter', '').strip()
            chapter_no = row.get('chapter_no', '').strip()
            hadith_no = row.get('hadith_no', '').strip()
            hadith_id = row.get('hadith_id', '').strip()
            chain_indx = row.get('chain_indx', '').strip()
            text_ar = row.get('text_ar', '').strip()
            text_en = row.get('text_en', '').strip()

            topic = classify_topic(chapter, source)
            strength = strength_of_book(source)
            matn, narr_count = extract_matn_and_count(text_ar)

            # Resolve narrator chain
            indices = [x.strip() for x in chain_indx.split(',') if x.strip()]
            narr_names = []
            narr_grades = []
            for idx in indices:
                info = NARRATORS.get(idx)
                if info:
                    narr_names.append(info['name'][:80])
                    narr_grades.append(info['grade'])
                else:
                    narr_names.append(f"narrator_{idx}")
                    narr_grades.append("")

            rows.append({
                'source_book': source,
                'collection_type': 'Sunni',
                'chapter': chapter,
                'chapter_no': chapter_no,
                'topic': topic,
                'text_ar': text_ar,
                'text_en': text_en,
                'matn_only_ar': matn,
                'narrator_count': narr_count,
                'chain_indices': chain_indx,
                'narrator_names': ' ; '.join(narr_names),
                'narrator_grades': ' ; '.join(narr_grades),
                'hadith_index': i,
                'hadith_id': hadith_id,
                'hadith_no': hadith_no,
                'strength': strength,
            })
    return rows

# ── Parse Thaqalayn ────────────────────────────────────────────
def parse_thaqalayn(filepath):
    book_name = filepath.stem
    strength = strength_of_thaqalayn(book_name)
    topic = classify_topic("", book_name)

    rows = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, 1):
            hadees_ar = row.get('hadees_arabic', '').strip()
            hadees_en = row.get('hadees_english', '').strip()
            book_info = row.get('book', '').strip()
            chapter_info = row.get('chapter', '').strip()
            hadees_num = row.get('hadees_number', '').strip()
            vol = row.get('volume', '').strip()
            author = row.get('author', '').strip()
            translator = row.get('translator', '').strip()
            title = row.get('title', '').strip()
            title_en = row.get('title_en', '').strip()

            chapter_str = f"{book_info} | {chapter_info}" if book_info and chapter_info else (book_info or chapter_info)
            matn, narr_count = extract_matn_and_count(hadees_ar)

            rows.append({
                'source_book': book_name,
                'collection_type': 'Shia',
                'chapter': chapter_str,
                'chapter_no': '',
                'topic': topic,
                'text_ar': hadees_ar,
                'text_en': hadees_en,
                'matn_only_ar': matn,
                'narrator_count': narr_count,
                'hadith_index': i,
                'volume': vol,
                'author': author,
                'translator': translator,
                'hadees_number': hadees_num,
                'book_name': book_info,
                'strength': strength,
            })
    return rows

# ── Parse Sanadset samples ─────────────────────────────────────
def parse_sanadset(dirpath):
    rows = []
    fp = dirpath / "hadith_samples.csv"
    tfp = dirpath / "translated_samples.csv"
    if not fp.exists():
        return rows
    # Read translated for English
    trans_map = {}
    if tfp.exists():
        with open(tfp, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for r in reader:
                hid = r.get('Num_hadith', '').strip()
                matn_en = r.get('Matn', '').strip()
                if hid:
                    trans_map[hid] = matn_en

    with open(fp, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, 1):
            book = row.get('Book', '').strip()
            num_h = row.get('Num_hadith', '').strip()
            matn = row.get('Matn', '').strip()
            sanad = row.get('Sanad', '').strip()
            sanad_len = row.get('Sanad_Length', '').strip()
            hadith_text = row.get('Hadith', '').strip()

            text_en = trans_map.get(num_h, matn)

            rows.append({
                'source_book': book,
                'collection_type': 'Sunni',
                'chapter': '',
                'chapter_no': '',
                'topic': classify_topic("", book),
                'text_ar': hadith_text,
                'text_en': text_en,
                'matn_only_ar': matn,
                'narrator_count': int(sanad_len) if sanad_len.isdigit() else 0,
                'hadith_index': i,
                'hadith_no': num_h,
                'sanad_length': sanad_len,
                'strength': strength_of_book(book),
            })
    return rows

# ── Arabic text normalization for matching ─────────────────────
def normalize_ar_for_match(text):
    """Normalize Arabic text: strip tashkeel, unify letters, collapse whitespace."""
    t = text
    t = re.sub(r'[\u064B-\u065F\u0610-\u061A\u06D6-\u06ED]', '', t)  # tashkeel
    t = re.sub(r'[آأإٱ]', 'ا', t)  # alef variants → ا
    t = re.sub(r'[ى]', 'ي', t)     # alif maqsura → ya
    t = re.sub(r'[ة]', 'ه', t)     # ta marbuta → ha
    t = re.sub(r'[ـ]', '', t)      # tatweel
    # Remove Arabic punctuation
    t = re.sub(r'[\u0600-\u060C\u060D-\u061B\u061E-\u061F\u066A-\u066D]', ' ', t)
    # Keep only Arabic letter chars and spaces
    t = re.sub(r'[^\s\u0621-\u064A\u0671-\u06D5]', ' ', t)
    t = re.sub(r'[\s]+', ' ', t).strip()
    return t

def fill_english_from_kaggle(all_rows):
    """Post-processing: match Arabic-only rows against Kaggle rows to fill English.

    Uses exact normalized-text matching first, then falls back to tail (suffix)
    matching for entries where the sanad differs but the matn is the same.
    """
    # Map Arabic file names to their Kaggle source counterparts
    arabic_to_kaggle_src = {
        'Sahih Bukhari': ['Sahih Bukhari'],
        'Sahih Muslim': ['Sahih Muslim'],
        'Sunan Abu Dawud': ["Sunan Abi Da'ud"],
        'Sunan Ibn Maja': ['Sunan Ibn Majah'],
        'Sunan al Tirmidhi': ["Jami' al-Tirmidhi"],
        'Sunan al-Nasai': ["Sunan an-Nasa'i"],
    }

    kaggle_source_names = set()
    for names in arabic_to_kaggle_src.values():
        for n in names:
            kaggle_source_names.add(n)

    def _is_kaggle_source(src):
        s = src.lower().replace("'", '').replace(' ', '')
        return any(
            s == ks.lower().replace("'", '').replace(' ', '')
            for ks in kaggle_source_names
        )

    # Build two lookup maps from Kaggle rows:
    #   exact_map: normalized_full_text -> english
    #   tail_map:  suffix_keys (by length) -> english
    exact_map = {}
    tail_map = {}  # key format: "len:suffix"
    TAIL_LENGTHS = [200, 150, 120, 100, 80]

    for r in all_rows:
        src = r.get('source_book', '')
        en = r.get('text_en', '')
        ar = r.get('text_ar', '')
        if not _is_kaggle_source(src) or not ar or not en:
            continue
        norm = normalize_ar_for_match(ar)
        if not norm:
            continue
        # Exact match key
        if norm not in exact_map:
            exact_map[norm] = en
        # Tail fallback keys
        for tlen in TAIL_LENGTHS:
            if len(norm) >= tlen:
                key = f"{tlen}:{norm[-tlen:]}"
                if key not in tail_map:
                    tail_map[key] = en
            else:
                # For short texts, use the full text as tail key
                key = f"full:{norm}"
                if key not in tail_map:
                    tail_map[key] = en

    print(f"Built Kaggle exact lookup: {len(exact_map)} | tail lookup: {len(tail_map)}")

    # Fill English for Arabic-only rows
    filled_exact = 0
    filled_tail = 0
    skip_books = set(arabic_to_kaggle_src.keys())

    for r in all_rows:
        if r.get('text_en', '') or not r.get('text_ar', ''):
            continue
        src = r.get('source_book', '')
        if src not in skip_books:
            continue

        norm = normalize_ar_for_match(r['text_ar'])
        if not norm:
            continue

        # 1) Exact match
        if norm in exact_map:
            r['text_en'] = exact_map[norm]
            filled_exact += 1
            continue

        # 2) Tail fallback — try longest suffix first
        for tlen in TAIL_LENGTHS:
            if len(norm) >= tlen:
                key = f"{tlen}:{norm[-tlen:]}"
                if key in tail_map:
                    r['text_en'] = tail_map[key]
                    filled_tail += 1
                    break
        else:
            # Try full-text fallback
            key = f"full:{norm}"
            if key in tail_map:
                r['text_en'] = tail_map[key]
                filled_tail += 1

    return filled_exact, filled_tail


def fill_english_from_hadith_json(all_rows):
    """Second pass: use AhmedBaset/hadith-json (sunnah.com scrape) for English.

    This covers ~7k Bukhari, ~7.4k Muslim, and partial Ahmad/Muwatta/Darimi.
    """
    json_dir = DATA_DIR.parent.parent.parent / "hadith-json" / "db" / "by_book" / "the_9_books"
    if not json_dir.exists():
        return 0

    # Map JSON filename -> our source_book name
    json_to_local = {
        'ahmed.json': 'Musnad Ahmad ibn Hanbal',
        'malik.json': 'Maliks Muwatta',
        'darimi.json': 'Sunan al Darami',
        'bukhari.json': 'Sahih Bukhari',
        'muslim.json': 'Sahih Muslim',
        'abudawud.json': 'Sunan Abu Dawud',
        'ibnmajah.json': 'Sunan Ibn Maja',
        'tirmidhi.json': 'Sunan al Tirmidhi',
        'nasai.json': 'Sunan al-Nasai',
    }

    # Build lookup from JSON: normalized arabic -> english
    TAIL_LENGTHS = [200, 150, 120, 100, 80]

    filled = 0
    for json_file, local_book in json_to_local.items():
        fp = json_dir / json_file
        if not fp.exists():
            continue

        with open(fp, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Build lookup for this book
        exact_map = {}
        tail_map = {}
        for h in data.get('hadiths', []):
            ar = h.get('arabic', '')
            en = h.get('english', {})
            if isinstance(en, dict):
                en_text = en.get('text', '').strip()
            else:
                en_text = str(en).strip() if en else ''
            if not ar or not en_text:
                continue
            norm = normalize_ar_for_match(ar)
            if not norm:
                continue
            if norm not in exact_map:
                exact_map[norm] = en_text
            for tlen in TAIL_LENGTHS:
                if len(norm) >= tlen:
                    key = f"{tlen}:{norm[-tlen:]}"
                    if key not in tail_map:
                        tail_map[key] = en_text
                else:
                    key = f"full:{norm}"
                    if key not in tail_map:
                        tail_map[key] = en_text

        # Match against CSV rows missing English
        for r in all_rows:
            if r.get('text_en', '') or not r.get('text_ar', ''):
                continue
            if r.get('source_book', '') != local_book:
                continue

            norm = normalize_ar_for_match(r['text_ar'])
            if not norm:
                continue

            if norm in exact_map:
                r['text_en'] = exact_map[norm]
                filled += 1
                continue

            for tlen in TAIL_LENGTHS:
                if len(norm) >= tlen:
                    key = f"{tlen}:{norm[-tlen:]}"
                    if key in tail_map:
                        r['text_en'] = tail_map[key]
                        filled += 1
                        break
            else:
                key = f"full:{norm}"
                if key in tail_map:
                    r['text_en'] = tail_map[key]
                    filled += 1

    return filled


# ── Main ────────────────────────────────────────────────────────
def main():
    all_rows = []
    next_id = 1

    def add_rows(rows, label):
        nonlocal next_id
        for r in rows:
            r['id'] = next_id
            next_id += 1
            all_rows.append(r)

    # 1. Arabic-only Sunni (tashkel versions only)
    arabic_dir = DATA_DIR / "arabic_hadith"
    for fp in sorted(arabic_dir.glob("*.csv")):
        if "Without_Tashkel" in fp.stem:
            continue
        print(f"  [Arabic] {fp.stem} ...")
        rows = parse_arabic_only(fp)
        add_rows(rows, fp.stem)
        print(f"    -> {len(rows)} hadiths")

    # 2. Kaggle hadiths (with narrator chain resolution)
    kaggle_file = DATA_DIR / "kaggle_hadiths_clean.csv"
    print(f"  [Kaggle] {kaggle_file.stem} ...")
    rows = parse_kaggle(kaggle_file)
    add_rows(rows, "kaggle")
    print(f"    -> {len(rows)} hadiths")

    # 3. Thaqalayn (Shia)
    thaqalayn_dir = DATA_DIR / "thaqalayn"
    for fp in sorted(thaqalayn_dir.glob("*.csv")):
        print(f"  [Thaqalayn] {fp.stem} ...")
        rows = parse_thaqalayn(fp)
        add_rows(rows, fp.stem)
        print(f"    -> {len(rows)} hadiths")

    # 4. Sanadset samples
    sanadset_dir = DATA_DIR / "Sanadset 650K Data on Hadith Narrators"
    rows = parse_sanadset(sanadset_dir)
    if rows:
        print(f"  [Sanadset] samples ...")
        add_rows(rows, "sanadset")
        print(f"    -> {len(rows)} hadiths")

    # 5. Post-processing: fill English via Arabic↔Kaggle text matching
    print(f"\n  [Fill English] matching Arabic texts to Kaggle translations ...")
    filled_exact, filled_tail = fill_english_from_kaggle(all_rows)
    total_filled = filled_exact + filled_tail
    print(f"    -> Kaggle: exact={filled_exact} tail={filled_tail} total={total_filled}")

    # 6. Additional English from hadith-json (AhmedBaset) source
    print(f"\n  [Fill English] matching from hadith-json (AhmedBaset/sunnah.com) ...")
    filled_json = fill_english_from_hadith_json(all_rows)
    print(f"    -> hadith-json: {filled_json} filled")

    # ── Write output CSV ──
    with open(OUTPUT, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(all_rows)

    # ── Summary ──
    size_mb = OUTPUT.stat().st_size / 1024 / 1024
    print(f"\n{'='*60}")
    print(f"Written: {OUTPUT}")
    print(f"Total hadiths: {len(all_rows)}")
    print(f"Output size: {size_mb:.1f} MB")
    print()

    sunni = sum(1 for r in all_rows if r.get('collection_type') == 'Sunni')
    shia = sum(1 for r in all_rows if r.get('collection_type') == 'Shia')
    print(f"Sunni: {sunni} | Shia: {shia}")

    bilingual = sum(1 for r in all_rows if r.get('text_ar','') and r.get('text_en',''))
    ar_only = sum(1 for r in all_rows if r.get('text_ar','') and not r.get('text_en',''))
    en_only = sum(1 for r in all_rows if not r.get('text_ar','') and r.get('text_en',''))
    with_narr = sum(1 for r in all_rows if r.get('narrator_names',''))
    with_matn = sum(1 for r in all_rows if r.get('matn_only_ar',''))
    print(f"Bilingual (Ar+En): {bilingual}")
    print(f"Arabic only: {ar_only}")
    print(f"English only: {en_only}")
    print(f"With narrator chain resolved: {with_narr}")
    print(f"With matn-only extracted: {with_matn}")

    strength_counts = Counter(r.get('strength','Unknown') for r in all_rows)
    print("\n--- By Strength ---")
    for s, c in strength_counts.most_common():
        print(f"  {s}: {c}")

    # Count narrators resolved
    total_narrator_entries = sum(1 for r in all_rows if r.get('narrator_names',''))
    print(f"\nHadiths with narrator chain resolved: {total_narrator_entries}")

    topic_counts = Counter(r.get('topic','Unknown') for r in all_rows)
    print("\n--- By Topic (top 30) ---")
    for t, c in topic_counts.most_common(30):
        print(f"  {t}: {c}")

    source_counts = Counter(r.get('source_book','Unknown') for r in all_rows)
    print("\n--- By Source Book ---")
    for s, c in source_counts.most_common():
        print(f"  {s}: {c}")


if __name__ == '__main__':
    main()
