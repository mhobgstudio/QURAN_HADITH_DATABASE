#!/usr/bin/env python3
"""
Build a unified hadith_DB.csv from all sources in QURAN-NLP.
Columns: id, source_book, chapter, topic, text_ar, text_en, strength, collection_type
"""
import csv
import os
import re
from pathlib import Path

DATA_DIR = Path("/home/heavenly-dev/TermProj/Quran_Hadith_DB/QURAN-NLP/data/hadith")
OUTPUT = Path("/home/heavenly-dev/TermProj/Quran_Hadith_DB/hadith_DB.csv")

# ── Strength / authenticity classification ──────────────────────
def strength_of_book(book_name):
    """Map collection name to hadith strength (authenticity grade)."""
    book_lower = book_name.lower()
    if "sahih bukhari" in book_lower:
        return "Sahih"
    if "sahih muslim" in book_lower:
        return "Sahih"
    if "muwatta" in book_lower:
        return "Sahih"
    if "sunan al tirmidhi" in book_lower or "sunan al-tirmidhi" in book_lower or "tirmidhi" in book_lower:
        return "Sahih/Hasan"
    if "sunan abu dawud" in book_lower or "abu dawud" in book_lower:
        return "Sahih/Hasan"
    if "sunan al-nasai" in book_lower or "sunan al nasai" in book_lower or "nasai" in book_lower:
        return "Sahih/Da'if"
    if "sunan ibn maja" in book_lower or "ibn maja" in book_lower:
        return "Sahih/Da'if"
    if "musnad ahmad" in book_lower or "ahmad ibn hanbal" in book_lower:
        return "Sahih/Da'if"
    if "sunan al darami" in book_lower or "darami" in book_lower:
        return "Hasan/Da'if"
    return "Varied"

def strength_of_thaqalayn(book_name):
    """Shia hadith collections have their own grading systems; we use a general tag."""
    book_lower = book_name.lower()
    if "alkafi" in book_lower or "al-kafi" in book_lower:
        return "Sahih (Shia)"
    if "nahj al-balagha" in book_lower or "nahjalbalagha" in book_lower:
        return "Sahih (Shia)"
    if "kitabalghayba" in book_lower:
        return "Hasan (Shia)"
    if "kitabalduafa" in book_lower or "duafa" in book_lower:
        return "Da'if (Shia)"
    return "Varied (Shia)"

