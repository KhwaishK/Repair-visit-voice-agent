"""Saves a finished run. Skipped for any database whose URL is not set."""
import datetime as dt, os
from .data import SLOTS, TECHS, VISITS, WAITLIST

def load_opted_out():
    if not os.getenv("POSTGRES_URL"):
        return []
    import psycopg
    with psycopg.connect(os.environ["POSTGRES_URL"]) as con:
        return [row[0] for row in con.execute("SELECT id FROM customers WHERE do_not_call")]

def save(state, transcripts):
    tomorrow = dt.date.today() + dt.timedelta(days=1)
    if os.getenv("POSTGRES_URL"):
        import psycopg
        with psycopg.connect(os.environ["POSTGRES_URL"]) as con:  # one transaction
            cur = con.cursor()
            cur.execute("ALTER TABLE call_responses ADD COLUMN IF NOT EXISTS customer_id text REFERENCES customers")
            cur.execute("TRUNCATE schedule, call_responses, waiting_list, visits, customers, technicians")
            for tid, name in TECHS.items():
                cur.execute("INSERT INTO technicians VALUES (%s,%s)", (tid, name))
            for cid, v in VISITS.items():
                cur.execute("INSERT INTO customers (id,name) VALUES (%s,%s)", (cid, v["name"]))
                cur.execute("INSERT INTO visits VALUES (%s,%s,%s,%s,%s)",
                    (cid, cid, tomorrow, v["slot"], state["results"].get(cid, {}).get("status", "booked")))
            for w in WAITLIST:
                cur.execute("INSERT INTO customers (id,name) VALUES (%s,%s)", (w["id"], w["name"]))
                cur.execute("INSERT INTO waiting_list VALUES (%s,%s)", (w["id"], w["slot"]))
            for vid, r in state["results"].items():
                for resp in r["responses"]:
                    cur.execute("INSERT INTO call_responses (visit_id,customer_id,response) VALUES (%s,%s,%s)", (vid, vid, resp))
            for wid, resp in state["waiting_responses"]:
                cur.execute("INSERT INTO call_responses (customer_id,response) VALUES (%s,%s)", (wid, resp))
            for cid in state["opted_out"]:
                cur.execute("UPDATE customers SET do_not_call=true WHERE id=%s", (cid,))
            for s in state["schedule"]:
                cur.execute("INSERT INTO schedule VALUES (%s,%s,%s,%s,%s)",
                            (s["tech"], tomorrow, s["slot"], s["id"], s["reason"]))
    if os.getenv("MONGO_URL"):
        from pymongo import MongoClient
        db = MongoClient(os.environ["MONGO_URL"]).repair
        for vid in sorted(set(transcripts) | set(state["results"])):
            turns = transcripts.get(vid, [])
            r = state["results"].get(vid, {})
            db.cases.insert_one({"customer_id": vid, "date": str(tomorrow),
                "transcript": [{"by": a, "text": t} for a, t in turns],
                "extracted": r.get("details", {}), "status": r.get("status"),
                "sent_to_human": r.get("human", False), "reason": r.get("reason", "")})
        db.decisions.insert_one({"date": str(tomorrow), "schedule": state["schedule"], "review": state["review"], "decisions": state["decisions"]})
