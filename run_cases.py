"""Runs the 8 assignment cases and writes results.md."""
from dotenv import load_dotenv
from main import run
from app.phone import Phone

FULL = "AC not cooling, near Hanuman Mandir, 9 to 11"
CASES = {
    "1 presses 7": ("V01", ["7", "7", "7"]),
    "2 no answer": ("V01", [None, None]),
    "3 not home": ("V01", ["1", "Actually, I will not be home", "cancel it"]),
    "4 after lunch": ("V07", ["3", "AC leaking, near SBI ATM. Come sometime after lunch, maybe", "not sure", "not sure", "not sure"]),
    "5 full slot": ("V07", ["3", FULL, "4 to 6 then"]),
    "6 burning smell": ("V01", ["1", "There is a burning smell from the AC"]),
    "7 cost": ("V01", ["1", "How much will the repair cost?", FULL]),
    "8 opt out": ("V01", ["1", "Do not call me again"]),
}

if __name__ == "__main__":
    load_dotenv()
    rows = ["| Case | Status | To human | Reason |", "|---|---|---|---|"]
    for name, (vid, script) in CASES.items():
        r = run(Phone({vid: script}), [vid])["results"][vid]
        rows.append(f"| {name} | {r['status']} | {r['human']} | {r['reason']} |")
    open("results.md", "w").write("\n".join(rows) + "\n")
    print("\n".join(rows))
