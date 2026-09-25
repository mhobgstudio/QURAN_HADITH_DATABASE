# Quran_Hadith_DB

A comprehensive Islamic knowledge database containing Quran NLP analysis, Hadith collections, and structured knowledge base articles covering Islamic theology from creation to the hereafter.

## Contents

### Knowledge Base (Markdown)
Structured articles organized by topic:
- **I. The Foundation** — Allah, Pre-Eternity, 99 Names
- **II. Primordial Creation** — Sea, Throne, Pen, Preserved Tablet
- **III. Unseen Realms** — Soul, Angels, Jinn, Iblis
- **IV. Celestial Realms** — Jannah & Jahannam
- **V. Earth** — Creation of Adam, Life on Earth, Prophethood
- **VI. The Hereafter** — Death, Barzakh, Resurrection, Judgment

### Databases
- `Quran_DB.csv` — Complete Quran text with metadata
- `hadith_DB.csv` — Hadith collection with grading
- `ruvector.db` — Vector database for semantic search

### Build Scripts
```bash
python3 build_quran_db.py      # Build Quran database
python3 build_hadith_db.py     # Build Hadith database
python3 enrich_grades.py       # Enrich hadith grading
python3 restructure_hadith_db.py  # Restructure hadith data
```

### NLP Analysis
- `QURAN-NLP/` — Natural language processing tools for Quran text
- `RAG/` — Retrieval-augmented generation system
- `Itqan/` — Quran analysis tools

## Data Sources
- Quran text: Tanzil project (tanzil.info)
- Hadith: Various authenticated collections
- Knowledge base: Scholarly Islamic sources

## Usage

The knowledge base markdown files can be used for:
- Training RAG systems
- Building Islamic Q&A applications
- Creating educational content
- Semantic search across Islamic knowledge

## Note

This is a data repository. For a web interface to browse this data, see the ISLAM ACADEMY project.
