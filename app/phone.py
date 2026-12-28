"""Text simulation of the telephone. Swap this class for Twilio or Exotel later."""
class Phone:
    def __init__(self, scripts=None, live=False):
        self.scripts = {k: list(v) for k, v in (scripts or {}).items()}
        self.live, self.log = live, {}

    def say(self, who, text):
        self.log.setdefault(who, []).append(("agent", text))
        print(f"[{who}] AGENT: {text}")

    def ask(self, who, prompt):
        self.say(who, prompt)
        if self.live:
            reply = input("  you (blank = no answer): ").strip() or None
        else:
            queue = self.scripts.get(who)
            if queue is None:  # unscripted customers accept or give full details
                reply = "1" if prompt.startswith(("Press", "A ")) else (
                    f"Fridge not cooling, near City Mall, {self.default_slot(who)} slot")
            else:
                reply = queue.pop(0) if queue else None
        self.log[who].append(("customer", reply))
        print(f"[{who}] CUSTOMER: {reply}")
        return reply

    @staticmethod
    def default_slot(who):
        from .data import VISITS
        return VISITS[who]["slot"]