# ── Topic / theme classification ────────────────────────────────
def classify_topic_from_kaggle_chapter(chapter_str):
    """Map the Kaggle chapter string to a broad topic category."""
    if not chapter_str:
        return "General"
    ch = chapter_str.strip().lower()
    if "revelation" in ch or "وحي" in ch:
        return "Revelation"
    if "faith" in ch or "iman" in ch or "belief" in ch or "إيمان" in ch or "توحيد" in ch:
        return "Aqeedah (Faith)"
    if "prayer" in ch or "صلاة" in ch or "salah" in ch or "salat" in ch:
        return "Salah (Prayer)"
    if "fasting" in ch or "صوم" in ch or "sawm" in ch or "ramadan" in ch or "رمضان" in ch:
        return "Fasting"
    if "zakat" in ch or "زكاة" in ch or "charity" in ch or "صدق" in ch:
        return "Zakat (Charity)"
    if "hajj" in ch or "حج" in ch or "pilgrimage" in ch:
        return "Hajj (Pilgrimage)"
    if "marriage" in ch or "نكاح" in ch or "divorce" in ch or "طلاق" in ch or "nikah" in ch:
        return "Marriage & Divorce"
    if "business" in ch or "buyu" in ch or "بيع" in ch or "trade" in ch or "commerce" in ch:
        return "Business & Trade"
    if "food" in ch or "طعام" in ch or "drink" in ch or "شراب" in ch or "eating" in ch:
        return "Food & Drink"
    if "jihad" in ch or "جهاد" in ch:
        return "Jihad"
    if "knowledge" in ch or "علم" in ch:
        return "Knowledge"
    if "purification" in ch or "طهارة" in ch or "wudu" in ch or "وضؤ" in ch or "ghusl" in ch or "غسل" in ch:
        return "Purification"
    if "funeral" in ch or "جنائز" in ch or "death" in ch or "موت" in ch:
        return "Funerals & Death"
    if "oaths" in ch or "أيمان" in ch or "vows" in ch or "نذر" in ch or "kafarah" in ch:
        return "Oaths & Vows"
    if "hudud" in ch or "حدود" in ch or "punishment" in ch or "punishments" in ch:
        return "Hudud (Penalties)"
    if "witness" in ch or "شهادة" in ch or "testimony" in ch:
        return "Testimony"
    if "manners" in ch or "أدب" in ch or "etiquette" in ch or "behavior" in ch:
        return "Manners & Etiquette"
    if "dream" in ch or "رؤيا" in ch or "رؤية" in ch:
        return "Dreams"
    if "medicine" in ch or "طب" in ch or "health" in ch or "مرض" in ch:
        return "Medicine & Health"
    if "clothing" in ch or "لباس" in ch:
        return "Clothing & Adornment"
    if "virtues" in ch or "فضائل" in ch or "merits" in ch or "fadail" in ch:
        return "Virtues & Merits"
    if "tawheed" in ch or "توحيد" in ch:
        return "Tawheed (Monotheism)"
    if "hypocrite" in ch or "نفاق" in ch:
        return "Hypocrisy"
    if "tafsir" in ch or "تفسير" in ch or "quran" in ch or "قرآن" in ch or "qur'an" in ch:
        return "Quran & Tafsir"
    if "istisqa" in ch or "rain" in ch or "استسقاء" in ch:
        return "Rain & Drought"
    if "eclipses" in ch or "كسوف" in ch:
        return "Eclipses & Signs"
    if "leadership" in ch or "امارة" in ch or "rule" in ch:
        return "Leadership & Rulership"
    if "gifts" in ch or "هبة" in ch:
        return "Gifts"
    if "maghazi" in ch or "مغازي" in ch or "expedition" in ch or "غزوة" in ch:
        return "Expeditions (Maghazi)"
    if "peace" in ch or "صلح" in ch or "truce" in ch:
        return "Peace & Treaties"
    if "jizyah" in ch or "جزية" in ch:
        return "Jizyah & Taxation"
    return "General"

def classify_topic_from_thaqalayn_book(book_name):
    """Map thaqalayn book name to a topic."""
    bn = book_name.lower()
    if "intelligence" in bn or "ignorance" in bn or "عقل" in bn or "جهل" in bn:
        return "Intellect & Knowledge"
    if "tawhid" in bn or "unity" in bn or "توحيد" in bn:
        return "Tawheed (Monotheism)"
    if "iman" in bn or "kufr" in bn or "belief" in bn or "disbelief" in bn or "faith" in bn or "إيمان" in bn or "كفر" in bn:
        return "Faith & Disbelief"
    if "dua" in bn or "supplication" in bn or "دعاء" in bn:
        return "Supplication"
    if "quran" in bn or "قرآن" in bn:
        return "Quran & Tafsir"
    if "death" in bn or "موت" in bn or "akhira" in bn or "آخرة" in bn:
        return "Death & Afterlife"
    if "right" in bn or "huquq" in bn or "حق" in bn:
        return "Rights & Duties"
    if "zuhd" in bn or "asceticism" in bn or "زهد" in bn:
        return "Asceticism (Zuhd)"
    if "ghayba" in bn or "occultation" in bn or "غيبة" in bn:
        return "Occultation (Ghayba)"
    if "imam" in bn or "امام" in bn or "rida" in bn or "ولاية" in bn:
        return "Imamate & Wilayah"
    if "shia" in bn or "شيعة" in bn:
        return "Shia Identity"
    if "virtues" in bn or "fadail" in bn or "فضائل" in bn:
        return "Virtues & Merits"
    if "sin" in bn or "ذنب" in bn or "reward" in bn or "ثواب" in bn or "punishment" in bn or "عقاب" in bn:
        return "Rewards & Punishments"
    if "history" in bn or "تاريخ" in bn:
        return "History"
    if "ethics" in bn or "morals" in bn or "akhlaq" in bn or "أخلاق" in bn or "khisal" in bn or "character" in bn:
        return "Ethics & Character"
    if "pilgrimage" in bn or "ziyarat" in bn or "زيارة" in bn:
        return "Pilgrimage (Ziyarat)"
    if "believer" in bn or "مؤمن" in bn:
        return "Believers"
    if "ghadairi" in bn or "duafa" in bn or "ضعفاء" in bn:
        return "Weak Narrators"
    if "balagha" in bn or "eloquence" in bn or "نهج" in bn:
        return "Sermons & Eloquence"
    if "maani" in bn or "meaning" in bn or "معاني" in bn or "akhbar" in bn or "أخبار" in bn:
        return "Meanings of Reports"
    return "General (Shia)"

