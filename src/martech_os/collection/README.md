# L1 · Data collection

> Article: *"Capture events and records from every touchpoint."* Consent belongs here too.

**In this project (Step 1)**
- A **tracking plan** (`tracking_plan.yaml`): every event, its properties, types, owner, PII flags and
  the consent it requires.
- **Data contracts** generated from the tracking plan (JSON Schema, versioned).
- **Validation with quarantine**: events that break the contract are kept aside with a reason, never
  silently dropped or silently loaded.
- **UTM normalisation** against a controlled vocabulary (`Meta`, `facebook`, `fb` → `meta`).
- Raw load into the warehouse's `raw` schema.

**Inputs → outputs:** simulator events → validated raw tables + a quarantine table.

**Pitfall it guards against:** skipping governance — consent is captured *with* the event, because
every downstream layer must know what it may use.

**Status:** planned — Step 1.
