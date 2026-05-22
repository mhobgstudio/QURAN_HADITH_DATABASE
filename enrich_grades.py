"""
Enrich hadith_DB_v3.csv with grades from Itqan dataset.
Matches by (collection, hadith_no) where available.
"""

import json, csv, os, re
from collections import defaultdict

BASE = '/home/heavenly-dev/TermProj/Quran_Hadith_DB'
ITQAN = os.path.join(BASE, 'Itqan', 'src')

# Map grade filenames to collection name patterns
GRADE_FILES = {
    'grades_abudawud.json': ['Sunan Abi Dawud', 'Sunan Abu Dawud', 'Sunan Abi Da'],
    'grades_ibnmajah.json': ['Sunan Ibn Majah', 'Sunan Ibn Maja'],
    'grades_nasai.json': ["Sunan al-Nasa'i", "Sunan an-Nasa'i", 'Sunan al-Nasai'],
    'grades_tirmidhi.json': ["Jami' al-Tirmidhi", 'Jami al-Tirmidhi', 'Sunan al Tirmidhi'],
}

def load_grades():
    """Load all grade files, keyed by book_pattern -> {hadith_no: grade}"""
    grades = {}
    for fn, book_patterns in GRADE_FILES.items():
        path = os.path.join(ITQAN, fn)
        if not os.path.exists(path):
            print(f'  {fn}: NOT FOUND')
            continue
        with open(path, 'r') as f:
            data = json.load(f)
        # data is {hadith_id: grade_string}
        for pattern in book_patterns:
            grades[pattern] = data
        print(f'  {fn}: {len(data)} grades for {", ".join(book_patterns[:2])}')
    return grades

def find_book(collection, patterns):
    """Check if collection matches any of the patterns"""
    cl = collection.lower()
    for p in patterns:
        if p.lower() in cl:
            return True
    return False

def main():
    print('Loading grades...')
    grades = load_grades()
    
    input_path = os.path.join(BASE, 'hadith_DB_v3.csv')
    output_path = os.path.join(BASE, 'hadith_DB_v3.csv')  # Update in-place
    
    matched = 0
    total = 0
    book_stats = defaultdict(int)
    
    rows = []
    with open(input_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        for row in reader:
            total += 1
            collection = row.get('collection', '')
            hadith_no = row.get('hadith_no', '')
            
            if collection and hadith_no:
                for pattern, grade_dict in grades.items():
                    if not find_book(collection, [pattern]):
                        continue
                    if hadith_no in grade_dict:
                        grade = grade_dict[hadith_no]
                        if grade and not row.get('grade', '').strip():
                            row['grade'] = grade
                            matched += 1
                            book_stats[collection] += 1
                            break
            
            rows.append(row)
            
            if total % 25000 == 0:
                print(f'  Processed {total}...')
    
    # Write back
    with open(output_path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    
    print(f'\nDone: {total} rows processed, {matched} grades added')
    print(f'By book:')
    for book, n in sorted(book_stats.items(), key=lambda x: -x[1]):
        print(f'  {book}: {n}')

if __name__ == '__main__':
    main()