def extract_topic_from_arabic_book_name(book_name):
    """General topic extraction from Arabic hadith book names."""
    topics = {
        "faith": "Aqeedah (Faith)",
        "iman": "Aqeedah (Faith)",
        "knowledge": "Knowledge",
        "purification": "Purification",
        "prayer": "Salah (Prayer)",
        "funerals": "Funerals & Death",
        "zakat": "Zakat (Charity)",
        "fasting": "Fasting",
        "pilgrimage": "Hajj (Pilgrimage)",
        "marriage": "Marriage & Divorce",
        "divorce": "Marriage & Divorce",
        "trade": "Business & Trade",
        "food": "Food & Drink",
        "drinks": "Food & Drink",
        "jihad": "Jihad",
        "hudud": "Hudud (Penalties)",
        "manners": "Manners & Etiquette",
        "dreams": "Dreams",
        "medicine": "Medicine & Health",
        "virtues": "Virtues & Merits",
        "tafsir": "Quran & Tafsir",
        "trials": "Trials & Tribulations",
        "government": "Leadership & Rulership",
        "oaths": "Oaths & Vows",
    }
    bn = book_name.lower()
    # Remove tashkel-less markers
    bn = re.sub(r'\s+without_tashkel', '', bn)
    for key, topic in topics.items():
        if key in bn:
            return topic
    return "General"

# ── Parse Arabic-only CSV (single column, header = book name) ──
def parse_arabic_only(filepath):
    """Parse single-column Arabic hadith CSVs."""
    book_name = filepath.stem
    # Remove " Without_Tashkel" suffix
    source = re.sub(r'\s+Without_Tashkel', '', book_name)
    strength = strength_of_book(source)
    topic = extract_topic_from_arabic_book_name(source)

    rows = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        header = next(reader, None)
        for i, row in enumerate(reader, 1):
            if not row:
                continue
            text_ar = row[0].strip()
            rows.append({
                'source_book': source,
                'chapter': '',
                'topic': topic,
                'text_ar': text_ar,
                'text_en': '',
                'strength': strength,
                'collection_type': 'Sunni',
            })
    return rows

# ── Parse Kaggle hadiths (has English) ─────────────────────────
def parse_kaggle(filepath):
    """Parse kaggle_hadiths_clean.csv."""
    rows = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, 1):
            source = row.get('source', '').strip()
            chapter = row.get('chapter', '').strip()
            text_ar = row.get('text_ar', '').strip()
            text_en = row.get('text_en', '').strip()
            topic = classify_topic_from_kaggle_chapter(chapter)
            strength = strength_of_book(source)
            rows.append({
                'source_book': source,
                'chapter': chapter,
                'topic': topic,
                'text_ar': text_ar,
                'text_en': text_en,
                'strength': strength,
                'collection_type': 'Sunni',
            })
    return rows

