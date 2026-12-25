# Contributing to Local Data Copilot

Issues and pull requests are welcome in English or Vietnamese. Start with a small reproducible example using synthetic data.

1. Read the [architecture](docs/current/ARCHITECTURE.md) and [verification status](docs/current/CURRENT_STATUS.md). Check whether a behavior is implemented, proposed or waiting for live verification.
2. Work on a topic branch. Keep source inputs read-only by default and constrain writes to the chosen destination. Preserve permission checks, revision binding and third-party notices.
3. Exercise the affected journey with synthetic copies. Run the [development checks](README.md#run-the-development-checks) from the repository root. Include an expected result calculated independently from the code under review.
4. Describe the behavior change, affected feature, commands run, observed results and any skipped live steps in the pull request. Clearly label simulated Office or MCP results.

For an issue, include the revision, operating system, runtime versions, steps to reproduce and expected versus actual behavior. Remove personal paths, tokens, real cell values, workbook binaries and private project files. Never post credentials or sensitive vulnerability details in public issues.

By contributing, you agree that your contribution is licensed under the project's [Apache License 2.0](LICENSE). Only submit work you are entitled to share.
