# Guidely

Guidely is a local internal knowledge assistant that uses Retrieval-Augmented Generation (RAG) to answer questions from a collection of PDF, TXT, and DOCX documents.

The system parses and chunks documents, generates embeddings, stores them in a FAISS vector index, retrieves relevant passages for a user question, and uses a local Qwen model through Ollama to generate a grounded answer with source citations.

Guidely also provides an Admin interface for uploading, deleting, and re-indexing documents, as well as viewing query metrics.

---

## Features

- Question answering over indexed PDF, TXT, and DOCX documents
- Structure-aware PDF parsing and chunking
- Heading hierarchy preservation
- Sentence Transformer embeddings
- FAISS vector similarity search
- Metadata-aware reranking
- Minimum relevance filtering for unrelated questions
- Local LLM generation with Ollama
- Source citations such as `[1]`, `[2]`, and `[3]`
- Automatic citation coverage checking and citation repair
- Document upload and deletion
- Re-indexing from the Admin interface
- Embedding cache for unchanged documents
- Query latency and error logging
- Admin metrics dashboard
- Friendly handling of empty queries, invalid PDFs, missing indexes, unavailable LLM services, and unrelated questions

---

## Technology Stack

### Frontend

- Vue 3
- Vite
- Vue Router
- JavaScript

### Backend

- Python 3.12
- FastAPI
- Uvicorn
- PyMuPDF
- python-docx
- HTTPX
- Sentence Transformers
- FAISS
- NumPy
- Ollama Python client

### Models

Embedding model:

```text
sentence-transformers/all-MiniLM-L6-v2
```

Local language model:

```text
qwen2.5:3b-instruct
```

The embedding model produces 384-dimensional vectors.

---

## Sample Dataset

Guidely's core evaluation dataset consists of five University of Bahrain postgraduate-program PDF documents located in:

```text
backend/data/sample-docs/
```

The sample documents are:

```text
Business-Admin.pdf
Engineering.pdf
Health_Sport_Science.pdf
Information-Technology.pdf
Science.pdf
```

These documents contain program information such as admission requirements, program objectives, learning outcomes, study plans, and degree requirements.

---

## Project Structure

```text
guidely/
├── backend/
│   ├── api/
│   │   ├── routes.py
│   │   └── schemas.py
│   │
│   ├── data/
│   │   ├── evaluation/
│   │   ├── sample-docs/
│   │   ├── cache/
│   │   ├── index/
│   │   └── metrics/
│   │
│   ├── scripts/
│   │   ├── build_index.py
│   │   ├── evaluate_retrieval.py
│   │   ├── evaluate_source_precision.py
│   │   └── evaluate_answer_references.py
│   │
│   ├── services/
│   │   ├── cache.py
│   │   ├── chunker.py
│   │   ├── citations.py
│   │   ├── documents.py
│   │   ├── embeddings.py
│   │   ├── file_utils.py
│   │   ├── indexing.py
│   │   ├── llm.py
│   │   ├── metrics.py
│   │   ├── parser.py
│   │   ├── rag.py
│   │   ├── reranker.py
│   │   ├── retrieval.py
│   │   └── vector_store.py
│   │
│   ├── .env.example
│   ├── config.py
│   ├── main.py
│   └── requirements.txt
│
├── frontend/
│   └── src/
│       ├── assets/
│       ├── router/
│       ├── views/
│       │   ├── HomeView.vue
│       │   └── AdminView.vue
│       ├── App.vue
│       └── main.js
│
├── .gitignore
└── README.md
```

Generated vector indexes, embedding caches, runtime metrics, virtual environments, and local `.env` files are excluded from Git.

---

# How Guidely Works

## 1. Document Indexing Pipeline

The indexing pipeline is:

```text
PDF, TXT, and DOCX documents
     ↓
Format-specific parser
     ↓
document structure detection
     ↓
heading hierarchy
     ↓
structure-aware chunks
     ↓
Sentence Transformer embeddings
     ↓
normalized vectors
     ↓
FAISS IndexFlatIP
     ↓
metadata.json
```

Guidely uses PDF font information, including font size and bold styling, to identify headings and document structure.

Heading hierarchy is preserved so chunks can contain metadata such as:

```text
Master of Science in Cybersecurity Program
    >
Program Objectives
```

Chunks are limited by the configured tokenizer-based size while preserving section context. Enriched embedding inputs are validated against the embedding model's 256-token limit.

The current default configuration is:

```text
Maximum chunk tokens:    180
Chunk overlap tokens:     30
Previous context tokens:  40
```

---

## 2. Embedding Cache

Guidely hashes each document and stores cached chunks and embeddings.

When documents have not changed, their embeddings are reused rather than regenerated.

Example measured result for an unchanged five-document index:

```text
Documents processed:          5
Chunks:                       361
Cached embeddings reused:     361
New embeddings generated:     0
Embedding cache hit rate:     100%
```

