# Repair Visit Voice Agent

An AI agent system that confirms next-day appliance repair visits, collects visit details in Hindi or English, and builds the technician schedule. Telephone calls are simulated in text, and all data is mock data.

## Features
- **Calling agent:** handles confirm, cancel and reschedule keypresses, retries, and unanswered calls.
- **Detail agent:** converts free-text replies into structured JSON and answers questions from a FAQ and price list (RAG).
- **Decision agent:** assigns technicians, offers free slots to the waiting list and records a reason for each decision.
- **Human handoff:** routes urgent, unclear and unanswered cases to a reviewer.
- **Safeguards:** prevents double booking and does not call customers who have opted out.

## Tech Stack
Python, LangGraph, LangChain, Groq (`openai/gpt-oss-120b`), Hugging Face embeddings (`all-MiniLM-L6-v2`), PostgreSQL, MongoDB and LangSmith.

## Architecture
```mermaid
flowchart TD
  S((Start)) --> C[Calling agent]
  C -->|Confirm or reschedule| D[Detail agent + FAQ retrieval]
  C -->|Next visit| C
  D -->|Next visit| C
  C -->|All calls complete| X[Decision agent]
  D -->|All calls complete| X
  X -->|Cases to review| H[Human review]
  X -->|No cases| E((End))
  H --> E
```

## Setup

### Prerequisites
- Python 3.12
- API keys for [Groq](https://console.groq.com) and [LangSmith](https://smith.langchain.com)
- A PostgreSQL database (for example, Neon) and a MongoDB database (for example, Atlas)

### Installation
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

1. Add the API keys and database connection strings to `.env`.
2. Run `db/schema.sql` once against the PostgreSQL database.

## Usage
| Command | Description |
|---|---|
| `python main.py` | Run all 10 visits with scripted customer responses |
| `python main.py --live` | Run all 10 visits with responses entered manually |
| `python run_cases.py` | Run the 8 test cases and write `results.md` |
| `python main.py --fail` | Trigger a model error to produce a failed trace |

## Data Storage
| Database | Data | Reason |
|---|---|---|
| PostgreSQL | Customers, visits, technicians, waiting list, call responses, schedule | Related records that need transactions and constraints |
| MongoDB | Transcripts, extracted JSON, decision logs | Documents whose structure varies between calls |

A unique constraint on `(technician_id, visit_date, slot)` prevents double booking.

**Tomorrow's schedule by technician:** see `db/queries.sql`.

**Cases sent to a human:**
```javascript
db.cases.find({ sent_to_human: true }).sort({ _id: -1 })
```

## Deliverables
- [Test case results](results.md)
- [Integration design](docs/integration.md)
- [Training samples (JSONL)](data/samples.jsonl)
- LangSmith traces: [successful](https://aws.smith.langchain.com/public/3beb823f-61c9-4d79-9b2a-bbf881b0d6d3/r/01a2bcf7-c9a5-750e-aeb7-744e37f63bee?start_time=2026-12-28T14%3A04%3A45.346421Z) | [failed](https://aws.smith.langchain.com/public/8420b5b6-897a-4fe2-8c35-d681b324bee6/r/01a2bcfd-90a6-73d8-bcc6-269bfc4bbd91?start_time=2026-12-28T14%3A11%3A03.966269Z)

## Limitations
- Calls are simulated; no telephony or speech service is connected.
- The LangGraph checkpointer is held in memory.
- Human review takes place after all calls are complete. A production system should alert staff to urgent cases immediately.
- Each run of `main.py` reloads the PostgreSQL tables, while retaining opt-out flags.
