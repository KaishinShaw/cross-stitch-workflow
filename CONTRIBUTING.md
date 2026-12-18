# Contributing

1. State a concrete regression and an independently checked expectation. Use synthetic data.
2. Run one failing test before implementing a behavior. Fix test setup errors first.
3. Implement the smallest change, verify the test, then refactor while green.
4. Run docker/check and inspect generated artifacts. Record the failing behavior and verification command in the same commit as the tests and implementation.
5. Keep the English and Simplified Chinese guides in sync. Exclude private material, paths, credentials, binary dependencies and generated files from all commits. Publish only after reviewing the full history.

Use GPL-2.0-or-later for code and CC0 for original example artwork. Cite upstream sources.
