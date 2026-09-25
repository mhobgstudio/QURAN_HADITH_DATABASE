# RAG System

> **Interactive Quran + Hadith Retrieval-Augmented Generation API**

---

## Overview

The RAG (Retrieval-Augmented Generation) system provides AI-powered querying of the same Quran and Hadith data that feeds [[THE RECORD.pdf]]. It runs on port 8080.

---

## Architecture

```
┌──────────────────────┐
│    RAG API (port 8080)│
│   rag_api.py/manager.py│
└──────────┬───────────┘
           │
  ┌────────┼────────┐
  ▼        ▼        ▼
┌────────┐ ┌──────┐ ┌──────────┐
│ Quran  │ │Hadith│ │Generator │
│Retriever│ │Retrvr│ │ (Llama  │
│Vector  │ │TF-IDF│ │ 3.2 1B) │
│384-dim │ │~90k  │ │          │
└────────┘ └──────┘ └──────────┘
  │        │        │
  └────────┼────────┘
           ▼
┌──────────────────────┐
│ Guardrails & Metrics  │
│ (hallucination        │
│  detection)           │
└──────────────────────┘
```

---

## Components

| Component | File | Technology |
|-----------|------|------------|
| Quran Retriever | `rag/` | Vector index, 384-dim ONNX embeddings (all-MiniLM-L6-v2) |
| Hadith Retriever | `rag/` | TF-IDF retrieval across ~90,000 hadith texts |
| Generator | `rag/` | Ollama Llama 3.2 1B for answer generation |
| Guardrails | `rag/` | Hallucination detection, content filtering |
| Metrics | `rag/` | Performance and quality tracking |

---

## Data Connection

The RAG system draws from the same sources:

- [[Quran_DB.csv]] — 6,236 verses embedded and indexed
- [[hadith_DB.csv]] — 123,595 narrations indexed by TF-IDF
- [[Itqan]] — Grade verification for retrieval quality

---

#foundation #primordial #unseen #celestial #earth #hereafter
