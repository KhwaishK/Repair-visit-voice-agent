# Integration design
```mermaid
flowchart LR
  B[Booking platform] -- "booking.created / cancelled webhook" --> API[Agent API]
  B -- "GET /visits?date=tomorrow" --> API
  API --> Q[Job queue] --> G[LangGraph worker]
  G <--> T[Twilio or Exotel]
  T -- "keypress and call status webhooks" --> API
  G --> PG[(PostgreSQL)]
  G --> M[(MongoDB)]
  G -- "PATCH /visits/{id}" --> B
  G --> H[Human review screen]
```
**Tables:** customers, visits, technicians, waiting_list, call_responses, schedule (see db/schema.sql).

| Failure | Handling |
|---|---|
| Duplicate webhook | Store the event ID with a unique constraint; ignore repeats |
| Telephony or model timeout | Retry twice with backoff, then human queue |
| Booking API down | Keep updates in an outbox table and retry |
| Worker crash | Persistent LangGraph checkpointer resumes the run |
| Slot clash | Unique constraint rejects it; reschedule or send to human |
| Late cancellation | Webhook releases the slot and re-runs the decision step |

Verify webhook signatures and check the do_not_call flag before every call.
