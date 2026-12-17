# How Hindsight Memory Is Used in DéjàDeploy

Hindsight is the core intelligence engine of DéjàDeploy — without Hindsight, reviews collapse to generic diff linting.

## 1. Memory Bank Topology
- **Per-service banks (`paykaro-svc-<service>`):** Stores incidents, config commits, deploys, agent experience, and service-scoped feedback with `skepticism=4, literalism=3, empathy=2`.
- **Org bank (`paykaro-org`):** Stores cross-service incidents and deploy-window outcomes (`day_of_week`, `hour`, `outcome`) so patterns like *"3 of the last 4 Friday evening payments deploys rolled back"* and *"who resolved incidents in service X"* are recalled across teams.
- **Feedback bank (`paykaro-feedback`):** Stores human `"relevant"` and `"not_relevant"` verdicts with explanations (`context="reviewer_feedback"`).

## 2. Retain (Write Path)
- **Incidents & Postmortems (`aretain_incident`):** Natural-language summary + error logs + Markdown postmortem retained to both service and org banks with `document_id=INC-xxxx` (idempotent across replays).
- **Deploys (`aretain_deploy`):** Timing (`Friday 18:20`) and outcome (`rolled_back`) retained in batches during the 6-month replay.
- **Incident Scribe (`POST /incidents`):** Extracts structured facts from pasted Markdown postmortems and retains them immediately.
- **Reviewer Feedback (`aretain_feedback`):** Retains `"not_relevant"` overrides so subsequent PRs stop raising false-positive warnings.
- **Agent Experience (`aretain_analysis`):** Retains DéjàDeploy's own review verdicts (`context="agent_experience"`).

## 3. Recall (Read Path)
For every PR analysis (`memory_enabled=true`), `arecall_for_pr` executes parallel targeted `arecall(..., types=["world", "experience", "observation"], include_chunks=True)` queries:
1. Config keys changed in the diff (`DB_POOL_MAX`, `KAFKA_CONSUMER_CONCURRENCY`, etc.)
2. Modified file paths
3. Past incident resolvers (`paykaro-org`)
4. Historical deploy outcomes for that service + weekday + hour (`paykaro-org`)
5. Prior reviewer feedback overrides (`paykaro-feedback` + service bank)

## 4. Reflect & Mental Models
- `areflect` synthesizes a bank-grounded pre-merge risk opinion on `paykaro-svc-<service>`.
- Three **Mental Models** per service (`What breaks <service>`, `Go-to people for <service>`, `Safe deploy windows for <service>`) are created/refreshed after replay and displayed on `/services/[id]`.

## 5. Memory OFF Baseline
Setting `memory_enabled=false` bypasses all `arecall` / `areflect` calls and memory heuristics without deleting any data, enabling live side-by-side before/after comparison on `/pr/[n]`.
