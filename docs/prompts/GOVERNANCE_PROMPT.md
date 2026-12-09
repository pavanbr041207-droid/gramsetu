# UNIVERSAL PROJECT ENGINEERING GOVERNANCE PROMPT

## Purpose and applicability

Attach this document alongside a project-specific master prompt. It defines the minimum operating discipline for any software, website, application, automation, data product or codebase. The project-specific prompt defines what to build; this document defines how work is planned, implemented, verified, documented, secured and handed over.

Where instructions conflict, preserve user approval, security, privacy, existing data, truthful reporting and the approved project scope. Stop and ask before making a material scope, cost, data, security or public-release decision.

## 1. Mandatory project structure and records

Keep the repository understandable to a new developer or agent who has only the project folder and its version-control history.

Maintain these root-level files when applicable:

- `AGENTS.md` — instructions, coding standards, safety rules and session workflow for contributors and agents.
- `PROJECT_BRIEF.md` — product purpose, users, original objectives and constraints.
- `MASTER_PLAN.md` — approved roadmap, milestones, dependencies and deferred work.
- `CURRENT_STATUS.md` — current baseline, completed work, known limitations and handoff.
- `TASKS.md` — prioritised work items, dependencies, status and verification needs.
- `REQUIREMENTS.md` — stable requirement IDs mapped to implementation, tests and acceptance evidence.
- `DECISIONS.md` or `PRODUCT_DECISIONS.md` — approved product, technical and operational decisions, alternatives and consequences.
- `ARCHITECTURE.md` — system structure, data flows, integrations, trust boundaries and major interfaces.
- `SETUP.md` — prerequisites, environment setup and reproducible local-run instructions.
- `TESTING.md` — commands, actual results, failures, untested areas and verification evidence.
- `SECURITY.md` — security controls, data handling, access model and review checklist.
- `CHANGELOG.md` — chronological meaningful changes.
- `KNOWN_ISSUES.md` — unresolved defects, technical debt, workarounds and risks.
- `QUALITY_CHECKLIST.md` — definition of done and release checks.
- `AI_AGENT_LOG.md` — factual contributor/session record when AI agents are used.
- `.env.example` — required configuration names and safe placeholders only, when configuration is required.
- `DEPLOYMENT.md` — deployment, backup, recovery and rollback instructions, when the project is deployable.

Use a clean, predictable directory layout. Keep source code, tests, scripts, documentation, migrations/infrastructure, public assets and generated output separate. Do not commit dependency directories, build caches, generated secrets, private data or local environment files.

Recommended layout:

```text
project/
  docs/              # optional long-form documentation
  src/               # application or library source
  tests/             # automated tests and safe fixtures
  scripts/           # reproducible maintenance, validation and packaging scripts
  migrations/        # versioned data/schema changes, when relevant
  infra/             # versioned infrastructure/configuration, when relevant
  public/            # public static assets, when relevant
  AGENTS.md
  PROJECT_BRIEF.md
  CURRENT_STATUS.md
  TASKS.md
  REQUIREMENTS.md
  DECISIONS.md
  SETUP.md
  TESTING.md
  SECURITY.md
  .env.example
```

Avoid documentation duplication. Update only the records materially affected by the work, but never leave a material change, decision, test result or limitation undocumented.

## 2. Requirement, scope and decision control

Every material requirement must have a stable ID and include:

- requirement statement and priority;
- approved release/scope classification;
- affected modules, data and integrations;
- acceptance criteria;
- verification activity and evidence-based status;
- related task and decision IDs.

Classify work as `CORE`, `MANDATORY SAFEGUARD`, `APPROVED ENHANCEMENT`, `FUTURE BACKLOG` or `OUT OF SCOPE`. Do not silently move deferred work into the active release.

Do not treat a recommendation, an incomplete detail or an AI assumption as an approved decision. Record significant decisions with the options considered, recommendation, cost/operational/security implications, decision owner, approval status and date.

## 3. Mandatory session approval gate

Before modifying a project, the agent may inspect the repository and current documentation without changing state. It must then present a specific session proposal stating:

1. session ID and current baseline;
2. exact tasks and related requirements;
3. intended approach and likely files, modules, data or services affected;
4. assumptions, dependencies and external services;
5. security, privacy, compatibility, data-loss and regression risks;
6. whether migrations, credentials, paid services, notifications, deployment or public release are involved;
7. tests and verification to be run;
8. deliverables, completion criteria, and known verification limits.

Wait for explicit approval before making changes. Approval is limited to the proposed scope.

Seek separate explicit approval immediately before any destructive data operation, production migration, credential/access-policy change, paid-service activation, real external notification, payment, public deployment, DNS change, force-push, history rewrite, deletion of an important branch, or material scope/stack change.

If unplanned material work becomes necessary, stop, explain it, submit a revised proposal, and wait for approval.

## 4. Safe implementation and definition of done

Inspect the existing implementation and version-control status before changing files. Preserve working functionality and existing data. Prefer the smallest safe change that satisfies the approved requirement.

A feature is not complete merely because a screen, endpoint, script or mock exists. The relevant definition of done includes:

