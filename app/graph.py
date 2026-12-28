"""LangGraph: calling -> detail (per visit) -> decision -> human review."""
import re
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from .data import SLOTS, TECHS, VISITS, WAITLIST
from . import llm

# Keyword backstop so safety and opt-out never depend on the model alone.
URGENT = re.compile(r"burning|smoke|spark|shock|gas leak|jalne|jal raha|dhua|धुआ|जलने|करंट", re.I)
OPT_OUT = re.compile(r"(do not|don't|dont|stop) call|call mat|phone mat|कॉल मत|फोन मत", re.I)
MENU = "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."
FREED = {"cancelled", "not_home"}

class State(TypedDict):
    queue: list
    current: str
    results: dict      # visit_id -> record
    schedule: list
    review: list
    human_notes: str
    opted_out: list     # customers who must not be called
    waiting_responses: list
    decisions: list     # one outcome and reason for every customer

def slot_load(results, slot, skip):
    n = 0
    for vid, visit in VISITS.items():
        r = results.get(vid)
        if vid == skip or (r and r["status"] in FREED):
            continue
        n += (r["slot"] if r and r.get("slot") else visit["slot"]) == slot
    return n

def build_graph(phone):
    def calling(state):
        vid, *rest = state["queue"]
        rec = {"status": None, "slot": None, "reason": "", "human": False, "details": {}, "responses": []}
        retries_na = retries_key = 0
        if vid in state["opted_out"]:
            rec.update(status="opted_out", human=True, reason="Opted out earlier; not called")
        while rec["status"] is None:
            key = phone.ask(vid, MENU)
            rec["responses"].append(key or "no_answer")
            if key is None:
                retries_na += 1
                if retries_na > 1:
                    rec.update(status="no_answer", human=True, reason="No answer after one retry")
            elif OPT_OUT.search(key):
                rec.update(status="opted_out", human=True, reason="Opted out during the call")
                rec["details"] = {"do_not_call": True}
                phone.say(vid, "Understood. We will not call you again.")
            elif key == "1":
                rec.update(status="confirmed", slot=VISITS[vid]["slot"])
                phone.say(vid, "Thank you, your visit is confirmed.")
            elif key == "2":
                rec.update(status="cancelled", reason="Customer pressed 2")
                phone.say(vid, "Your visit is cancelled.")
            elif key == "3":
                rec.update(status="reschedule")
                phone.say(vid, "Sure, let us find another time.")
            else:
                retries_key += 1
                if retries_key > 2:
                    rec.update(status="wrong_key", human=True, reason="Three invalid keys")
                else:
                    phone.say(vid, "That is not a valid option.")
        return {"queue": rest, "current": vid, "results": {**state["results"], vid: rec}}

    def detail(state):
        vid = state["current"]
        rec = dict(state["results"][vid])
        info = {}
        unclear = 0
        asked_slot = False

        def hand_off(why, status=None):
            rec.update(human=True, reason=why, status=status or "needs_human")

        ask = "Please tell us the problem, a landmark near your address and your preferred time slot."
        for _ in range(4):
            text = phone.ask(vid, ask)
            if text is None:
                hand_off("Customer stopped responding")
                break
            d = llm.extract(text)
            info.update({k: v for k, v in d.model_dump().items() if v not in (None, False)})
            if d.do_not_call or OPT_OUT.search(text):
                rec.update(status="opted_out", slot=None, human=True,
                           reason="Opted out of calls; staff to settle the visit without calling")
                info["do_not_call"] = True
                phone.say(vid, "Understood. We will not call you again.")
                break
            if d.urgent or URGENT.search(text):
                info["urgent"] = True
                phone.say(vid, "Please stop using the appliance and unplug it only if safe. Our staff will contact you.")
                hand_off("Urgent: possible safety risk", "urgent")
                break
            if d.question:
                a = llm.answer_faq(d.question)
                if a.found:
                    phone.say(vid, a.answer)
                else:
                    phone.say(vid, f"{a.answer} I do not know the exact answer, so our staff will follow up.")
                    rec.update(human=True, reason=f"Unanswered question: {d.question}")
            if d.intent == "cancel":
                rec.update(status="cancelled", slot=None, reason="Cancelled during follow-up")
                break
            if d.intent == "not_home":
                rec.update(status="not_home", slot=None, reason="Will not be home; slot released")
                ask = "Would you like another slot tomorrow, or to cancel?"
                continue
            if d.intent == "other_day":
                rec.update(status="not_home", slot=None, human=True, reason="Wants another day; slot released")
                break
            if d.confidence < 0.6 or (asked_slot and not d.slot):
                unclear += 1
                if unclear > 1 or asked_slot:
                    hand_off("Still unclear after one follow-up")
                    break
                asked_slot = not rec["slot"]
                ask = ("Please choose one time slot: 09-11, 11-13, 14-16 or 16-18." if asked_slot
                       else "Sorry, could you say that again?")
                continue
            if d.slot:
                if slot_load(state["results"], d.slot, vid) >= len(TECHS):
                    free = [s for s in SLOTS if slot_load(state["results"], s, vid) < len(TECHS)]
                    info["full_slot"] = d.slot
                    ask = f"{d.slot} is full. Open slots are {', '.join(free)}. Which one?"
                    info.pop("slot", None)
                    rec["slot"] = None
                    continue
                rec.update(slot=d.slot, status="confirmed")
            missing = [f for f in ("problem", "landmark") if not info.get(f)]
            if not rec["slot"]:
                missing.append("one time slot (09-11, 11-13, 14-16 or 16-18)")
            if not missing:
                if info.get("full_slot") and not rec["human"]:
                    rec["reason"] = f"{info['full_slot']} was full; booked {rec['slot']} instead"
                phone.say(vid, f"Noted. See you in the {rec['slot']} slot.")
                break
            asked_slot = not rec["slot"]
            ask = f"Please tell us: {', '.join(missing)}."
        else:
            hand_off("Details still unclear after four tries",
                     "not_home" if rec["status"] == "not_home" else None)
        rec["details"] = info
        return {"results": {**state["results"], vid: rec}}

    def decide(state):
        schedule, review, taken = [], [], set()
        held = {}  # capacity kept for cases a human still has to settle
        for vid, visit in VISITS.items():
            r = state["results"].get(vid)
            status = r["status"] if r else "not_processed"
            slot = (r and r["slot"]) or visit["slot"]
            if r and r["human"]:
                review.append({"id": vid, "reason": r["reason"]})
            if status == "confirmed":
                tech = next((t for t in TECHS if (t, slot) not in taken), None)
                if tech:
                    taken.add((tech, slot))
                    schedule.append({"id": vid, "tech": tech, "slot": slot, "reason": "Customer confirmed this slot"})
                else:
                    review.append({"id": vid, "reason": f"No technician free at {slot}"})
            elif status not in FREED:
                held[slot] = held.get(slot, 0) + 1
        opted_out = set(state["opted_out"])
        opted_out |= {v for v, r in state["results"].items() if r["details"].get("do_not_call")}
        waiting = [w for w in WAITLIST if w["id"] not in opted_out]
        responses, outcome = [], {w["id"]: "No matching free slot" for w in waiting}
        outcome.update({w["id"]: "Opted out; not called" for w in WAITLIST if w["id"] in opted_out})
        for slot in SLOTS:
            free = [t for t in TECHS if (t, slot) not in taken][held.get(slot, 0):]
            for tech in free:
                for w in [w for w in waiting if w["slot"] in (slot, "any")]:
                    waiting.remove(w)
                    key = phone.ask(w["id"], f"A {slot} slot opened tomorrow. Press 1 to accept.")
                    responses.append([w["id"], key or "no_answer"])
                    if key and OPT_OUT.search(key):
                        opted_out.add(w["id"])
                        outcome[w["id"]] = "Opted out during the call"
                        phone.say(w["id"], "Understood. We will not call you again.")
                        continue
                    outcome[w["id"]] = "Did not accept the offered slot"
                    if key == "1":
                        outcome[w["id"]] = "Accepted a free slot"
                        schedule.append({"id": w["id"], "tech": tech, "slot": slot,
                                         "reason": "Waiting list customer accepted a free slot"})
                        break
        booked = {s["id"]: s for s in schedule}
        decisions = []
        for vid in VISITS:
            r = state["results"].get(vid)
            if vid in booked:
                why = f"Scheduled with {booked[vid]['tech']} at {booked[vid]['slot']}"
                why += f"; also needs a human: {r['reason']}" if r["human"] else ": customer confirmed"
            else:
                why = (r and r["reason"]) or "Not scheduled: not processed in this run"
            decisions.append({"id": vid, "reason": why})
        decisions += [{"id": i, "reason": why} for i, why in outcome.items()]
        return {"schedule": schedule, "review": review, "decisions": decisions,
                "waiting_responses": responses, "opted_out": sorted(opted_out)}

    def human_review(state):
        notes = interrupt({"cases": state["review"]})  # pauses until a person replies
        return {"human_notes": notes}

    g = StateGraph(State)
    g.add_node("calling", calling)
    g.add_node("detail", detail)
    g.add_node("decide", decide)
    g.add_node("human_review", human_review)
    next_visit = lambda s: "calling" if s["queue"] else "decide"
    g.add_edge(START, "calling")
    g.add_conditional_edges("calling", lambda s: "detail"
        if s["results"][s["current"]]["status"] in ("confirmed", "reschedule") else next_visit(s),
        ["detail", "calling", "decide"])
    g.add_conditional_edges("detail", next_visit, ["calling", "decide"])
    g.add_conditional_edges("decide", lambda s: "human_review" if s["review"] else END, ["human_review", END])
    g.add_edge("human_review", END)
    return g.compile(checkpointer=InMemorySaver())
