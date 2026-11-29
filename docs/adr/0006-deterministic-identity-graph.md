# ADR 0006 — Deterministic identity graph; people and accounts are different keys

- **Status:** Accepted
- **Date:** 2026-11-27

## Context
The same person reaches the warehouse as several records:
- a second form fill creates a second CRM lead, with the email typed differently;
- the GA4 cookie of each device;
- the ESP's copy of the address;
- a billing account whose email is often not the lead's: a finance mailbox or a personal address.

The article calls identity resolution *"the part most teams underestimate"*. The simulator knows
the person behind every record, so whatever we choose can be measured.

## Decision
1. **Deterministic rules, no probabilistic matching.** Two records are the same person when they
   share a person-level identifier:
   - the **normalised email** (lower case, trimmed, `+tag` removed);
   - the **GA4 client id** the CRM captured in a hidden form field.
2. **Some identifiers are deliberately left out of the person graph.**
   - *Role mailboxes* (`financeiro@`, `contato@`, …): they belong to a team, not a person.
   - *Phone*: shared lines collide; measured in [identity-resolution](../identity-resolution.md).
   - *Company domain*: it identifies an **account**, not a person.
3. **Connected components by minimum-label propagation in SQL**:
   - a dbt macro unrolls a fixed number of rounds;
   - a singular test fails if the last round still changed a label, so the graph is proven
     converged on every build;
   - the person id is a hash of the component's smallest node.
4. **Accounts are modelled separately** (`dim_accounts`, keyed by company domain). Billing is
   account-level: a subscription is matched to the account by company domain, then by a contact's
   billing email. The conversion is credited to the account's first contact.

## Consequences
- Every rule is explainable to a marketer and auditable in SQL. No model to train, no threshold to
  tune.
- Precision and recall are measured against the truth by `mos scorecard`.
- **Known limit: second devices.** A cookie that never submitted a form has no deterministic link,
  and stays anonymous. A login (`user_id`) is the real fix. No guess is made.
- **Known limit: one contact per company.** The simulated world has one lead per company, so
  "credit the first contact" is exact here. With buying committees it becomes an attribution
  choice, and `dim_accounts` is where that choice would live.

## Alternatives considered
- **Probabilistic matching (e.g. Splink).** It is useful when records share fuzzy attributes. Here
  the unresolved records (second-device cookies) share nothing but a city, so it would add false
  merges, not recall.
- **Joining billing to leads on email.** This is the naive approach. It misses every subscription
  paid from a finance mailbox or a personal address: about 25% of customers in this world.
- **Recursive CTE.** It is natural in SQL, but its cost is hard to bound on a graph with cycles,
  and it gives no visible convergence check.