# ── Parse Thaqalayn (Shia hadith) ──────────────────────────────
def parse_thaqalayn(filepath):
    """Parse thaqalayn CSV files."""
    book_name = filepath.stem
    strength = strength_of_thaqalayn(book_name)
    topic = classify_topic_from_thaqalayn_book(book_name)

    rows = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, 1):
            hadees_ar = row.get('hadees_arabic', '').strip()
            hadees_en = row.get('hadees_english', '').strip()
            book_info = row.get('book', '').strip()
            chapter_info = row.get('chapter', '').strip()
            # Combine book+chapter for the chapter field
            chapter_str = f"{book_info} | {chapter_info}" if book_info and chapter_info else (book_info or chapter_info)
            rows.append({
                'source_book': book_name,
                'chapter': chapter_str,
                'topic': topic,
                'text_ar': hadees_ar,
                'text_en': hadees_en,
                'strength': strength,
                'collection_type': 'Shia',
            })
    return rows

# ── Main ────────────────────────────────────────────────────────
def main():
    all_rows = []
    next_id = 1

    # 1. Arabic-only Sunni collections (skip Without_Tashkel duplicates where tashkel version exists)
    arabic_dir = DATA_DIR / "arabic_hadith"
    # Prefer tashkel versions
    tashkel_files = sorted(arabic_dir.glob("*.csv"))
    # Filter out "Without_Tashkel" files — we prefer the tashkel versions
    preferred = [f for f in tashkel_files if "Without_Tashkel" not in f.stem]
    for fp in preferred:
        print(f"  [Arabic] {fp.stem} ...")
        rows = parse_arabic_only(fp)
        for r in rows:
            r['id'] = next_id
            next_id += 1
        all_rows.extend(rows)
        print(f"    -> {len(rows)} hadiths")

    # 2. Kaggle hadiths (English + Arabic)
    kaggle_file = DATA_DIR / "kaggle_hadiths_clean.csv"
    print(f"  [Kaggle] {kaggle_file.stem} ...")
    rows = parse_kaggle(kaggle_file)
    for r in rows:
        r['id'] = next_id
        next_id += 1
    all_rows.extend(rows)
    print(f"    -> {len(rows)} hadiths")

    # 3. Thaqalayn (Shia)
    thaqalayn_dir = DATA_DIR / "thaqalayn"
    for fp in sorted(thaqalayn_dir.glob("*.csv")):
        print(f"  [Thaqalayn] {fp.stem} ...")
        rows = parse_thaqalayn(fp)
        for r in rows:
            r['id'] = next_id
            next_id += 1
        all_rows.extend(rows)
        print(f"    -> {len(rows)} hadiths")

    # ── Write output CSV ──
    fieldnames = ['id', 'source_book', 'chapter', 'topic', 'text_ar', 'text_en', 'strength', 'collection_type']
    with open(OUTPUT, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    # ── Summary ──
    print(f"\n{'='*60}")
    print(f"Written: {OUTPUT}")
    print(f"Total hadiths: {len(all_rows)}")
    print(f"Output size: {OUTPUT.stat().st_size / 1024 / 1024:.1f} MB")
    print()

    # Summary by collection type
    sunni_count = sum(1 for r in all_rows if r['collection_type'] == 'Sunni')
    shia_count = sum(1 for r in all_rows if r['collection_type'] == 'Shia')
    print(f"Sunni: {sunni_count} | Shia: {shia_count}")

    # Summary by strength
    from collections import Counter
    strength_counts = Counter(r['strength'] for r in all_rows)
    print("\n--- By Strength ---")
    for s, c in strength_counts.most_common():
        print(f"  {s}: {c}")

    # Summary by topic (top 20)
    topic_counts = Counter(r['topic'] for r in all_rows)
    print("\n--- By Topic (top 30) ---")
    for t, c in topic_counts.most_common(30):
        print(f"  {t}: {c}")

    # Summary by source book
    source_counts = Counter(r['source_book'] for r in all_rows)
    print("\n--- By Source Book ---")
    for s, c in source_counts.most_common():
        print(f"  {s}: {c}")


if __name__ == '__main__':
    main()
