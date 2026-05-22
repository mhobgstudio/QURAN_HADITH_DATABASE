"""
Final restructure of hadith_DB.csv:
1. Fill English from Kaggle (3 passes: exact, tail-suffix)
2. Fill English from hadith-json (exact match only)
3. Add chapter names from hadith-json
4. Add chapter names from old data for Shia sources
5. Clean schema, fix newlines
6. Grading via hadith-json chapter metadata
"""

import json, csv, re, os
from collections import defaultdict

BASE = '/home/heavenly-dev/TermProj/Quran_Hadith_DB'
HJSON = os.path.join(BASE, 'hadith-json', 'db', 'by_book', 'the_9_books')

def norm_ar(text):
    if not text: return ''
    text = re.sub(r'[\u064B-\u065F\u0670]', '', text)
    for a, b in [('\u0623','\u0627'),('\u0625','\u0627'),('\u0622','\u0627'),
                  ('\u0624','\u0648'),('\u0626','\u064A'),('\u0629','\u0647'),
                  ('\u060C',''),('\u061B',''),('\u061F','')]:
        text = text.replace(a, b)
    text = re.sub(r'[^\u0600-\u06FF\s]', '', text)
    return re.sub(r'\s+', '', text).strip()

def clean(text):
    if not text: return text
    return re.sub(r'\s+', ' ', text.replace('\n',' ').replace('\r',' ')).strip()

