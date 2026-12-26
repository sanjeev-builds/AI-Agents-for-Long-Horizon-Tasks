# From an issue to a patch

## 4. Repository workflow

```mermaid
flowchart LR
 A[User-authorized folder] --> B[Filter and hash]
 B --> C[AST graph and relevance]
 C --> D[Pin issue and test identity]
 D --> E[Reproduce failure]
 E --> F[Read relevant lines]
 F --> G[Qwen proposes exact edits]
 G --> H[Validate and publish generation]
 H --> I[Fresh containers]
 I --> J[Deliver verified.patch]
```

The source is never the edit target. Repository.ingest reads selected UTF-8 files into a new tree. Index records definitions and syntactic imports. A local module match is inferred from the dotted path. Name references do not resolve dynamic dispatch. Rank weights issue words in paths and definitions above body matches. Direct imports influence public test ordering. The benchmark specifies test_issue.py. The separate transfer run relies on automatic selection.

## 5. Hierarchical planning

```mermaid
flowchart TD
 G[Immutable repository contract] --> M1[Explore]
 M1 --> S1[Inventory and local imports]
 S1 --> M2[Reproduce]
 M2 --> S2[Read public test and run baseline]
 S2 --> M3[Investigate]
 M3 --> S3[Rank definitions and read ranges]
 S3 --> M4[Repair]
 M4 --> S4[Apply proposals and validate]
```

RepairPlanner refines one milestone at a time. Stage ordering is deterministic. The issue, target and editable set specialize the task. Qwen receives bounded excerpts and a public failure. Its structured response can replace up to eight exact substrings. Each old fragment must have one match. Each candidate starts at the original snapshot. A failed second proposal cannot cumulatively hide a broken first one. Patches must identify every desired change again.

## 6. Independent verification

```mermaid
flowchart LR
 R[Baseline failed] --> S[Check scope and content]
 S --> T[Targeted pytest]
 T --> P[Full public pytest]
 P --> H[Private inputs in fresh container]
 H --> V[Compare outputs outside container]
 V --> I[Rehash candidate]
 I --> G[Repeat acceptance and commit goal evidence]
```

The verifier checks public pytest exit and summary, rejects skips and incomplete output, compares private JSON results, and rechecks hashes. The final gate repeats the behavioral checks. TaskStateStore verifies required stages and evidence before delivery. Read-only protected files include every test and every file outside scope. No evaluated patch is automatically applied to the original.

## 7. Selective replanning

```mermaid
flowchart LR
 F[Rejected candidate] --> K[FailureClassifier]
 K -->|unsafe| B[Block]
 K -->|repairable| R[ReplanningPolicy]
 R --> P[Keep verified baseline work]
 R --> N[Replace repair obligation]
 P --> N
 N --> X[New proposal against baseline]
```

When price is 200 and the discount is 10 percent, returning a constant 180 passes one example. A zero-discount regression catches it. The controlled fault demonstration injects exactly this error. Inspect the first rejection, preserved stage IDs, new plan version and subsequent evidence. Private rejection carries no answer back to the prompt.

The interactive workflow adds a bounded RepairRevision request after a failed proposal. The model suggests up to four files, a change and behavior to preserve. The executor intersects paths with the original scope and inspects dependencies. The advice cannot change the contract. An exact repeat of a previous rejected proposal is refused before publication. The matched experiment disables this later feature.
