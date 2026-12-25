# VisaPilot-AI

A local Python prototype for checking tourist application documents for Indian passport holders. It combines OCR, rule-based checks and a retrieval assistant for Japan, Singapore, Thailand and the UAE. Its points measure checklist coverage. They cannot predict approval or verify identity.

## Run from the project root in PowerShell

Use Python 3.12 and separate environments to avoid mixing PaddleOCR and the retrieval dependencies. Existing environments need no reinstall for this update.

    .\venv312\Scripts\python.exe backend/services/readiness_engine.py Japan 2027-03-15 2027-03-25 --demo --folder examples/phase4
    .\.venv-rag\Scripts\python.exe backend/services/visa_chat.py Japan --semantic --ask "What are the visa fees?"
    .\.venv-rag\Scripts\python.exe backend/services/visa_chat.py Japan --semantic --gemini

Use future trip dates. The synthetic PDF examples have fixed dates and intentional mismatches. The first semantic run downloads MiniLM. Without --semantic the chatbot uses TF-IDF. Gemini is optional. Enter the key at the hidden prompt. Never put keys or applicant data in Git.

## Project map

- backend/services holds OCR, photo, document, rule and scoring code. visa_chat.py is the sole chatbot command.
- backend/services/visa_rag holds loading, embeddings, FAISS retrieval, Gemini integration and keyword helpers. Use --engine rules or --engine keyword to reproduce the older modes.
- data contains separate visa_rules, visa_guides and photo_rules snapshots. Verify official sources and review dates before applying. Only use public material in knowledge_base. Store passports and uploads outside version control.
- examples/phase4 contains synthetic PDFs used by automated tests.
- tests contains core tests. tests/rag is run separately with the RAG environment.

## Dependencies and verification

Use requirements.txt for core dependencies and requirements-langchain.txt for RAG. Check the core requirements against the working environment before rebuilding it. The installer preserves existing package choices.

    .\venv312\Scripts\python.exe -m unittest discover -s tests -v
    $env:TEST_MINILM = "1"
    .\.venv-rag\Scripts\python.exe -m unittest discover -s tests/rag -v

The Gemini tests use simulated responses. The semantic test uses local MiniLM weights when cached.
