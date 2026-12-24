# DocuMind AI

A local, single-user PDF question-answering workbench with page references. Built with FastAPI, PyPDF, MiniLM, ChromaDB, llama.cpp, React, Vite and Tailwind CSS. Gemini is optional.

## Run on the configured Windows laptop

From the project root run `.\Start-DocuMind.cmd`. Visit [DocuMind](http://127.0.0.1:8765/app/) and [API docs](http://127.0.0.1:8765/docs). Press Ctrl+C in the server terminal to stop the app and its owned inference process. Only run one copy against the same index. The UI is served from the compiled frontend.

1. Click **Try a sample PDF**. This indexes the real two-page [Quick guide](frontend/public/Quick%20guide.pdf).
2. Ask “What is the maximum upload size?” Check page 1 for 10 MiB.
3. Ask “Where are text and vectors stored?” Inspect the ChromaDB passage on page 2.
4. Upload another PDF. Switch between documents in Library. Questions search one file at a time. Each request can carry up to three recent exchanges from this document. Use New chat to reset.
5. Refresh to see the library persist. Chat history is held in the browser until refresh. The trash icon removes indexed text and vectors from the library. It leaves the user's original PDF alone.

## Fresh installation

Use 64-bit Python 3.10 or compatible, npm and Node 20.20 or 22.12+. In PowerShell from the repository root run

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..\frontend
npm ci
npm run build
cd ..
.\Start-DocuMind.cmd
```

Chroma's initial MiniLM download requires internet access. To prepare for an offline demo, run this once from backend while connected.

```powershell
.\.venv\Scripts\python.exe -c "from app.services.chunking import tokenizer; tokenizer()"
```

The model files and llama.cpp executable are external to this repository. Set optional values in `backend/.env` using `.env.example` as a reference. Keep existing keys private.

| Setting | Purpose |
| --- | --- |
| LOCAL_AI_DIR | Folder with the GGUF file and b13642/llama-server.exe. Defaults to D:/iampr/PowerGuard/local-ai on the original laptop. |
| PREFERRED_MODEL | Full path to the preferred GGUF. Default D:/iampr/DocuMind-AI/models/qwen2.5-3b-instruct-q4_k_m.gguf. Get the [official quantized weights](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF) separately and check their license before redistribution. |
| LOCAL_DEVICE | Defaults to Vulkan1 on this laptop. Check llama-server --list-devices on other machines or use cpu. The runtime retries CPU on startup failure. |
| LOCAL_MODEL | Secondary model in LOCAL_AI_DIR. Defaults to qwen2.5-0.5b-instruct-q4_k_m.gguf. Use a chat-compatible GGUF. |
| LOCAL_PORT | Dedicated loopback port, default 18943. The app avoids attaching to unrelated servers. |
| DOCUMIND_DATA | Chroma index directory. Defaults to %LOCALAPPDATA%/DocuMind/index on Windows, outside OneDrive. |
| GEMINI_API_KEY | Optional backend-only credential. The UI starts in local mode even when configured. |
| GEMINI_MODEL | Defaults to gemini-3.1-flash-lite. Choose a model available to your account with structured JSON support. |

To edit React, run `npm run dev` from frontend in a second terminal with the backend running. Use the Vite /app/ URL and rebuild after changes. The proxy sends API calls to port 8765.

## How it works

The Express analogy is useful. Routers parse HTTP, Pydantic models validate the data, and services contain application logic. FastAPI runs synchronous handlers in a worker thread. HTTPX calls llama.cpp like Axios calling another local service.

| Endpoint | Use |
| --- | --- |
| GET /health | Check API liveness |
| POST /documents/upload | Preview extracted page text, no indexing |
| POST /library | Multipart file field named file. Extract, index and return document metadata |
| GET /library | List indexed documents and whether a cloud key is configured |
| DELETE /library/{id} | Remove indexed records |
| POST /chat | JSON with document_id, question, optional mode (local or gemini) and optional history (up to three document_id/question/answer objects) |

Read the backend in this order.

1. [PDF extraction](backend/app/services/pdf_service.py) preserves physical page numbers, even when a page is blank.
2. [Chunking](backend/app/services/chunking.py) splits pages into 192 WordPiece tokens with 32-token overlap. This leaves room under MiniLM's 256-token limit. Overlap helps preserve boundary information but increases storage.
3. [Library](backend/app/services/library.py) embeds text and questions with the same encoder in a shared 384-dimensional vector space. Chroma searches by cosine distance and filters by document ID. A repeated upload with the same filename and extracted text reuses its index. Changing the encoder or chunking scheme requires a new collection and reindexing.
4. [Retrieval](backend/app/services/retrieval.py) reconstructs short PDFs in page order, removing chunk overlap. The evidence budget reserves space for the question, recent conversation, instructions and output in an 8,192-token context. A conservative JSON byte estimate may switch to retrieval before the actual token limit.
5. For larger documents the backend combines Chroma cosine scores, BM25 term matches and recent conversation. It reranks for relevance and passage diversity and packs up to eight sources within the budget. Scores are relative, not probabilities. The simple implementation reads the selected document on each request and targets the local 1,000-chunk limit.
6. [Inference](backend/app/services/models.py) starts a private llama.cpp process on demand. [Answers](backend/app/services/rag.py) may paraphrase or combine evidence. FastAPI maps the model's integer evidence IDs to page numbers. It rejects unknown references, unsupported numbers and responses with no matching content words. These checks cannot guarantee factual accuracy and may reject valid calculations. An excerpt is labeled separately when generation fails. Explicit local résumé lookups and project counts still use document structure. Other questions use the general pipeline.
7. The browser holds chats separately by document. The backend bounds recent exchanges by length, rejects mismatched document IDs and uses previous answers for reference resolution only. History is not evidence. The browser sends up to three exchanges per question. Refresh clears chats.
8. Local is the default. When you select Gemini and confirm, the backend sends Google your question, recent chat (including prior local exchanges), and either a short PDF's full text or selected excerpts. Gemini is tried first. A failed API call or invalid response triggers local generation. If the API key is rejected, replace GEMINI_API_KEY privately in backend/.env and restart the backend. Never put credentials in React or Git.

## Verification and scope

From backend run

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m scripts.browser_test
```

The second command uses the compiled UI, installed Microsoft Edge, isolated test data and ports 18945 and 18946. It saves dm-desktop.png and dm-mobile.png in the system temp folder. The cloud unit tests use mocks. No paid calls are required. Run `.\.venv\Scripts\python.exe -m scripts.evaluate` from backend for four offline, synthetic generation checks on port 18947. These tests exercise multi-page comparison, two follow-ups and abstention. They are smoke tests, not a general quality estimate.

This is a laptop MVP. Do not expose it to the public internet. There is no authentication, tenant isolation, malware scanning, OCR or robust support for complex tables. PDFs must be text-based, unencrypted and at most 10 MiB. Indexing limits are 300 pages, 1.5 million extracted characters and 1,000 chunks. These checks happen after multipart parsing and some after text extraction. Use trusted files. The local persistent database contains readable text. Removal is logical deletion, not secure erasure.

For interview prep, explain why changing the chat model does not require rebuilding vectors, why similarity alone cannot verify a claim, and why overlapping chunks can improve recall at the expense of storage.
