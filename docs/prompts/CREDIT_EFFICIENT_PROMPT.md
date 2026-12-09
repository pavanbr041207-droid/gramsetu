# Credit-Efficient Development and Minimal Verification
*Reusable development prompt (verbatim text of the owner's file `Credit_Efficient_Development_Prompt.docx`; the original also sits beside this file. The original names "ClassVoice": in this project read it as the approved GramSetu requirements.)*

## CREDIT-EFFICIENT DEVELOPMENT AND MINIMAL VERIFICATION

### Primary objective
Deliver the approved ClassVoice requirements while using available coding-agent credits carefully. Prioritise correct, complete implementation. Preserve security, correctness, and honest reporting.

### Efficient implementation
1. Read governing instructions and relevant project files once per session. Do not reread unchanged material.
2. Inspect Git status and only the files relevant to the approved work. Expand the review only when evidence requires it.
3. Reuse existing architecture and valid results. Avoid unrelated refactoring, duplicate code, repeated planning, exhaustive test generation, and long output dumps.
4. Group related changes into an efficient implementation pass. Do not stop to report every small edit.
5. Fix clear errors while implementing. Do not launch speculative debugging or investigate unrelated warnings.
6. Keep concise notes on decisions, changed files, unresolved issues, and next steps.

### Minimal verification and approval
1. Do not run random, exploratory, duplicate, repetitive, or full-suite tests by default.
2. Before running any test or verification command, show the exact command, what it checks, and why it is necessary. Wait for the user's explicit approval.
3. Propose the smallest non-overlapping set of checks that provides useful evidence. Reuse valid results from the same unchanged code state. Do not rerun passing checks unless later changes could affect them.
4. Inspect available diagnostics and changed code first. Fix errors whose cause is clear before requesting test approval.
5. If an approved check fails, report the command, relevant error, affected behavior, and likely cause. Fix the issue before requesting approval to rerun only the failed check and any essential dependent check.
6. If tests are declined, not approved, or unavailable, report the work as NOT TESTED. Never imply that implementation alone proves it works.
7. Keep the project's required verification safeguards in force. Record any verification that remains outstanding.

### Completion and reporting
Before reporting a milestone complete, review the approved requirements, changed files, immediate integration points, and Git status. Report actual implementation, verification status, known issues, and any work that remains. Do not expand scope without approval.

Use these statuses accurately: IMPLEMENTED, VERIFIED, NOT TESTED, BLOCKED, and KNOWN ISSUE.

### Credit budget and ZIP handoff
At the start of an approved implementation session, state that the final ZIP is expected after approved milestones and agreed verification are complete, unless the user requests earlier packaging. Do not promise an unsupported delivery date; identify the planned delivery point.

Before packaging, briefly state the intended contents and exclusions. Include the project source, required documentation, configuration templates, migrations, necessary scripts, and public assets. Exclude secrets, personal data, local environment files, dependencies, build caches, temporary files, and unnecessary generated artifacts.

Create the ZIP only when the approved packaging point is reached. Verify that it exists, opens, and contains the intended files. Report its exact path and packaging status.

### Working principle
Maximise correct, maintainable implementation per unit of available coding-agent credits. Minimise overhead without sacrificing essential safeguards or truthful reporting.
