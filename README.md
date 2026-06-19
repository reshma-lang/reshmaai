# Paper-to-Presentation & Viva Agent

An academic assistant that converts a research paper into a structured summary, presentation-ready slide deck, and likely viva/examiner questions with model answers.

## Features

- Upload PDF, TXT, or Markdown research papers.
- Summarizer Agent creates sectioned summaries for Abstract, Introduction, Methodology, Results, and Conclusion.
- Concept-Extractor Agent identifies key contributions, methods, results, limitations, and keywords.
- Slide-Generator Agent builds a slide outline and downloadable `.pptx` deck.
- PDF visual extraction adds figures or page snapshots from the uploaded paper into the deck.
- Viva Agent generates likely examiner questions with model answers.
- ChromaDB-backed retrieval over the uploaded paper.
- LangGraph workflow orchestration with a local fallback path.
- Gemini/Groq support when API keys are available, plus local extractive fallback for demos.

## Tech Stack

- Frontend: Streamlit
- Backend: Python
- LLM: Gemini or Groq free tier
- Vector DB: ChromaDB
- Orchestration: LangChain and LangGraph
- Export: python-pptx, Markdown, JSON
- Paper visuals: PyMuPDF

## Project Structure

```text
.
├── app.py
├── services/
│   ├── agents.py
│   ├── deck_builder.py
│   ├── export.py
│   ├── llm_client.py
│   ├── pdf_loader.py
│   ├── rag.py
│   ├── text_processing.py
│   └── workflow.py
├── utils/
│   └── config.py
├── outputs/
├── requirements.txt
├── Dockerfile
├── Procfile
└── .env.example
```

## Local Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
```

Open the Streamlit URL shown in the terminal, upload a paper, and click **Generate Presentation Pack**.

## LLM Configuration

The app works without keys by using local extractive generation. For stronger output, edit `.env`.

### Gemini

```env
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your_google_ai_studio_key
GEMINI_MODEL=gemini-1.5-flash
```

### Groq

```env
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_key
GROQ_MODEL=llama-3.1-8b-instant
```

## Deployment

### Streamlit Community Cloud

1. Push this repository to GitHub.
2. Create a new Streamlit app from the repository.
3. Set the main file to `app.py`.
4. Add secrets or environment variables for `LLM_PROVIDER` and the chosen API key.
5. Deploy.

### Docker

```bash
docker build -t paper-viva-agent .
docker run -p 8501:8501 --env-file .env paper-viva-agent
```

### Render/Heroku-style Platforms

Use the included `Procfile`:

```text
web: streamlit run app.py --server.port=$PORT --server.address=0.0.0.0
```

## Outputs

Generated files are saved in `outputs/`:

- PowerPoint slide deck
- Markdown report
- JSON data file
- Extracted PDF figures/page snapshots under `outputs/assets/`

## Notes

- Scanned PDFs need OCR before upload because normal PDF text extraction cannot read image-only pages.
- If a PDF does not expose figures as separate embedded images, the app adds page snapshots instead.
- The local fallback is useful for demos, but Gemini or Groq will produce more complete academic language.
