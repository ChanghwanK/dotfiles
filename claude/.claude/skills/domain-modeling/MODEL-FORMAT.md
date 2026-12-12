# Domain Model Diagram Format

Model diagrams live in `docs/domain/{context}.md` (single context: `docs/domain/model.md`). In a multi-context repo, put the file next to that context's `GLOSSARY.md` as `docs/domain/model.md` under the context directory.

Create the file lazily: only when the first aggregate boundary or lifecycle is resolved.

The file records the model as it is now. Why a boundary was drawn this way belongs in an ADR, not here.

## Template

````md
# {Context Name} model

## {Aggregate Name}

{One sentence: what this aggregate protects.}

```mermaid
classDiagram
  namespace SlotAggregate {
    class Slot {
      <<Aggregate Root>>
      SlotId id
      reserve(member) Reservation
    }
    class Reservation {
      <<Entity>>
      MemberName member
      ReservationStatus status
    }
  }
  class ReservationStatus {
    <<Value Object>>
  }
  Slot "1" *-- "*" Reservation
  Reservation --> ReservationStatus
  note for Slot "Invariant: one active Reservation per member per Slot"
```

| Invariant | Enforced by |
|-----------|-------------|
| One active **Reservation** per member per **Slot** | {domain code owner}, {storage guarantee, e.g. unique constraint} |

### {Entity} lifecycle

```mermaid
stateDiagram-v2
  [*] --> RESERVED: reserve on an empty Slot
  [*] --> WAITING: reserve on a full Slot
  WAITING --> RESERVED: policy promotes first waiting
  RESERVED --> CANCELED: member cancels
  WAITING --> CANCELED: member cancels
```
````

## Rules

- **One aggregate per class diagram.** The `namespace` is the consistency boundary: everything inside is read and written together to keep its invariants. Types from other aggregates appear outside the namespace, referenced by ID only.
- **Names are glossary terms.** Every class, state and transition label uses a `GLOSSARY.md` term. If a name is missing from the glossary, resolve the term first.
- **Show only what the invariants need.** Fields: identity plus the data an invariant depends on. Methods: only the commands that check an invariant. Leave out getters, DTOs, persistence and framework types.
- **Every invariant gets a row.** "Enforced by" names the owner in domain code and, when concurrent requests could break it, the storage guarantee (unique constraint, lock, version column). A row with no storage guarantee says why none is needed.
- **Draw a lifecycle only for entities with transition rules.** Label each transition with the command or policy that causes it. Skip entities whose status is a plain field.
- **Keep each diagram under about 9 nodes.** Past that, the aggregate is probably two aggregates, or the diagram shows detail the invariants do not need.
- **Context relationships stay in `GLOSSARY-MAP.md`.** Do not duplicate them here.
