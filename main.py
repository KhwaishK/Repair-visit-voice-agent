import sys, uuid, json, os
from dotenv import load_dotenv
from langgraph.types import Command
from app.graph import build_graph
from app.phone import Phone
from app.data import VISITS
from app import db

# Scripted behaviour for the demo; the other visits confirm normally.
DEMO = {
    "V01": ["7", "7", "7"],
    "V02": [None, None],
    "V03": ["1", "There is a burning smell from the AC"],
    "V04": ["1", "Do not call me again"],
    "V05": ["2"],
    "V06": ["1", "AC se paani tapak raha hai, metro gate ke paas, 11 se 1"],
}

def run(phone, queue, opted_out=()):
    graph = build_graph(phone)
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 100}
    state = graph.invoke({"queue": queue, "current": "", "results": {}, "schedule": [],
                          "review": [], "human_notes": "",
                          "opted_out": list(opted_out), "waiting_responses": [], "decisions": []}, cfg)
    if "__interrupt__" in state:
        print("\nNEEDS A HUMAN:", json.dumps(state["__interrupt__"][0].value, indent=2))
        note = input("Reviewer note: ") if phone.live else "Reviewed (demo)"
        state = graph.invoke(Command(resume=note), cfg)
    return state

if __name__ == "__main__":
    load_dotenv()
    if "--fail" in sys.argv:  # produces the failed LangSmith trace
        os.environ["MODEL"] = "groq:model-that-does-not-exist"
    live = "--live" in sys.argv
    phone = Phone(None if live else DEMO, live=live)
    state = run(phone, list(VISITS), db.load_opted_out())
    print("\nSCHEDULE")
    for s in sorted(state["schedule"], key=lambda s: (s["tech"], s["slot"])):
        print(s["tech"], s["slot"], s["id"], "-", s["reason"])
    print("\nDECISIONS")
    for d in state["decisions"]:
        print(d["id"], "-", d["reason"])
    db.save(state, phone.log)