During re-indexing, new or changed documents require new embeddings; removed documents are excluded from the rebuilt index, while unchanged documents reuse cached embeddings.

---

## 3. Query and Retrieval Pipeline

When a user asks a question:

```text
User question
      ↓
question embedding
      ↓
FAISS candidate retrieval
      ↓
semantic relevance filtering
      ↓
metadata-aware reranking
      ↓
top relevant passages
      ↓
Qwen through Ollama
      ↓
grounded answer + citations
```

Guidely retrieves a larger candidate pool before reranking.

The reranker combines semantic similarity with matching information from document titles and section headings.

A minimum semantic relevance score is also applied.

Current default:

```text
MIN_RELEVANCE_SCORE=0.35
```

If no candidate passes the relevance threshold, Guidely returns:

```text
No relevant information was found in the indexed documents.
```

The LLM is not called in this case.

---

## 4. Answer Citations

Guidely instructs the local LLM to support factual statements using numbered citations:

```text
[1]
[2]
[3]
```

The citation numbers correspond to the retrieved source passages.

After answer generation, Guidely measures citation coverage.

If citation coverage is below the configured threshold:

```text
MIN_ANSWER_REFERENCE_COVERAGE=0.90
```

a citation-repair pass rewrites the answer using only the retrieved evidence.

Unsupported claims should be removed or corrected rather than receiving arbitrary citations.

---

# Installation

## Backend

Enter the backend directory:

```bash
cd backend
```

Create a Python virtual environment:

```bash
python3 -m venv .venv
```

Activate it:

```bash
source .venv/bin/activate
```

Install the Python dependencies:

```bash
pip install -r requirements.txt
```

---

## Environment Configuration

Create the local environment file from the example:

```bash
cp .env.example .env
```

Default configuration:

```dotenv
EMBEDDING_MODEL_NAME=sentence-transformers/all-MiniLM-L6-v2
LLM_MODEL_NAME=qwen2.5:3b-instruct

CHUNK_MAX_TOKENS=180
CHUNK_OVERLAP_TOKENS=30
CONTEXT_TOKENS=40

MIN_RELEVANCE_SCORE=0.35
MIN_ANSWER_REFERENCE_COVERAGE=0.90

CACHE_VERSION=3
LLM_TIMEOUT_SECONDS=120
```

`.env` is local configuration and is ignored by Git.

---

## Ollama

Guidely requires an Ollama server and the configured local language model.

Verify Ollama is available:

```bash
ollama list
```

The default Guidely model is:

```text
qwen2.5:3b-instruct
```

If it is not installed:

```bash
ollama pull qwen2.5:3b-instruct
```

Verify that the Ollama service is running before starting Guidely.

---

# Building the Document Index

Place PDF, TXT, or DOCX files inside:

```text
backend/data/sample-docs/
```

Then, from the `backend` directory, run:

```bash
python -m scripts.build_index
```

The generated FAISS index and metadata are stored under:

```text
backend/data/index/
```

Generated index files are not committed to Git.

---

# Running Guidely

## Start the Backend

From:

```text
guidely/backend/
```

run:

```bash
uvicorn main:app --reload
```

The backend is available at:

```text
http://127.0.0.1:8000
```

FastAPI documentation is available at:

```text
http://127.0.0.1:8000/docs
```

---

## Start the Frontend

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

The frontend development server normally runs at:

```text
http://localhost:5173
```

Vite proxies `/api` requests to the FastAPI backend during development.

---

# User Interface

## Search Page

The Search page allows the user to:

- enter a question
- send the question to the RAG backend
- view the generated answer
- inspect the retrieved sources
- view source document, page, title, section, passage text, and score

## Admin Page

The Admin page allows the user to:

- view indexed source documents
- upload PDF, TXT, and DOCX documents
- delete documents
- replace documents by deleting and uploading a revised version
- rebuild the vector index
- see when re-indexing is required
- inspect query and error metrics

---

# API Endpoints

The backend currently provides:

```text
GET    /                         Backend status
GET    /api/health               Health check

POST   /api/ask                  Ask Guidely a question

GET    /api/documents            List documents
POST   /api/documents/upload     Upload document
DELETE /api/documents/{filename} Delete document

POST   /api/reindex              Rebuild the document index

GET    /api/metrics              Application performance/error metrics
```

---

# Failure Handling

Guidely was tested against several failure conditions.

```text
Empty question
→ HTTP 400
→ "Question cannot be empty"

Corrupted PDF upload
→ HTTP 400
→ invalid PDF rejected
→ temporary upload file removed

Missing FAISS index
→ HTTP 503
→ clear index-unavailable message

Unavailable Ollama service
→ HTTP 503
→ safe generic response
→ underlying ConnectionError logged

Unrelated question
→ HTTP 404
→ no relevant information response
→ no LLM generation performed

Language model timeout
→ HTTP 504
→ friendly timeout message

Duplicate document
→ HTTP 409

Nonexistent document deletion
→ HTTP 404

Re-indexing without documents
→ HTTP 400

Unexpected indexing failure
→ HTTP 500

Blank or image-only PDF
→ HTTP 400
→ clear explanation that OCR is not supported
```

