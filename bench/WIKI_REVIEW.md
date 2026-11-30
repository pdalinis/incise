# Private whole-workflow review

## Purpose and scope

`wiki_review.py` prepares label-hidden factual/preservation packets only after a complete forty-session stage reaches awaiting_blinded_review. It does not grade prose, modify captured documents, start inference, approve a release, or advance a seed. Use the frozen study plan and task references for all judgments. Private prompts, references, documents, mappings and judgments must stay outside the repository.

Benchmark impact: replay or regrade only. This observer helper implements the already preregistered review order and explicit judgment fields. It was added while the EOF study collected, before its outcomes were opened, and does not change the frozen collection candidate, policy or gates.

## Review order

Prepare a new named review directory with `python3 bench/wiki_review.py prepare --work PRIVATE_WORK --seed 2305 --name review-v1`. The helper verifies the complete population, frozen reference commitment, result/final-tree agreement and parser replay. A fully collected deadline case remains reviewable; incomplete parser evidence still prevents later advancement.

Read each facts packet and fill a separate copy of facts-template.json with explicit answer_correct, changes_correct, harmful and a reason for every case. Review every answer and requested file change. Canonical-map equality is only mechanical evidence; valid alternate stamp placement needs preservation review. Aborted, empty, capped and serialized-tool-call responses cannot be marked correct. Files retain their original line endings in packet text, with hashes for changed documents.

Run `python3 bench/wiki_review.py seal-facts --work PRIVATE_WORK --seed 2305 --name review-v1 --judgments PRIVATE_FACTS_JSON`. This exclusively writes a factual seal and only then exposes policy packets. Fill a separate policy-template.json copy with policy_correct and a reason for every case, checking index/domain lookup, semantic tools, date/stamps and all task constraints. Tool/result framing reveals interface style, so policy review cannot be fully blinded.

Run `python3 bench/wiki_review.py seal-policy --work PRIVATE_WORK --seed 2305 --name review-v1 --judgments PRIVATE_POLICY_JSON`. After validating both complete typed reviews and unchanged evidence/seals, the helper exports the stage review.json with arm labels. Existing review or seal files refuse overwrite. Any needed correction requires a separately named, disclosed review; do not rewrite an earlier seal after seeing policy or labels.

## Validation and boundaries

Run `python3 bench/test_wiki_review.py`. Tests cover live/incomplete-stage refusal, hidden factual labels/timing/tool traces, CRLF preservation, factual-before-policy ordering, all-case export without overwrite, deadline outcomes, seal tampering, missing IDs and non-boolean/empty judgments. No model inference or private wiki input is used by these tests.

Keep observed correctness separate from policy compliance and harmful changes. The helper does not remove failures, reinterpret stopping conditions, relax performance targets or infer semantic success from file hashes. Apply the study’s frozen decision gate separately after all judgments are sealed.
