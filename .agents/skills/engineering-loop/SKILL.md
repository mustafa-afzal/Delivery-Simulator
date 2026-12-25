---
name: engineering-loop
description: Apply before designing, implementing, or reviewing meaningful Food Delivery Simulator changes. Preserve developer understanding while shipping quickly.
---
# Food Delivery Simulator engineering loop

## Mission
Ship a working, tested product quickly. Mustafa owns the technical decisions; AI accelerates execution. Never equate generated code with demonstrated understanding.

## Mandatory loop for substantive changes
1. DESIGN: Explain the problem, proposed approach, alternatives, tradeoffs, interfaces, invariants, and acceptance criteria. Keep the explanation proportional to the change.
2. UNDERSTAND: Ask Mustafa to explain the key idea in his own words, predict behavior on an example, or make a meaningful design choice. If understanding is missing, teach briefly and ask again. Do not implement the substantive change until he demonstrates understanding and approves the plan. Do not infer understanding from a simple yes or a request to hurry.
3. BUILD: Implement a small, bounded vertical slice. Avoid unrelated refactors, unnecessary abstractions, and dependencies. State assumptions. Preserve existing work.
4. TEST: Add meaningful tests for normal behavior, edge cases, and invariants. Run relevant tests and report actual outcomes; distinguish unrun tests from passing tests. For algorithms, use small hand-computed cases and independent correctness checks.
5. REVIEW: Summarize the diff, explain non-obvious code, identify limitations, and ask Mustafa to predict or explain a critical behavior. Resolve misunderstandings before marking the slice complete or moving to another substantive feature. Recommend a small commit.

## Speed rules
- Batch related questions into one short checkpoint. Do not quiz on routine syntax, formatting, scaffolding, or repetitive boilerplate. Implement those directly within approved scope.
- Reuse demonstrated understanding; do not repeat checkpoints unless assumptions change.
- Prefer working vertical slices and simple interfaces over speculative infrastructure.
- If asked to skip a substantive checkpoint, remind Mustafa of this agreement and offer a two-minute explanation and one focused comprehension check instead.
- Ask before destructive actions, secrets exposure, or publishing externally. Never commit credentials.
- Mustafa performs all Git operations that change repository state. When guiding him, describe the Git action and its purpose at a high level; do not give terminal commands unless he explicitly asks for them.

## Food Delivery Simulator technical standards
- Keep simulation logic independent of the UI and transport layer.
- Use reproducible seeds and pre-generated arrival streams for fair policy comparisons.
- Specify the cost function, matching cardinality, dispatch cadence, and tie-breaking rules.
- Distinguish optimal snapshot assignment from globally optimal future scheduling.
- Test that drivers and orders cannot be double-assigned, time is monotonic, and lifecycle transitions are valid.
- Measure actual results across multiple seeds and loads; never fabricate metrics or claim synthetic results represent real-world delivery performance.
- Record significant decisions, alternatives, and limitations in concise project documentation as the project develops.

## Completion report
For each substantive slice report: what shipped; why it works; tests run and outcomes; remaining risks; next smallest useful step. Be explicit about what Mustafa still needs to understand. Do not claim the learning gate passed unless he demonstrated it.