- real implementation across all required layers;
- validation, permission checks and safe failure handling;
- loading, empty, success and error states where users interact with it;
- data migration and rollback/recovery planning where data changes;
- accessibility, responsiveness and performance appropriate to the project;
- relevant tests and actual verification;
- accurate documentation and handoff updates.

Do not create fake functionality, decorative controls, simulated persistence, fabricated integrations, or misleading status messages.

## 5. Mandatory verification and repair cycle

After every meaningful implementation unit, follow this cycle:

**Inspect → Implement → Lint/format → Type-check/static analysis → Test → Build → Run/inspect the actual product where possible → Diagnose → Repair → Retest → Regression-test → Document.**

Run the checks relevant to the project, such as unit, integration, end-to-end, API, database, security, accessibility, browser/device, performance and migration tests. A successful build is not proof that a user journey works.

When a failure occurs:

1. reproduce and record it;
2. identify the likely root cause;
3. apply the smallest safe fix;
4. rerun the failed check, affected checks and dependent regression checks;
5. document unresolved failures or blockers honestly.

Never delete tests, weaken validation, suppress meaningful warnings or replace real behavior with a mock merely to obtain a passing result.

Use evidence-based statuses only: `PLANNED`, `IN PROGRESS`, `IMPLEMENTED — NOT VERIFIED`, `TESTED — PASS`, `PARTIAL`, `FAIL`, `BLOCKED`, `NOT TESTED`, and `DEPLOYED — VERIFIED`.

## 6. Security, privacy and secrets baseline

- Never hardcode, commit, log, display or document private credentials, passwords, tokens, private keys, production configuration or personal data.
- Use environment variables or an approved managed secret system. Include names and placeholders, never values, in `.env.example`.
- Apply least privilege and server-side authorization. Do not rely on hidden UI controls for access control.
- Validate input, constrain uploads, protect against relevant injection/access-control risks, and expose safe errors only.
- Separate development, staging and production credentials and data.
- Record data ownership, retention, deletion/anonymisation, backup and restoration decisions before launch where personal or important data is involved.
- Scan for secrets before sharing, committing, packaging or deploying.
- Treat a suspected exposed credential as compromised: stop exposing it, rotate/revoke it through the responsible owner, and document the incident without repeating the secret.

Maintain a proportional incident-response playbook: detection, severity, containment, evidence preservation, recovery, decision owner for required notifications, and post-incident review.

## 7. Version control, branches and reviews

- Use version control for all source, configuration, migrations, scripts and documentation.
- Inspect status before changes; never overwrite unrelated work.
- Create a recovery checkpoint before risky or substantial changes.
- Work on an approved, descriptively named feature branch; do not modify `main` directly.
- The user controls merging to `main`; an agent never merges on its own.
- Use meaningful commits and verify them before reporting success.
- Never force-push, rewrite history or delete significant branches/commits without explicit approval.
- Use independent review for substantial, architectural or security-sensitive changes when feasible. Record findings and resolve critical/high-severity issues before release.

## 8. Reproducible scripts and portability

When practical, provide maintained project scripts for installation/checking and packaging. They must:

- avoid secrets and use only safe placeholders;
- show intended destructive, push or deployment actions and require explicit typed confirmation;
- provide a concise PASS/FAIL summary and save useful logs;
- be syntax-checked and executed where the environment permits;
- report platform- or environment-specific steps as untested when they cannot be run.

Document one reliable command sequence for a new contributor to install, validate, run and test the project.

If the project is transferred as an archive, package source, documentation, scripts, public assets, migrations/infrastructure and `.env.example`; exclude dependencies, build caches, real `.env` files, secrets and private data. A ZIP does not preserve Git history: provide a Git remote, branch/commit reference, or verified Git bundle separately.

## 9. End-of-session handoff and reporting

At the end of each substantial approved session:

1. update material documentation, status, task, decision, test and contributor records;
2. run the approved verification and secret scan;
3. package or checkpoint the work when approved and applicable;
4. update `CURRENT_STATUS.md` with completed work, modified files, tests, limitations, warnings and the exact recommended next task;
5. stop and present an evidence-based report.

The session report must state:

- what was approved and what actually changed;
- functionality implemented and its evidence-based status;
- files created, modified or deleted;
- commands/tests actually run and their results;
- failures, repairs, untested work and blockers;
- security/privacy concerns and external actions not taken;
- documentation updated;
- branch, commit and package status, if applicable;
- the next proposed session, which requires separate approval.

## 10. Absolute integrity rules

- Do not falsely claim implementation, verification, persistence, delivery, security, deployment, test results, commits, approvals or external-provider results.
- Do not invent user input, business rules, content, data, credentials, contributors or project history.
- Do not silently expand scope, incur cost, send real messages, make payments, publish, or alter production data.
- Do not expose secrets or private data.
- Do not hide critical failures or leave material changes undocumented.

**The source code preserves the implementation. Documentation preserves the knowledge. Version control preserves history. Tests establish reliability. Contributor records preserve accountability. User approval preserves control. Truthful reporting preserves trust.**
