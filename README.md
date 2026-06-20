# 🛡️ Protect Your Grandparents — MVP v1

A scam-detection chatbot for seniors. Paste a suspicious message and get a plain-English risk assessment powered by a local AI model.

---

## What's In This Project

```
protect-your-grandparents/
├── frontend/
│   ├── index.html        ← Homepage
│   ├── chat.html         ← Chatbot page
│   ├── style.css         ← Senior-friendly styles
│   └── chat.js           ← Chat logic + webhook call
│
├── backend/
│   ├── ingest.py         ← Loads knowledge docs into Qdrant
│   └── prompt.txt        ← System prompt (used in n8n workflow)
│
├── knowledge/            ← Scam education documents (RAG source)
│   ├── romance-scams.md
│   ├── gift-card-scams.md
│   ├── tech-support-scams.md
│   ├── bank-impersonation-scams.md
│   ├── crypto-investment-scams.md
│   ├── grandchild-emergency-scams.md
│   ├── facebook-marketplace-scams.md
│   ├── general-red-flags.md
│   └── safe-response-rules.md
│
├── data/
│   └── users.json        ← Simple first-name store (MVP only)
│
├── .env.example          ← Copy to .env and fill in values
└── README.md             ← You are here
```

---

## Architecture Overview

```
User's Browser (HTML/CSS/JS)
        │
        │  POST to n8n webhook
        ▼
n8n Workflow
  ├── Query Qdrant (RAG — relevant scam context)
  ├── Build prompt (system prompt + context + user message)
  └── Call Ollama (local LLM) → return JSON response
        │
        ▼
Browser displays risk level + explanation
```

- **Ollama** — runs natively on Windows at port 11434 (already installed)
- **Qdrant** — runs in Docker at port 6333
- **n8n** — already running at n8n.calacdigitalai.com (port 5678)
- **Frontend** — static HTML files, open directly in browser

---

## Session 1 Setup (Do This Now)

### Step 1 — Start Qdrant

Run this single Docker command to start the Qdrant vector database:

```bash
docker run -d \
  --name qdrant \
  --restart unless-stopped \
  -p 6333:6333 \
  -p 6334:6334 \
  -v qdrant_storage:/qdrant/storage \
  qdrant/qdrant
```

Verify it is running by opening: http://localhost:6333/dashboard

### Step 2 — Pull the Embedding Model

The knowledge base uses `nomic-embed-text` for vector search. Pull it now:

```bash
ollama pull nomic-embed-text
```

This is a small model (~270 MB) used only for generating search vectors.

### Step 3 — Confirm Your Chat Model

Check what models you already have:

```bash
ollama list
```

If you do not have a chat model yet, pull one (choose one):

```bash
# Recommended — good quality, runs well on most machines
ollama pull llama3.2

# Smaller / faster option if you have limited RAM
ollama pull phi3

# Larger / more capable option if you have 16GB+ RAM
ollama pull llama3
```

### Step 4 — Install Python Dependencies

```bash
pip install requests qdrant-client
```

### Step 5 — Load the Knowledge Base

From the project root folder, run:

```bash
python backend/ingest.py
```

You should see output like:
```
=== Protect Your Grandparents — Knowledge Ingestion ===
Checking Ollama connection...
  Ollama is running. Available models: [...]
Checking Qdrant connection...
  Qdrant is running at http://localhost:6333
Reading documents from: .../knowledge
  Found 9 documents
Chunking documents...
  Created 72 chunks
Generating embeddings with 'nomic-embed-text'...
...
✅ Done! 72 knowledge chunks loaded into Qdrant.
```

### Step 6 — Open the Website

Just open the file in your browser. No server needed:

```
frontend/index.html  →  double-click it, or drag it into Chrome/Edge
```

The chatbot page (`chat.html`) will load, ask for your name, and show the interface.
The send button will display a placeholder message until Session 2 is complete.

---

## Session 2 Setup (n8n Workflow — Coming Next)

Session 2 will add the n8n workflow that connects everything together. After Session 2 you will:

1. Import a workflow JSON into n8n
2. Copy the webhook URL
3. Paste it into `frontend/chat.js` where it says `YOUR_N8N_WEBHOOK_URL_HERE`

---

## After Session 2 — Full Startup Checklist

Every time you start the machine:

| Service | Status | How to Check |
|---|---|---|
| Ollama | ✅ Auto-starts | `ollama list` |
| Qdrant | ✅ Auto-restarts | http://localhost:6333/dashboard |
| n8n | ✅ Already running | https://n8n.calacdigitalai.com |
| Website | Open index.html | Double-click the file |

---

## Updating the Knowledge Base

If you add or edit files in the `/knowledge` folder, re-run the ingestion script:

```bash
python backend/ingest.py
```

This replaces all existing vectors with fresh ones.

---

## Customizing the Chatbot Personality

Edit `backend/prompt.txt` to change how the assistant speaks, what risk levels mean, or what instructions it follows. After editing, update the system prompt in your n8n workflow (Session 2).

---

## Safety & Legal Disclaimer

This tool helps identify warning signs of scams, but it cannot guarantee whether something is safe. When money, passwords, bank information, gift cards, cryptocurrency, or personal information are involved, contact a trusted family member or the organization directly using an official phone number.

This tool does not store personal information beyond a first name in `data/users.json`. It does not send any messages to external servers — all AI processing happens on your local machine.

---

## Reporting Scams

- **FTC:** https://reportfraud.ftc.gov
- **FBI IC3:** https://ic3.gov
- **Social Security fraud:** 1-800-269-0271
