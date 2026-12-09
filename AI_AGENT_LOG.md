# AI agent log (factual)

Agent: Claude (Anthropic) working in a sandbox without a browser, provider keys, real recordings or access to the speech providers' network. The owner ran all real-device and live-provider steps and reported results.

| Session | What was approved | What happened | Evidence | Not done / not verified |
|---|---|---|---|---|
| Build 1 | Five-stage master specification | Backend, frontend, migrations, tests, docs, deployment files | 103 tests; build/lint/typecheck; migration on the original database | Real browser, real speech |
| P-01 | Sarvam and Ollama support | Updated providers from Sarvam's docs; 30 s chunking; tests with real ffmpeg | 113 tests | Live provider calls |
| S-03 | Fully voice-driven flow (updated proposal) | Hands-free loop, AI department/location, spoken contact, blocked words, officer audio first, migration 0003 | 134 tests; real-server smoke test; legacy DB upgrade | Browser behaviour of the loop |
| S-04 | Automatic language identification | Auto language, key terms, service-failure handling, evaluation script | 158 tests; real-server smoke test | Accuracy on real speech; browser |
| S-01 | Governance records and PBL report | This record set | tests re-run (docs only) | n/a |
| S-05 | Conversation core (all clips linked, edit one answer, junk/silence, reminders, resume) | Backend, migration 0004, frontend, 52 new tests; the tests exposed and fixed a pending-question bug | 210 tests; real-server smoke test; legacy DB upgrade | Browser behaviour of reminders, pause, chips |

| S-05.1 | Fixes from the owner's manual test (recordings not visible after editing the problem; two words accepted as a complaint) | Reproduced the edit scenario in a test: the server had saved every clip, the admin screen hid them in a collapsed unlabelled list. Added purpose labels (migration 0005), highlighted the corrected problem statement, tightened the short-statement gate | 217 tests; typecheck, lint, build | Owner re-test in Chrome |
| S-05.2 | "Solve the error" (every recording failed) and the owner's instruction file | Found HTTP 400 from Sarvam speech in the owner's log; the provider's message was not captured. Added error capture, one retry without key terms, tests; wrote `OWNER_INSTRUCTIONS.txt`; single-zip delivery | 219 tests | Root cause of the 400 not yet confirmed (no access to Sarvam from the build environment) |
| S-05.3 | Audio failure with HTTP 200 and background-noise auto-stop problem (owner's Dev Tools report) | Reviewed the recorder: the speech detector was unreliable with room noise; replaced it, added browser noise cancellation, server loudness analysis, silent-clip guard, denoised copy, diagnostic script; 14 new tests | 225 backend tests, 9 detector tests, tsc, eslint, build | Real microphone test and a real Sarvam reply for a real clip: owner runs `diagnose_audio.py` |
| S-01.1 | Add the credit-efficient prompt to the universal master prompt and use it from now | Read the docx once; stored it; merged with governance into one prompt; updated agent instructions and owner instructions; no tests run (docs only) | none run | n/a |

Incidents: the build environment was reset between sessions and the working copy was lost; it was restored from the git bundle delivered to the owner (no data lost).  a Sarvam key was pasted in chat (KI-11); it was kept out of every package and file in the repository.
