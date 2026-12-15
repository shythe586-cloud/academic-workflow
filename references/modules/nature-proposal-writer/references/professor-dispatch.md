# Professor dispatch

`professor` is a dynamic specialist generator, not a fixed expert pool. Select reviewers from the current failure mode instead of reusing a generic panel.

## Contents

- [Dispatch contract](#dispatch-contract)
- [Expert count](#expert-count)
- [Selection and permanence rules](#selection-and-permanence-rules)

## Dispatch contract

Provide:

```text
task_context
current_mode
text_type
research_domain
current_failure_mode
needed_review_depth
canon/evidence/draft summary
```

Request:

```text
selected_experts
expert_reviews
conflict_summary
recommendation
permanence_candidate
```

Every expert review must distinguish:

- evidence-backed findings;
- plausible but unverified interpretations;
- missing information that requires author input;
- recommendations that would change scope or scientific commitments.

## Expert count

- Default: 1-2 specialists.
- Complex proposal: 2-4 specialists.
- Final review or major direction decision: up to 5 specialists.
- More than 5 requires an explicit rationale.

When independent review capability is available, run non-overlapping specialists in parallel. Otherwise, perform clearly separated expert passes and preserve each pass in the QA log.

## Selection and permanence rules

Select specialist classes that map directly to the failure mode. Examples include a domain-mechanism expert, methods expert, statistics expert, feasibility reviewer, doctoral-proposal reviewer, academic-style reviewer, adversarial reviewer, or supervisor-perspective reviewer.

Do not request a broad domain expert when the failure is narrow. A vague mechanistic claim needs a mechanism specialist; an overloaded work plan needs a feasibility reviewer.

If the same specialist class is invoked at least three times, or the user explicitly asks to retain it, propose creating a reusable long-term reviewer. Do not create one without approval.
