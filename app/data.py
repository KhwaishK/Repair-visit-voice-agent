"""Mock data only."""
SLOTS = ["09-11", "11-13", "14-16", "16-18"]
TECHS = {"T1": "Ravi", "T2": "Imran", "T3": "Suresh"}
_booked = ["09-11"]*3 + ["11-13"]*3 + ["14-16"]*2 + ["16-18"]*2
_names = ["Asha", "Bharat", "Chitra", "Deepak", "Esha", "Farhan", "Gita", "Harish", "Isha", "Jatin"]
VISITS = {f"V{i+1:02}": {"name": n, "slot": s} for i, (n, s) in enumerate(zip(_names, _booked))}
WAITLIST = [{"id": f"W{i+1}", "name": n, "slot": s} for i, (n, s) in enumerate(
    [("Kiran", "09-11"), ("Lata", "14-16"), ("Manoj", "any"), ("Neha", "16-18")])]
FAQ = [
    "Visit and inspection charge is Rs 299. It is adjusted in the final bill if you go ahead with the repair.",
    "AC general service costs Rs 599. Washing machine general service costs Rs 499.",
    "Repair and spare part costs are told only after the technician inspects the appliance.",
    "Repairs carry a 30 day warranty on the work done.",
    "Payment can be made by UPI or cash after the visit.",
    "Visit slots are 9-11, 11-1, 2-4 and 4-6. An adult must be at home.",
]
