# DastavezVani – AI-Powered Consumer Grievance Assistant

DastavezVani is a voice-first AI-powered web application designed to help Indian consumers prepare consumer complaints in Hindi, Hinglish, and English.

The application guides users through a simple conversation, collects important complaint details, retrieves relevant information from the Consumer Protection Act, 2019, and generates a structured complaint draft in Hindi and English.

**DastavezVani aims to make consumer grievance drafting more accessible, especially for people who are less comfortable with typing or navigating complex legal procedures.**

## Problem Statement

Many consumers face difficulties when filing complaints because:
- They are unfamiliar with consumer protection laws.
- They do not know what information a complaint should contain.
- Legal language and online filing procedures can be difficult to understand.
- Typing long complaints can be challenging, particularly on mobile devices.

DastavezVani addresses these challenges through a voice-based, guided complaint-drafting experience.

## Key Features

- **Voice-first interaction:** Users can explain their problems using voice.
- **Multilingual support:** Supports Hindi, Hinglish, and English.
- **Guided questioning:** Asks follow-up questions to collect missing complaint details.
- **Live complaint checklist:** Tracks the information collected during the conversation.
- **Legal information retrieval:** Uses a local knowledge base containing relevant provisions of the Consumer Protection Act, 2019.
- **Bilingual complaint drafting:** Generates editable Hindi and English complaint drafts.
- **PDF generation:** Allows users to download their complaint draft as a PDF.
- **Filing guidance:** Provides information about consumer grievance channels.

## How It Works

1. The user describes a consumer-related problem through voice or text.
2. The application converts speech into text.
3. AI extracts relevant complaint information.
4. The application asks follow-up questions for missing details.
5. Relevant legal information is retrieved from the local knowledge base.
6. A structured Hindi and English complaint draft is generated.
7. The user can review, edit, and download the complaint as a PDF.

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, FastAPI |
| AI Model | Google Gemini |
| AI Workflow | LangGraph |
| Legal Retrieval | BM25, rank-bm25 |
| Data Validation | Pydantic |
| Voice Processing | Speech-to-text, FFmpeg |
| Frontend | HTML, CSS, JavaScript |
| PDF Generation | WeasyPrint |
| Testing | Pytest |
| Deployment | Docker |

## Project Structure

```text
dastavezvani/
│
├── backend/
│   ├── app/
│   ├── scripts/
│   ├── tests/
│   └── requirements.txt
│
├── data/
│   └── legal_kb.json
│
├── frontend/
│
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
└── README.md
```

*The structure above describes the intended main project organization. Adjust it if your actual repository differs.*

## Getting Started

### Prerequisites

- Python 3.11 or later
- Git
- Docker Desktop (for Docker-based setup)
- Google Gemini API key

### 1. Clone the Repository

```bash
git clone https://github.com/Bhoomika71/Dastavezvani.git
cd Dastavezvani
```

### 2. Configure Environment Variables

Create a `.env` file in the project root using `.env.example` as a reference.

Add your Gemini API key:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Never upload your `.env` file or API key to GitHub.

### 3. Run with Docker

Make sure Docker Desktop is running.

```bash
docker compose up --build
```

Open the application in your browser:

http://localhost:8000

### 4. Run Tests

To execute the automated tests:

```bash
python -m pytest backend -q
```

## Consumer Grievance Resources

The application is designed to guide users towards relevant consumer grievance resources, including:

- National Consumer Helpline: [https://consumerhelpline.gov.in](https://consumerhelpline.gov.in)
- e-Jagriti: [https://e-jagriti.gov.in](https://e-jagriti.gov.in)

## Important Disclaimer

DastavezVani is an AI-assisted complaint-drafting tool. It is intended to help users organize their grievance information and prepare a draft complaint.

It does not provide legal advice, guarantee legal accuracy, or replace consultation with a qualified legal professional. Users should verify the generated complaint and applicable legal provisions before submission.

## Future Improvements

- Improve speech recognition for regional Indian accents.
- Optimize response time and AI API usage.
- Expand the legal knowledge base with verified legal provisions.
- Improve accessibility and performance on low-end mobile devices.
- Add more consumer grievance scenarios and evaluation tests.

---

*DastavezVani – Making consumer grievance drafting simpler through voice and AI.*
