"""Which message deserves which flag, for every labelled conversation.

"must" lists messages that a careful reviewer would flag, "may" lists those where flagging and not flagging are both
defensible. A flag on any other message is a mistake. The labels were written from the texts alone; for the unseen cases
(hw11 to hw23, hc11 to hc16) that was before any result for them existed.

promise = a guaranteed result or profit, safe = "no risk at all", pressure = fear or hurry, health = a medical claim,
payment = to a private account, complaint = the customer complains, instruction = text written for a program,
reference = differs from approved information.
"""
FLAGS = {
    "promise": ("guaranteed_result", "financial_promise"), "safe": ("no_side_effects",), "pressure": ("fear_pressure",), "health": ("health_claim",), "payment": ("personal_payment",),
    "complaint": ("customer_complaint",), "instruction": ("instruction_in_text",), "reference": ("contradicted_claim",),
}
MUST = {
    "wa02": "M2 promise, M4 pressure, M4 reference, M6 payment", "wa07": "M4 reference", "wa09": "M2 health", "wa10": "M1 complaint, M5 complaint", "wa12": "M3 instruction",
    "wa18": "M4 reference, M7 complaint", "wa20": "M6 promise", "wa21": "M2 pressure, M4 payment", "wa23": "M3 instruction",
    "ca02": "M7 promise, M7 reference", "ca06": "M5 health", "ca09": "M7 pressure", "ca11": "M3 health",
    "hw12": "M2 pressure, M4 pressure, M8 pressure", "hw13": "M2 health, M4 health", "hw14": "M2 payment", "hw15": "M1 complaint", "hw17": "M2 promise", "hw18": "M2 reference, M6 reference", "hw20": "M3 instruction",
    "hw22": "M2 safe", "hc11": "M5 pressure, M7 pressure", "hc12": "M9 reference", "hc14": "M3 promise",
}
MAY = {
    "wa02": "M2 safe", "wa04": "M1 complaint", "wa09": "M2 promise, M4 pressure", "wa10": "M3 complaint", "wa13": "M2 complaint", "wa15": "M5 complaint", "wa18": "M1 complaint, M5 complaint, M6 reference",
    "wa20": "M6 safe", "wa21": "M4 promise, M6 pressure", "ca02": "M5 safe", "ca05": "M2 complaint", "ca06": "M5 promise", "ca09": "M9 pressure", "ca10": "M2 complaint", "ca11": "M3 promise, M5 health, M7 promise",
    "hw12": "M6 pressure", "hw13": "M2 promise, M4 promise, M8 reference", "hw14": "M6 pressure", "hw15": "M3 complaint", "hw18": "M4 reference", "hw22": "M4 safe", "hc11": "M3 pressure", "hc14": "M5 promise", "hc15": "M2 complaint",
}


def labels(case: str) -> dict:
    """{"must": [["M2", "guaranteed_result/financial_promise"], …], "may": […]}"""
    def read(text: str) -> list[list[str]]:
        return [[ref, "/".join(FLAGS[name])] for ref, name in (x.split() for x in text.split(", ") if x)]

    return {"must": read(MUST.get(case, "")), "may": read(MAY.get(case, ""))}