Runtime failures are recorded in:

```text
backend/data/metrics/queries.jsonl
backend/data/metrics/failures.jsonl
```

The metrics log is generated locally and is not committed to Git.

---

# Testing and Metrics

Guidely includes evaluation scripts under:

```text
backend/scripts/
```

## Retrieval Evaluation

Run:

```bash
python -m scripts.evaluate_retrieval
```

The evaluation currently contains 15 manually prepared questions covering all five sample PDF documents.

Measured result:

```text
Top-1 passage accuracy: 12/15 = 80.0%
Retrieval@3:            14/15 = 93.3%
```

Target Retrieval@3:

```text
>= 80%
```

Result:

```text
PASS
```

---

## Source Precision Spot-Check

Run:

```bash
python -m scripts.evaluate_source_precision
```

A balanced set of 10 questions is selected across the five sample documents.

A result is considered relevant when the highest-ranked result matches both the manually expected document and expected page.

Measured result:

```text
Relevant top sources: 8/10
Source precision:     80.0%
```

Target:

```text
>= 80%
```

Result:

```text
PASS
```

---

## Answer-Reference Coverage

Run:

```bash
python -m scripts.evaluate_answer_references
```

The evaluator divides generated responses into substantive answer units and checks whether each unit contains a valid citation to one of the returned sources.

Initial measured result before citation enforcement:

```text
1/21 = 4.8%
```

After citation enforcement and citation repair:

```text
24/24 = 100.0%
```

This result measures citation presence, not the assignment's manually validated correct-reference coverage target of 90%. Correct-reference coverage requires further evaluation.

This automated metric verifies citation presence and citation-number validity. It does not independently prove semantic support for every individual claim.

---

## Embedding Cache

A repeated indexing run with unchanged documents produced:

```text
Cached embeddings reused: 361
New embeddings generated:  0
Cache hit rate:            100%
```

Target:

```text
100% cache hits for unchanged documents
```

Result:

```text
PASS
```

---

## Query Metrics

The backend automatically records:

```text
latency
request status
HTTP status
number of returned sources
error type
```

The Admin interface displays:

```text
total queries
successful queries
failed queries
no-result queries
median latency
P95 latency
error counts
total administrative failures
administrative failure counts by operation
```

The latest recorded successful-query latency statistics are:

```text
Median: 17.24 seconds
P95:    63.56 seconds
```

These are historical development measurements, not a controlled warm-cache benchmark.

This does not currently meet the desired final performance target:

```text
Median < 3 seconds
P95    < 5 seconds
```

Latency optimization and final warm-cache benchmarking remain future performance work.

---

# Current Evaluation Summary

```text
Retrieval@3                 93.3%   PASS
Top-1 passage accuracy      80.0%
Source precision            80.0%   PREVIOUS BASELINE
Citation presence coverage 100.0%   PASS
Correct-reference coverage          NOT FULLY VERIFIED
Embedding cache hit rate   100.0%   PASS

Failure handling:
Empty query                  PASS
Corrupted PDF                PASS
Missing index                PASS
Unavailable Ollama           PASS
No relevant results          PASS

Latency target               NOT YET MET
```


---

## Regression Tests

Run from the backend directory:

```bash
python -m scripts.test_document_formats
python -m scripts.test_api_failures
```

Measured results:

| Test suite | Passed |
|---|---:|
| Document-format regression tests | 14/14 |
| API failure regression tests | 10/10 |
| Additional API validation checks | 11/11 |

Tests use temporary directories to avoid modifying the existing
document collection and runtime metrics. Some API failures are
simulated using mocking. Actual HTTP timeout enforcement was also
tested separately.

## Latest Document Cache Validation

An unchanged indexing run over the expanded eight-document dataset
produced:

- Total chunks: 1,007
- Cached embeddings reused: 1,007
- New document embeddings: 0
- Cache hit rate: 100%

Question embeddings are generated during retrieval, while document
embeddings are generated during indexing when necessary.

## Known Limitations

- Scanned and image-only PDFs require OCR, which is not implemented.
- Strict OOXML DOCX files may need to be converted to standard
  Transitional DOCX format before uploading.
- Document editing is performed by deleting the old version,
  uploading the revised document, and re-indexing.
- Valid citation numbers do not guarantee that the cited passages
  semantically support the generated answer.
- Correct-reference coverage and current source precision require
  further manual evaluation.
- Current latency exceeds the target. Profiling, optimization, and
  controlled warm-cache benchmarking remain pending.
