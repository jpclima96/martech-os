"""Phase 2 of the closed loop: the world reacts to what the stack decided.

Phase 1 (`mos simulate`) emits the history period in full but, for the launch cohort, only what
happens up to each lead's decision moment (lead created + decision_day). The stack then scores the
launch leads (L3) and the activation layer randomises them into AI nurture or holdout (L4).

`respond(assignments)` will then reveal, for each launch lead, the outcome of the arm it was
assigned — Y1 for treatment, Y0 for holdout, from the potential outcomes stored in the truth file —
and emit the post-decision events: nurture or newsletter emails, trials, subscriptions.

Contract (implemented in Step 4):
    assignments: one row per launch lead with columns
        lead_id (str), arm ("treatment" | "holdout"), assigned_at (UTC timestamp)
    effect: appends post-decision events to the landing zone, ready for `mos collect`.
"""

from __future__ import annotations

from pathlib import Path


def respond(assignments: Path) -> None:
    raise NotImplementedError(
        "The response phase arrives in Step 4, once the activation layer produces assignments."
    )
