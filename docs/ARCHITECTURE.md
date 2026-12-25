# Architecture

MyFlow serves a same-origin HTML, CSS, and JavaScript client from FastAPI. A Pydantic model validates a single-trigger directed acyclic graph. SQLite stores workflow revisions, run snapshots, timelines, and credit reservations.

## System

```mermaid
flowchart LR
    U["User"] --> B["Browser: voice, text, procedure file"]
    B --> A["FastAPI"]
    A --> S["Sarvam APIs: Saaras, 105B, Bulbul, Translate"]
    S --> A
    A --> V["Workflow schema validation"]
    V --> B
    B -->|"Start sandbox run"| A
    A --> E["Deterministic runtime"]
    E --> D["SQLite: revisions, snapshots, timeline"]
    E --> O["Sandbox outbox"]
    O --> B
```

Document AI has a reviewer-only PDF import path. The live job failed during verification. Text and Markdown procedure files can be opened locally in the browser.

## Voice-to-workflow

```mermaid
flowchart LR
    A["Record or upload"] --> B["Saaras transcript"]
    B --> C["Edit and submit"]
    C --> D["105B structured response"]
    D -->|"Clarification"| C
    D -->|"Proposed graph"| E["Pydantic validation"]
    E --> F["Review and confirm on canvas"]
    F --> G["Test run"]
    G --> H["Timeline and sandbox outbox"]
    F -.-> I["Optional Bulbul summary"]
```

The exam pass/fail template can build its score check locally once the user supplies a threshold. Offline replay uses prepared example changes.

## Event request example

```mermaid
flowchart LR
    A["Form submitted"] --> B["Coordinator approval"]
    B --> C{"Approved?"}
    C -->|Yes| D["Send confirmation"]
    C -->|No| E["Send revision request"]
    classDef trigger fill:#aaccfc,color:#1b2638,stroke:#1b2638
    classDef approval fill:#ffc24b,color:#1b2638,stroke:#1b2638
    classDef decision fill:#faf2e5,color:#1b2638,stroke:#1b2638
    classDef pass fill:#9dd9b9,color:#1b2638,stroke:#1b2638
    classDef revise fill:#f6a08f,color:#1b2638,stroke:#1b2638
    class A trigger
    class B approval
    class C decision
    class D pass
    class E revise
```

Supported nodes include manual and form triggers, approval, approval decision, score check, notification, record, delay, and end. Each run holds the graph snapshot used to start it. Approvals resume the waiting run within the current browser session. A delayed run advances when the run list or inbox refreshes after its due time.

## Proposed hosted deployment

```mermaid
flowchart LR
    R["GitHub repository"] -.-> H["Proposed HTTPS host: single FastAPI service"]
    B["Reviewer browser"] --> H
    H --> P["Persistent volume: SQLite"]
    H --> S["Sarvam hosted APIs"]
```

The current documented configuration is a local service. A hosted single-process reviewer deployment needs persistent storage, HTTPS, edge throttling, and a reviewer gate. [Deployment guide](DEPLOYMENT.md)

## Protection boundaries

Browser sessions use a random HttpOnly, SameSite cookie. Live endpoints require reviewer access, apply origin and request-size checks, and reserve cost against the SQLite ledger. The provider key stays on the server. The sandbox uses local output records and synthetic sample data. Team identities, role-scoped approvals, and external delivery are outside the current implementation.
