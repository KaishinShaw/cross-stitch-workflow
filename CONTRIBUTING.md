# Contributing

1. State a concrete regression and an independently checked expectation. Use synthetic data.
2. Run one failing test before implementing a behavior. Fix test setup errors first.
3. Implement the smallest change, verify the test, then refactor while green.
4. Run docker/check and inspect generated artifacts. Record the failing behavior and verification command in the same commit as the tests and implementation.
5. Keep the English and Simplified Chinese guides in sync. Exclude private material, paths, credentials, binary dependencies and generated files from all commits. Publish only after reviewing the full history.

Use GPL-2.0-or-later for code and CC0 for original example artwork. Cite upstream sources.

For native edits, add a small round trip with the test-only stock editor. For OXS, use literal XML and a counterexample that should fail. For print changes, assert both numeric page metadata and the rendered content at known positions. Keep single-strand totals independent of layer and overlap counts. Follow the [release checks](docs/en/verification.md) before tagging.

When adding or removing files, review the staged paths for privacy first. Refresh the source manifest with `git ls-files | LC_ALL=C sort > docker/source-files` after staging the intended paths. Include the manifest in the same commit.
