"""Explore every placement of one outstanding commit across a recovery attempt."""
from itertools import permutations


def schedules(policy):
    # Only the original commit is free to move. The recovery path stays ordered.
    steps = {
        "retry": ("write", "save"),
        "lookup": ("read", "write", "save"),
        "atomic": ("claim_and_write", "save"),
    }[policy]
    for order in permutations(("original", *steps)):
        if tuple(x for x in order if x != "original") != steps:
            continue
        effects = 0
        saved = None
        receipt = None
        for event in order:
            if event == "original":
                if policy != "atomic" or effects == 0:
                    effects += 1
            elif event == "read":
                receipt = effects or None
            elif event == "write" and receipt is None:
                effects += 1
                receipt = effects
            elif event == "claim_and_write":
                effects = max(1, effects)
                receipt = effects
            elif event == "save":
                saved = receipt
        if saved not in range(1, effects + 1):
            raise ValueError(order)
        yield order, effects, saved


if __name__ == "__main__":
    for policy in ("retry", "lookup", "atomic"):
        for order, effects, saved in schedules(policy):
            print(policy, " -> ".join(order), f"effects={effects} saved={saved}", sep=" | ")