# === Kaggle ===
def load_kaggle():
    path = os.path.join(BASE, 'QURAN-NLP', 'data', 'hadith', 'kaggle_hadiths_clean.csv')
    if not os.path.exists(path): return {}
    exact = {}
    with open(path, 'r', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            ar, en = row.get('text_ar',''), row.get('text_en','')
            if not ar or not en: continue
            n = norm_ar(ar)
            if len(n) < 20: continue
            if n not in exact: exact[n] = en
    print(f'  Kaggle: {len(exact)} unique')
    return exact

def fill_kaggle(text_ar, exact):
    if not text_ar: return None
    n = norm_ar(text_ar)
    if len(n) < 20: return None
    return exact.get(n)

# === Hadith-json ===
def load_hjson():
    print('Loading hadith-json...')
    books = {}
    for fn in sorted(os.listdir(HJSON)):
        if not fn.endswith('.json'): continue
        with open(os.path.join(HJSON, fn), 'r', encoding='utf-8') as f:
            data = json.load(f)
        bk = fn.replace('.json','')
        cmap = {}
        for ch in data.get('chapters', []):
            cid = ch.get('id')
            ar = ch.get('arabic','')
            en = ch.get('english','')
            if isinstance(ar,dict): ar = ar.get('title','') or ar.get('introduction','')
            if isinstance(en,dict): en = en.get('title','') or en.get('introduction','')
            cmap[cid] = {'ar': str(ar), 'en': str(en)}
        exact = {}
        by_id = {}  # idInBook -> hadith
        for h in data.get('hadiths', []):
            n = norm_ar(h.get('arabic',''))
            if n and len(n) > 20 and n not in exact: exact[n] = h
            iid = h.get('idInBook')
            if iid: by_id[int(iid)] = h
        books[bk] = {'meta': data.get('metadata',{}), 'cmap': cmap, 'exact': exact, 'by_id': by_id}
        print(f'  {bk}: {len(data["hadiths"])} hadiths, {len(cmap)} chapters, {len(exact)} exact')
    return books

# === Book matching ===
BOOK_MAP = [
    (['sahih','bukhari'], 'bukhari', 'Sahih al-Bukhari', 'صحيح البخاري'),
    (['muslim'], 'muslim', 'Sahih Muslim', 'صحيح مسلم'),
    (['abudawud','abi dawud','abu dawud','abi da'], 'abudawud', 'Sunan Abi Dawud', 'سنن أبي داود'),
    (['ibnmajah','ibn majah','ibn maja'], 'ibnmajah', 'Sunan Ibn Majah', 'سنن ابن ماجه'),
    (['tirmidhi'], 'tirmidhi', "Jami' al-Tirmidhi", 'جامع الترمذي'),
    (['nasai','nasa'], 'nasai', "Sunan al-Nasa'i", 'سنن النسائي'),
    (['musnad ahmad','ahmad','ahmed','hanbal'], 'ahmed', 'Musnad Ahmad ibn Hanbal', 'مسند أحمد'),
    (['darimi','darami'], 'darimi', 'Sunan al-Darimi', 'سنن الدارمي'),
    (['muwatta','malik'], 'malik', "Muwatta Malik", 'موطأ مالك'),
]
SHIA = ['alkafi','alkhisal','alamali','altawhid','nahjalbalagha','thawabal',
        'uyunakhbar','maanialakhbar','kitabalghayba','kamilalziyarat','mujamal',
        'kitabalzuhd','kitabalduafa','kitabalmumin','sifatal','risalatal','fadailal']

def identify(src):
    sl = src.lower().replace('-',' ').replace("'",'').replace('_',' ')
    for pats, key, en, ar in BOOK_MAP:
        for p in pats:
            if p in sl: return key, en, ar
    return None,None,None

def is_shia(src):
    sl = src.lower().replace('_',' ')
    return any(k in sl for k in SHIA)

# === Main ===
def main():
    exact = load_kaggle()
    books = load_hjson()
    
    fout = open(os.path.join(BASE, 'hadith_DB_v3.csv'), 'w', encoding='utf-8', newline='')
    fields = ['id','collection','collection_ar','book_no','book_name_en','book_name_ar',
              'hadith_no','chapter_no','chapter_name_en','chapter_name_ar',
              'text_ar','text_en','matn_only_ar','narrator',
              'grade','strength','topic','source']
    w = csv.DictWriter(fout, fields, extrasaction='ignore')
    w.writeheader()
    
    total = input_en = kaggle_fill = hjson_fill = chapter_cnt = shia_ch = 0
    by_src = defaultdict(lambda: {'t':0,'en':0,'ch':0})
    
    with open(os.path.join(BASE, 'hadith_DB.csv'), 'r', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            total += 1
            src = row.get('source_book','')
            ta = clean(row.get('text_ar',''))
            te = clean(row.get('text_en',''))
            
            nj = {
                'id': row['id'], 'collection': '', 'collection_ar': '', 'book_no': '',
                'book_name_en': '', 'book_name_ar': '', 'hadith_no': '',
                'chapter_no': row.get('chapter_no',''), 'chapter_name_en': '',
                'chapter_name_ar': '', 'text_ar': ta, 'text_en': te,
                'matn_only_ar': clean(row.get('matn_only_ar','')),
                'narrator': clean(row.get('narrator_names','')),
                'grade': '', 'strength': row.get('strength',''),
                'topic': row.get('topic',''), 'source': src,
            }
            by_src[src]['t'] += 1
            if te: 
                by_src[src]['en'] += 1
                input_en += 1
            
            key, en_name, ar_name = identify(src)
            shia = is_shia(src)
            
            # Shia sources: preserve old chapter data
            if shia and (row.get('chapter','') or row.get('book_name','')):
                och = row.get('chapter','')
                parts = [p.strip() for p in och.split('|') if p.strip()] if och else []
                if len(parts) >= 2:
                    nj['book_name_en'] = parts[0]
                    nj['chapter_name_en'] = ' | '.join(parts[1:])
                elif parts:
                    nj['chapter_name_en'] = parts[0]
                if not nj['book_name_en']:
                    nj['book_name_en'] = row.get('book_name','')
                by_src[src]['ch'] += 1
                shia_ch += 1
                nj['collection'] = en_name or re.sub(r'([a-z])([A-Z])',r'\1 \2',src.split('__')[0]).replace('_',' ')
                w.writerow(nj)
                continue
            
            # Sunni: fill English from Kaggle (if missing)
            if not te:
                en = fill_kaggle(ta, exact)
                if en:
                    nj['text_en'] = clean(en)
                    kaggle_fill += 1
            
            # Match to hadith-json: first by hadith_no+book, then exact Arabic
            h = None
            if key and key in books:
                bk = books[key]
                hadith_no = row.get('hadith_no','') or row.get('hadees_number','')
                if hadith_no:
                    try: h = bk['by_id'].get(int(hadith_no))
                    except: pass
                if not h:
                    n = norm_ar(ta)
                    if n: h = bk['exact'].get(n)
            if h:
                bk = books[key]
                nj['collection'] = en_name or bk['meta'].get('english',{}).get('title','')
                nj['collection_ar'] = ar_name or bk['meta'].get('arabic',{}).get('title','')
                iib = h.get('idInBook')
                if iib: nj['hadith_no'] = str(iib)
                bid = h.get('bookId')
                if bid: nj['book_no'] = str(bid)
                cid = h.get('chapterId')
                if cid:
                    ci = bk['cmap'].get(int(cid) if not isinstance(cid,int) else cid) or bk['cmap'].get(cid)
                    if ci:
                        nj['chapter_no'] = str(cid)
                        nj['chapter_name_en'] = ci['en']
                        nj['chapter_name_ar'] = ci['ar']
                        chapter_cnt += 1
                        by_src[src]['ch'] += 1
                if not nj['text_en']:
                    eng = h.get('english','')
                    if isinstance(eng,dict): et = eng.get('text','').strip()
                    else: et = str(eng).strip() if eng else ''
                    if et:
                        nj['text_en'] = clean(et)
                        hjson_fill += 1
                if not nj['narrator']:
                    eng = h.get('english','')
                    if isinstance(eng,dict) and eng.get('narrator','').strip():
                        nj['narrator'] = f"Narrated {clean(eng['narrator'])}"
            
            if not nj['collection'] and key:
                nj['collection'] = en_name or src
            
            w.writerow(nj)
            if total % 30000 == 0:
                print(f'  {total:>7d} | en_in={input_en:>6d} kaggle={kaggle_fill:>6d} hjson={hjson_fill:>5d} ch={chapter_cnt:>6d}')
    
    fout.close()
    
    total_en = input_en + kaggle_fill + hjson_fill
    print(f'\n{"="*60}')
    print(f'DONE: {total} rows')
    print(f'  English in input:  {input_en:>6d} ({100*input_en/total:.1f}%)')
    print(f'  Kaggle fill:       {kaggle_fill:>6d}')
    print(f'  Hadith-json fill:  {hjson_fill:>6d}')
    print(f'  Total English:     {total_en:>6d} ({100*total_en/total:.1f}%)')
    print(f'  Chapters (Sunni):  {chapter_cnt:>6d}')
    print(f'  Chapters (Shia):   {shia_ch:>6d}')
    size = os.path.getsize(os.path.join(BASE, 'hadith_DB_v3.csv'))
    print(f'  Output size: {size/1024/1024:.1f} MB')
    
    print(f'\nPer-book English:')
    print(f'{"Source":45s} {"Total":>6s} {"En":>6s} {"Ch":>5s} {"%":>5s}')
    print('-'*67)
    for s, st in sorted(by_src.items(), key=lambda x: -x[1]['t']):
        if st['t'] > 200:
            pct = 100*st['en']/st['t']
            ch = str(st['ch']) if st['ch']>0 else '-'
            print(f'{s[:45]:45s} {st["t"]:6d} {st["en"]:6d} {ch:>5s} {pct:4.0f}%')

if __name__ == '__main__':
    main()
