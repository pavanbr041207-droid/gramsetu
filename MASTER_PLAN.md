# Master plan

Sessions need individual approval (see `AGENTS.md`). The owner approved this order on 2026-11 (conversation); each session still ends with a report.

| Session | Scope | Status |
|---|---|---|
| Build 1 | Original five-stage implementation (identity, speech/AI, audio evidence, administration, security) | DONE |
| P-01 | Sarvam / Ollama provider patch (30 s chunking, saaras, bulbul) | DONE |
| S-03 | Fully voice-driven conversation | DONE, browser-unverified |
| S-04 | Automatic language identification | DONE, browser-unverified |
| S-01 | Governance records, requirement checklist, bug list, AI/API inventory, PBL report (docs only) | DONE |
| S-05 | Conversation core: link every recording, edit one answer by voice, junk and silence prevention, two reminders then pause/resume | DONE (page behaviour browser-unverified) |
| **S-06** | Strict multilingual abusive-language rewrite; officer translation (Kannada/Hindi/English) | NEXT |
| S-07 | Citizen screen: animated logo, menu drawer with three logins, globe, one-screen layout, tracking with officer phone, hierarchy chart, single-tap start | PLANNED |
| S-08 | Complainant photo capture (optional, consent, private, retention) | PLANNED |
| S-09 | Admin portal: clickable analytics lists, employee form, photo delete/default, state field, scrolling panels, department reports | PLANNED |
| S-10 | Employee workflow: appointments (serial numbers), forward to admin with reason, admin appointment desk | PLANNED (migration) |
| S-11 | Taluk role, hierarchy entities, jurisdiction scoping, Taluk statistics | PLANNED (migration; tenancy decision) |
| S-12 | End-to-end testing, regression, final report | PLANNED |
| S-02a | Gemini as first speech/understanding provider | DEFERRED (owner has not chosen scope or data policy) |
| Later | GPS and ward/area resolution (old S-05 proposal); redesign of the office portal (Stage 6); responsive audit (Stage 7) | FUTURE BACKLOG |

Dependencies: S-06 needs S-05 (edit/junk flow). S-10 and S-11 need migrations tested on real data. S-12 needs the owner's browsers, phones and recordings.
