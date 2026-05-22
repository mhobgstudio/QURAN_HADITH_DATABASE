#!/usr/bin/env python3
"""
Build Quran_DB.csv with all 6236 Quran verses, 3 English translations,
metadata (juz, ruku, hizb, manzil, revelation place, sajdah), and
topic+subtopic classification.
"""
import csv
import re
from pathlib import Path
from collections import Counter

DATA_DIR = Path("/home/heavenly-dev/TermProj/Quran_Hadith_DB/QURAN-NLP/data")
OUTPUT = Path("/home/heavenly-dev/TermProj/Quran_Hadith_DB/Quran_DB.csv")

# ── Load primary Quran Dataset (Arabic + English + metadata) ──────
def load_primary():
    fp = DATA_DIR / "translation" / "english" / "The Quran Dataset.csv"
    rows = []
    with open(fp, 'r', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            rows.append({
                'surah_no': int(r['surah_no']),
                'surah_name_en': r['surah_name_en'].strip(),
                'surah_name_ar': r['surah_name_ar'].strip(),
                'surah_name_roman': r['surah_name_roman'].strip(),
                'ayah_no_surah': int(r['ayah_no_surah']),
                'ayah_no_quran': int(r['ayah_no_quran']),
                'text_ar': r['ayah_ar'].strip(),
                'text_en_primary': r['ayah_en'].strip(),
                'ruko_no': int(r['ruko_no']) if r['ruko_no'].strip() else 0,
                'juz_no': int(r['juz_no']) if r['juz_no'].strip() else 0,
                'manzil_no': int(r['manzil_no']) if r['manzil_no'].strip() else 0,
                'hizb_quarter': r['hizb_quarter'].strip(),
                'total_ayah_surah': int(r['total_ayah_surah']),
                'place_of_revelation': r['place_of_revelation'].strip(),
                'sajdah_ayah': r['sajah_ayah'].strip().upper() == 'TRUE',
                'sajdah_no': r['sajdah_no'].strip(),
                'no_of_words': int(r['no_of_word_ayah']) if r['no_of_word_ayah'].strip() else 0,
                'list_of_words': r['list_of_words'].strip(),
            })
    print(f"Loaded primary dataset: {len(rows)} verses")
    return rows


# ── Load additional English translations ──────────────────────────
def load_translation(filepath, label):
    """Load a translation CSV and return dict keyed by (surah, ayah)."""
    mapping = {}
    with open(filepath, 'r', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            try:
                surah = int(r['Surah'].strip())
                ayah = int(r['Ayat'].strip())
                verse = r['Verse'].strip()
                mapping[(surah, ayah)] = verse
            except (ValueError, KeyError):
                continue
    print(f"Loaded {label}: {len(mapping)} verses")
    return mapping


# ── Surah-level topic mapping ─────────────────────────────────────
SURAH_TOPICS = {
    1:  "Prayer & Dua",
    2:  "Laws & Jurisprudence",
    3:  "Faith & Interfaith Relations",
    4:  "Women & Family Law",
    5:  "Covenants & Sacred Law",
    6:  "Monotheism & Paganism",
    7:  "Prophets & Divine Warning",
    8:  "Warfare & Community Defense",
    9:  "Repentance & Treaties",
    10: "Faith & Divine Signs",
    11: "Prophets & Divine Punishment",
    12: "Prophetic Stories (Yusuf)",
    13: "Faith & Nature",
    14: "Faith & Gratitude",
    15: "Creation & Divine Warning",
    16: "Nature & Divine Blessings",
    17: "Night Journey & Moral Law",
    18: "Faith & Trials",
    19: "Prophets & Maryam",
    20: "Prophethood & Musa (Moses)",
    21: "Prophets & Divine Mercy",
    22: "Pilgrimage & Worship",
    23: "Believers & Faith",
    24: "Family Law & Society",
    25: "Criterion (Al-Furqan)",
    26: "Prophets & Disbelief",
    27: "Prophets & Divine Signs",
    28: "Prophets & Divine Will",
    29: "Faith & Trials",
    30: "Rome & Divine Power",
    31: "Wisdom & Gratitude",
    32: "Prostration & Resurrection",
    33: "Prophet's Household & Society",
    34: "Divine Power & Warning",
    35: "Creation & Divine Power",
    36: "Ya-Sin: Heart of the Quran",
    37: "Angels & Divine Order",
    38: "Divine Power & Prophethood",
    39: "Monotheism & Divine Mercy",
    40: "Believers & Divine Justice",
    41: "Revelation & Divine Signs",
    42: "Consultation & Divine Unity",
    43: "Divine Mercy & Disbelief",
    44: "Smoke & Divine Warning",
    45: "Humility & Divine Signs",
    46: "Sand Dunes & Divine Warning",
    47: "Muhammad & Warfare",
    48: "Victory & Divine Peace",
    49: "Ethics & Social Conduct",
    50: "Resurrection & Divine Power",
    51: "Scattering & Divine Warning",
    52: "Mount Tur & Divine Promise",
    53: "Ascension & Divine Revelation",
    54: "Moon & Divine Warning",
    55: "Divine Mercy (Ar-Rahman)",
    56: "Inevitable Event & Afterlife",
    57: "Iron & Divine Power",
    58: "Pleading & Social Justice",
    59: "Exile & Divine Power",
    60: "Examined Woman & Alliances",
    61: "Battle Array & Faith",
    62: "Friday Congregation",
    63: "Hypocrisy & Society",
    64: "Mutual Loss & Gain",
    65: "Divorce & Divine Law",
    66: "Prohibition & Family",
    67: "Sovereignty & Divine Power",
    68: "Pen & Divine Knowledge",
    69: "Reality & Divine Judgment",
    70: "Ascending Stairways & Prayer",
    71: "Nuh (Noah) & Divine Warning",
    72: "Jinn & Divine Revelation",
    73: "Enfolded & Night Prayer",
    74: "Wrapped Up & Divine Warning",
    75: "Resurrection & Divine Power",
    76: "Human & Divine Guidance",
    77: "Sent Forth & Divine Promise",
    78: "Great News & Resurrection",
    79: "Pluckers & Divine Power",
    80: "Frowned & Divine Guidance",
    81: "Darkening & Divine Signs",
    82: "Cleaving & Divine Judgment",
    83: "Defrauding & Divine Justice",
    84: "Rending & Divine Presence",
    85: "Constellations & Divine Protection",
    86: "Night Visitor & Divine Care",
    87: "Most High & Divine Creation",
    88: "Overwhelming & Afterlife",
    89: "Dawn & Divine Tests",
    90: "City & Human Struggle",
    91: "Sun & Divine Signs",
    92: "Night & Human Striving",
    93: "Morning Light & Divine Care",
    94: "Expansion & Divine Relief",
    95: "Fig & Divine Creation",
    96: "Clot & Divine Revelation",
    97: "Power & Divine Decree",
    98: "Clear Evidence & Faith",
    99: "Earthquake & Divine Power",
    100: "Chargers & Human Ingratitude",
    101: "Striking Calamity & Judgment",
    102: "Rivalry & Worldly Gain",
    103: "Time & Human Loss",
    104: "Slanderer & Divine Warning",
    105: "Elephant & Divine Protection",
    106: "Quraysh & Divine Provision",
    107: "Small Kindness & Worship",
    108: "Abundance & Divine Gift",
    109: "Disbelievers & Religious Freedom",
    110: "Victory & Divine Help",
    111: "Palm Fiber & Divine Judgment",
    112: "Monotheism (Al-Ikhlas)",
    113: "Daybreak & Divine Protection",
    114: "Mankind & Divine Refuge",
}


# ── Verse-level subtopic keywords (Arabic) ────────────────────────
# Map arabic key terms -> (topic, subtopic)
# If topic is None, the verse inherits the surah topic
SUBTOPIC_KEYWORDS = [
    # Core worship
    (r'\bصلاة\b|\bصَلَاة\b|\bصلوا\b|\bيصل', None, "Salah (Prayer)"),
    (r'\bزكاة\b|\bزَكَاة\b|\bزكو\b', None, "Zakat (Charity)"),
    (r'\bحج\b|\bحَج\b', None, "Hajj (Pilgrimage)"),
    (r'\bصوم\b|\bصيام\b|\bصِيَام\b|\bصَوم\b', None, "Fasting"),
    (r'\bصَدَقَة\b|\bصدقة\b|\bصدقا\b', None, "Charity"),
    
    # Family & social
    (r'\bنِكَاح\b|\bنكاح\b|\bزَوْج\b|\bزوج\b', None, "Marriage"),
    (r'\bطَلَاق\b|\bطلاق\b', None, "Divorce"),
    (r'\bمِيرَاث\b|\bميراث\b|\bوَرِث\b|\bورث\b', None, "Inheritance"),
    (r'\bيَتِيم\b|\bيتيم\b|\bأَيتام\b|\bأيتام\b', None, "Orphans"),
    
    # Finance
    (r'\bرِبًا\b|\bربا\b|\bرِبَو\b', None, "Usury & Finance"),
    (r'\بَيْع\b|\bبيع\b|\bتِجَارَة\b|\bتجارة\b', None, "Business & Trade"),
    
    # Jihad & warfare
    (r'\bجِهَاد\b|\bجهاد\b|\bقِتَال\b|\bقتال\b', None, "Jihad & Warfare"),
    
    # Morality
    (r'\bخَمْر\b|\bخمر\b|\bمَيْسِر\b|\bميسر\b', None, "Prohibitions"),
    (r'\bزِنًا\b|\bزنى\b|\bزِنَاء\b|\bفَاحِشَة\b|\bفاحشة\b', None, "Morality & Chastity"),
    (r'\bسَرِقَة\b|\bسرقة\b|\bسَارِق\b', None, "Theft & Penalties"),
    
    # Faith concepts
    (r'\bمُنَافِق\b|\bمنافق\b|\bنِفَاق\b|\bنفاق\b', None, "Hypocrisy"),
    (r'\bشِرْك\b|\bشرك\b|\bمُشْرِك\b|\bمشرك\b', None, "Shirk (Polytheism)"),
    (r'\bتَوْبَة\b|\bتوبة\b|\bاستغفار\b|\bاستغفر\b', None, "Repentance"),
    (r'\bصَبْر\b|\bصبر\b|\bصَابِر\b', None, "Patience & Perseverance"),
    (r'\bشُكْر\b|\bشكر\b', None, "Gratitude"),
    
    # Prophets
    (r'\bرَسُول\b|\bرسول\b|\bنَبِيّ\b|\bنبي\b|\bأَنبِياء\b|\bانبياء\b', None, "Prophethood"),
    (r'\bمُوسَى\b|\bموسي\b|\bموسى\b', None, "Prophet Musa (Moses)"),
    (r'\bعِيسَى\b|\bعيسي\b|\bعيسى\b|\bمَرْيَم\b|\bمريم\b', None, "Prophet Isa & Maryam"),
    (r'\bإِبْرَاهِيم\b|\bابراهيم\b|\bإبراه\b', None, "Prophet Ibrahim"),
    (r'\bنُوح\b|\bنوح\b', None, "Prophet Nuh (Noah)"),
    (r'\bمُحَمَّد\b|\bمحمد\b|\bأحمد\b', None, "Prophet Muhammad"),
    
    # Afterlife
    (r'\bجَنَّة\b|\bجنة\b|\bجنات\b', None, "Paradise"),
    (r'\bجَهَنَّم\b|\bجهنم\b|\bنَار\b|\bسَعِير\b|\bسق\b', None, "Hellfire"),
    (r'\بَقِيَامَة\b|\bقيامة\b|\bبَعْث\b|\bبعث\b|\bحَشْر\b', None, "Resurrection & Judgment"),
    
    # Quran
    (r'\bقُرْآن\b|\bقرآن\b|\bقُرآن\b|\bكِتَاب\b|\bكتاب\b', None, "Quran & Revelation"),
    
    # Natural signs
    (r'\bسَمَاء\b|\bسماء\b|\bأَرْض\b|\bرض\b|\bجِبَال\b|\bجبال\b', None, "Creation & Natural Signs"),
]

def classify_verse(surah_no, text_ar, text_en):
    """Return (topic, subtopic) for a verse."""
    # Primary topic from surah
    topic = SURAH_TOPICS.get(surah_no, "General")
    subtopic = ""
    
    if not text_ar:
        return topic, subtopic
    
    # Try to refine with keyword matching
    for pattern, override_topic, subtopic_name in SUBTOPIC_KEYWORDS:
        if re.search(pattern, text_ar):
            if override_topic:
                topic = override_topic
            subtopic = subtopic_name
            break  # first match wins
    
    return topic, subtopic


# ── Main ──────────────────────────────────────────────────────────
def main():
    # 1. Load all data
    verses = load_primary()
    
    yusuf = load_translation(
        DATA_DIR / "translation" / "english" / "Abdullah_Yusuf_Ali_translation.csv",
        "Yusuf Ali"
    )
    pickthall = load_translation(
        DATA_DIR / "translation" / "english" / "Marmaduke_Pickthall_translation.csv",
        "Pickthall"
    )
    arberry = load_translation(
        DATA_DIR / "translation" / "english" / "Arthur_J._Arberry_translation.csv",
        "Arberry"
    )
    
    # 2. Enrich with additional translations + classify
    FIELDS = [
        'id', 'ayah_no_quran', 'surah_no', 'surah_name_ar', 'surah_name_en',
        'surah_name_roman', 'ayah_no_surah', 'text_ar',
        'text_en_primary', 'text_en_yusufali', 'text_en_pickthall', 'text_en_arberry',
        'juz_no', 'ruko_no', 'hizb_quarter', 'manzil_no',
        'place_of_revelation', 'sajdah_ayah', 'no_of_words',
        'topic', 'subtopic',
    ]
    
    out_rows = []
    missed = 0
    topic_counts = Counter()
    
    for v in verses:
        key = (v['surah_no'], v['ayah_no_surah'])
        en_yusuf = yusuf.get(key, '')
        en_pick = pickthall.get(key, '')
        en_arb = arberry.get(key, '')
        
        if not en_yusuf:
            missed += 1
        
        topic, subtopic = classify_verse(
            v['surah_no'], v['text_ar'], v['text_en_primary']
        )
        topic_counts[topic] += 1
        
        out_rows.append({
            'id': v['ayah_no_quran'],
            'ayah_no_quran': v['ayah_no_quran'],
            'surah_no': v['surah_no'],
            'surah_name_ar': v['surah_name_ar'],
            'surah_name_en': v['surah_name_en'],
            'surah_name_roman': v['surah_name_roman'],
            'ayah_no_surah': v['ayah_no_surah'],
            'text_ar': v['text_ar'],
            'text_en_primary': v['text_en_primary'],
            'text_en_yusufali': en_yusuf,
            'text_en_pickthall': en_pick,
            'text_en_arberry': en_arb,
            'juz_no': v['juz_no'],
            'ruko_no': v['ruko_no'],
            'hizb_quarter': v['hizb_quarter'],
            'manzil_no': v['manzil_no'],
            'place_of_revelation': v['place_of_revelation'],
            'sajdah_ayah': 'TRUE' if v['sajdah_ayah'] else 'FALSE',
            'no_of_words': v['no_of_words'],
            'topic': topic,
            'subtopic': subtopic,
        })
    
    # 3. Write output
    with open(OUTPUT, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(out_rows)
    
    # 4. Summary
    size_mb = OUTPUT.stat().st_size / 1024 / 1024
    print(f"\n{'='*60}")
    print(f"Written: {OUTPUT}")
    print(f"Total verses: {len(out_rows)}")
    print(f"Output size: {size_mb:.1f} MB")
    print(f"Yusuf Ali MISSING: {missed} / {len(out_rows)}")
    
    # Validate
    makki = sum(1 for r in out_rows if r['place_of_revelation'] == 'Meccan')
    madani = sum(1 for r in out_rows if r['place_of_revelation'] == 'Medinan')
    print(f"Makki (Meccan): {makki} | Madani (Medinan): {madani}")
    
    sajdah = sum(1 for r in out_rows if r['sajdah_ayah'] == 'TRUE')
    print(f"Sajdah verses: {sajdah}")
    
    print(f"\n--- Topics ({len(topic_counts)} categories) ---")
    for t, c in topic_counts.most_common():
        print(f"  {t}: {c}")
    
    print(f"\n--- By Surah ---")
    surahs = sorted(set(r['surah_no'] for r in out_rows))
    for s in surahs:
        verses_in = [r for r in out_rows if r['surah_no'] == s]
        print(f"  {s:3d} {verses_in[0]['surah_name_en']:25s} | {len(verses_in):3d} ayahs | {verses_in[0]['place_of_revelation']}")


if __name__ == '__main__':
    main()
