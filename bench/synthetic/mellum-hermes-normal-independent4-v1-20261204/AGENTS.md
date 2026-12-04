# AGENTS.md

## Editing markdown

For tables, task lists, sections, and frontmatter in `.md` files, use `table_edit`, `list_edit`, `section_edit`, and `frontmatter_edit` rather than raw patching or whole-file writes.

Never reconstruct a Markdown file that contains structure you can address semantically. Re-emitting the document can lose column padding, escaped pipes, list indentation, line endings, trailing whitespace, final newlines, rows, or section subtrees. A request to “change nothing else” is a reason to use the narrowest structured operation.

Inspect before editing. Use `md_tables`, `md_lists`, or `md_outline` to discover addresses and column names. Use `table_get` when current row values are needed. If structured tool bindings are unavailable, invoke the corresponding `incise` CLI read or edit operation; do not fall back to reconstructing the file. A host-provided inspection receipt satisfies this requirement when it records actual version-matched Incise readers at the edit input hash and the edit is guarded by that same hash. Prepared operations already resolve their targets through Incise. Do not repeat unchanged discovery or claim model-issued reads when only the host performed them.

Addresses are based on headings, column values, item text, frontmatter keys, and ordinals rather than line numbers. If an operation refuses an address or payload, read the remedy and retry with the corrected semantic call. Do not bypass a refusal with a raw patch.

Use a raw patch for Markdown only when changing prose inside an existing paragraph and no structured operation represents that change. Creating the initial root of a new document may also require a minimal bootstrap edit; perform later structural changes with Incise.

This is a correctness rule, not a formatting preference. In the recorded baseline, direct edits completed 60% of table tasks, 63% of list tasks, and 19% of section tasks, with data loss in 10%, 2%, and 28% respectively. The adopted Incise interfaces materially improved those results under the measured conditions. See `bench/FINDINGS.md` for exact scopes, retries, and caveats.

To remove a whole table, use `incise table-delete` with the resolved table address and explicit `--confirm`; do not patch the table lines or rewrite the file. The model-facing `table_edit` schema does not publish this action yet, so use the CLI path after inspecting with `md_tables` or `incise tables`.

After an Incise mutation, or when asked to validate a Markdown file, use the version-matched Incise checker. A host-provided verified `incise-check` receipt for the final file hash satisfies this requirement; report its actual status and findings without claiming to have loaded a skill or issued a checker call yourself. Otherwise explicitly load the packaged `incise-check` skill when the host offers it and call `md_check`; if it is unavailable, run `incise check FILE --json`. Treat `automatic`, `explicit`, and `manual` findings differently: use a hash-guarded safe fix only for automatic repairs, invoke an explicit finding’s named semantic operation only with matching user intent, and report manual findings instead of patching around them. Recheck after any repair and stop if the report makes no progress.

## This disposable project

Work only on the project files named in the request. These are disposable public-document copies. Do not install software, contact external services, or create commits unless explicitly requested. Normal file and terminal tools may inspect the project; structural Markdown mutations must use Incise. Existing informational alignment findings are intentional fixtures and do not authorize reformatting. Never change this instructions file as part of a document task.

Do not delegate tasks or invoke other models. Do not modify Git history or configuration. Use only local tools needed for the requested document work.
