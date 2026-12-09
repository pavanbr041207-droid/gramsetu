# GRAM SETU – COMPLETE DEVELOPMENT MODIFICATION & IMPROVEMENT REQUIREMENTS

**Instruction to the Coding Agent:**

Act as a senior full-stack developer, AI engineer and experienced QA tester. Analyse the existing Gram Setu project before making modifications. Do not rebuild the project from scratch or unnecessarily replace existing functionality.

First understand the existing architecture, frontend, backend, database, APIs, AI providers and current conversational workflow. Identify what is already implemented, partially implemented and missing. Then implement the requirements below while preserving working functionality.

Do not use mock functionality when a real implementation is required. Do not claim a feature works without testing it.

---

# PAGE 1 – CITIZEN PORTAL AND CONVERSATIONAL EXPERIENCE

### 1. Minimise screen interaction
- Since Gram Setu is a conversational complaint-registration system, minimise the number of times citizens need to touch the screen.
- The citizen should be able to complete most of the complaint-registration process through voice interaction.

### 2. Automatic speech monitoring and silence handling
- Wait for the citizen to speak after the microphone becomes active.
- Detect pauses in speech.
- If the citizen pauses for too long, provide one or two voice reminders.
- If there is still no response, pause or terminate the session safely.
- Prevent incomplete or meaningless complaints from being registered automatically.
- Provide retry and resume options instead of silently rejecting genuine complaints.

### 3. Actively monitor audio
- The current experience appears to respond only after the citizen manually ends recording.
- Improve this so that the system actively monitors the audio.
- Detect when the citizen has finished explaining the complaint.
- Automatically submit the completed audio for processing.
- Display an appropriate thinking/loading state.
- Generate the next conversational question automatically.
- Avoid requiring the citizen to repeatedly press the microphone button.

### 4. Opening voice instructions
Evaluate whether the initial microphone instruction should play immediately when the complaint system opens.
- Provide a clear voice instruction asking the citizen to select their preferred language.
- After language selection, instruct the citizen in that language to use the microphone to register their complaint.
- Keep the instruction short and easy to understand.

### 5. UI and icon arrangement
- Fix overlapping icons and poorly arranged navigation buttons.
- Arrange all navigation buttons neatly.
- Place the globe/language button in a suitable position.
- Clicking the globe should display the available languages.
- Avoid unnecessary scrolling on the citizen complaint page.
- Make the complaint page fit the screen properly on desktop and mobile devices.

---

# PAGE 2 – WEBSITE OPENING, HIERARCHY, NAVIGATION AND ADMIN

### 1. Animated Gram Setu logo
- Display an animated Gram Setu logo whenever the website initially opens or reloads.
- After the animation, automatically navigate to the citizen complaint page.
- Ensure the animation does not unnecessarily delay access to the portal.

### 2. Citizen complaint page
The citizen should be able to:
- Select a language.
- Receive instructions in the selected language.
- Speak their complaint through the microphone.
- Complete the conversational process with minimal screen interaction.
- Register complaints in different languages.
- Have the complaint transcribed and translated into a language understood by Panchayat officials.

The system must provide:
- Unique complaint ID.
- Complaint tracking.
- Complaint status.
- Assigned officer's contact number, subject to appropriate privacy and access controls.

### 3. Administrative hierarchy

Implement the following hierarchy:

**State → District → Taluk → Gram Panchayat → Gram Setu**

- Gram Panchayat officials should monitor complaints belonging to their Panchayat.
- Taluk-level authorities should monitor the Gram Panchayats under their Taluk.
- Ensure data visibility is restricted according to the user's administrative jurisdiction.

### 4. Navigation bar
- Add a menu icon at the top-left corner.
- Clicking it should open a neatly arranged vertical navigation drawer.
- Include:
  - Admin Login
  - Office Employee Login
  - Taluk-Level Login

### 5. Admin login and dashboard

The Admin should have access to:

**Panchayat configuration**
- Add and manage Panchayat name.
- Upload and manage Panchayat leader photo.
- Configure Taluk, District and State.
- Display the configured Panchayat details on the citizen complaint page.

**Reports and summaries**
- Overall complaint summary.
- Department-wise reports.
- Department-wise complaint statistics.

**Appointment management**
- Appointment desk.
- Appointment dates and time management.
- List of complaints forwarded to Admin by employees.
- Appointment management for forwarded complaints.

---

# PAGE 3 – EMPLOYEE AND TALUK PORTALS

## A. Office Employee Login

### 1. Department-specific complaints
- Employees should only receive complaints relevant to their assigned department and jurisdiction.
- Display complaints in an organised list.
- Display complaint details and current status.

### 2. Complaint resolution
- Provide an area where employees can enter their solution or resolution details in text form.
- Allow employees to update complaint status appropriately.
- Preserve resolution history.

### 3. Appointment system
- Employees should be able to offer citizens an appointment instead of providing an immediate written solution.
- Automatically select or assign:
  - Appointment date.
  - Available time slot.
  - Serial number for that day.
- Display appointments to the employee and citizen.
- Prevent duplicate serial numbers and conflicting appointments.
- Allow appropriate rescheduling or cancellation.

### 4. Forward complicated complaints to Admin
- Employees should be able to forward complicated complaints to Admin.
- A valid reason must be mandatory before forwarding.
- Admin should receive the forwarded complaint and its reason.
- Preserve the forwarding history.

## B. Taluk-Level Login

### 1. Taluk monitoring
- Taluk-level authorities should be able to monitor all Gram Panchayats under their Taluk.
- Restrict access to the appropriate Taluk jurisdiction.

### 2. Complaint reports

Display:

**Overall statistics**
- Total complaints.
- Resolved complaints.

**Department-wise statistics**
- Total complaints for each department.
- Resolved complaints for each department.

- Allow authorities to view the corresponding complaint lists.
- Ensure reports reflect current database information rather than hardcoded values.

---

# PAGE 4 – ADMIN PORTAL IMPROVEMENTS

### 1. Employee management
- Provide an option to add employees.
- Collect employee name and phone number.
- Assign each employee to the appropriate department.
- Validate phone numbers.
- Ensure employee information is correctly stored and displayed.

### 2. Interactive analytics cards

The Admin dashboard must contain the following analytics cards:

1. Total
2. Pending
3. Resolved
4. Overdue
5. Manual Reviews
6. Audio Failure
7. SLA

**Mandatory behaviour:**
- Every analytics card must be clickable.
- Clicking a card must display the corresponding filtered complaint list.
- The displayed count must match the number of complaints in the filtered list.
- Filters must work correctly and must not display unrelated complaints.

### 3. Panchayat photo management
The existing project has an option to add photos, but photo management needs improvement.

Implement:
- Add photo.
- Update or replace photo.
- Delete photo.
- Restore or display the default icon when no photo is available.

Also handle:
- Invalid file formats.
- Oversized uploads.
- Failed uploads.
- Missing images.
- Image preview and appropriate error messages.

### 4. Complaint details scrolling
- The Admin complaint list should have its own scrolling area.
- The selected complaint details panel should independently scroll when complaint details are lengthy.
- Scrolling the complaint list must not unnecessarily move the entire dashboard.
- Ensure the layout works on different screen sizes.

---

# PAGE 5 – CONVERSATIONAL AI IMPROVEMENTS

### 1. Automatic and manual language detection
- Implement automatic spoken-language detection.
- Allow citizens to manually select their preferred language.
- Support Kannada, Hindi and English at minimum.
- Ensure the language selected by the citizen is respected throughout the conversation.
- Handle mixed-language speech where technically possible.

### 2. Preserve the original complaint audio
- Preserve the first original complaint recording.
- Do not overwrite the original recording when the transcription is corrected.
- If the transcript is incorrect, authorised officers must be able to review the original audio.
- Store the original transcript and any corrected transcript separately.
- Maintain appropriate access controls for audio recordings.

### 3. Edit previously provided answers
At the end of the conversational complaint process:

- Allow citizens to review all collected information.
- Ask which particular answer they want to change.
- Return to the corresponding question.
- Retain every other previously supplied answer.
- Modify only the selected answer.
- Continue the conversation from the appropriate point.
- Ensure that editing does not create duplicate complaints or erase valid information.

### 4. Prevent junk complaint registration
- Review the existing automatic registration mechanism.
- Introduce appropriate validation before registering complaints.
- Increase retry attempts or pause automatic registration when the system detects incomplete, meaningless or suspicious input.
- Distinguish genuine complaints from silence, accidental recordings and unusable audio.
- Provide citizens with an opportunity to retry or resume.
- Do not reject genuine complaints simply because a citizen speaks slowly, pauses or has difficulty speaking.

### 5. Complainant photo capture
- Add a photo-capture step before the complaint process begins.
- Capture the complainant's photo to help authorised officials identify the person associated with the complaint.
- Explain why the photo is being requested.
- Obtain the citizen's consent.
- Provide an appropriate alternative if the citizen cannot or does not wish to provide a photo.
- Restrict photo access to authorised personnel.
- Implement secure storage and appropriate retention policies.
- Do not use facial recognition or automatically infer a person's identity unless separately authorised and legally justified.

### 6. AI-powered multilingual abusive-language detection and complaint cleanup

**This is a mandatory requirement and must be implemented strictly.**

Currently, abusive and vulgar words spoken by citizens can appear directly in complaint transcriptions. Improve the AI conversational pipeline so that inappropriate language is detected and cleaned before the final complaint is registered.

**Languages to support:**
- Kannada.
- Hindi.
- English.
- Mixed-language sentences containing combinations of these languages.

**Required functionality:**

1. Preserve the original audio recording.
2. Generate the original speech-to-text transcription.
3. Analyse the transcription for abusive, vulgar, insulting and inappropriate expressions.
4. Detect regional slang, local abusive expressions, spelling variations, transliteration and commonly misrecognised speech.
5. Rewrite the complaint in respectful, formal and professional language.
6. Preserve the actual meaning and intent of the citizen's complaint.
7. Preserve names, locations, dates, departments, evidence and important factual details.
8. Display the cleaned complaint to the citizen for confirmation before registration.
9. Allow the citizen to correct the cleaned version if the AI changes the meaning.
10. Keep the original audio and original transcript available to authorised officers for verification.

**Examples of expected transformation:**

- Abusive language about a damaged road → A formal complaint explaining that the road is damaged and requires repair.
- Abusive language about garbage collection → A formal complaint explaining that garbage is not being collected regularly.
- Abusive language about an employee → A professional complaint describing the employee's alleged conduct.

These are examples of the intended transformation, not fixed replacement sentences.

**Critical safeguards:**

- Do not remove serious allegations of corruption, harassment, threats, negligence or misconduct.
- Do not change the meaning or severity of a complaint.
- Do not censor ordinary words simply because they resemble abusive words.
- Do not remove relevant evidence or factual details.
- If the AI is uncertain about a word or sentence, flag it for citizen confirmation or authorised manual review.
- Never silently replace the original transcript.
- Keep the original audio, original transcript and cleaned transcript distinguishable.

**Testing requirements:**
- Kannada abusive words and regional variations.
- Hindi abusive words and regional variations.
- English abusive words.
- Mixed Kannada-English and Hindi-English speech.
- Transliteration and spelling variations.
- Incorrect speech recognition.
- False-positive detection of normal words.
- Meaning preservation after cleanup.
- Preservation of serious allegations.
- Correct handling of uncertain or ambiguous language.

---

# TECHNICAL IMPLEMENTATION AND QA INSTRUCTIONS

Before making changes:

1. Inspect the existing frontend, backend and database architecture.
2. Identify all existing AI providers, API integrations and exact model names.
3. Identify the existing speech-to-text, language detection, translation, conversational AI and text-to-speech pipelines.
4. Identify the existing database schema and complaint-registration workflow.
5. Identify missing functionality and existing bugs.
6. Check whether current implementations are real or mocked.

During implementation:

- Preserve the existing working architecture wherever possible.
- Avoid unnecessary rewrites.
- Reuse existing APIs and services when appropriate.
- Do not hardcode API keys.
- Use environment variables for secrets.
- Do not expose API keys in frontend code or logs.
- Implement appropriate error handling, loading states, retries and fallback behaviour.
- Ensure role-based access control for Admin, Employee and Taluk users.
- Validate all inputs on both frontend and backend.
- Protect citizen information, photos and audio recordings.
- Ensure that complaint records and analytics are consistent.
- Maintain an audit trail for complaint changes, forwarding and resolution.

## TESTING AND FINAL REPORT

Test the actual application wherever the environment permits.

For every requirement, classify it as:

- **Implemented and verified**
- **Partially implemented**
- **Not implemented**
- **Unable to verify**

Perform:
- Frontend and responsive UI testing.
- Backend API testing.
- Database and data-integrity testing.
- Conversational workflow testing.
- Kannada, Hindi and English AI testing.
- Original-audio preservation testing.
- Complaint editing and registration testing.
- Admin, Employee and Taluk role testing.
- Appointment and serial-number testing.
- Security and privacy checks.
- Error handling and network-failure testing.

## REQUIRED FINAL DELIVERABLES

Provide:

1. A complete requirement-by-requirement implementation checklist.
2. A list of existing bugs and their severity.
3. A list of missing and partially implemented features.
4. A list of modifications completed.
5. A list of remaining work.
6. A complete AI/API inventory showing:
   - Provider name.
   - Exact model name or model ID.
   - API purpose.
   - Where it is used in the project.
   - Required environment-variable names.
   - Whether the integration is live, mocked or unverified.
7. Test results with passed, failed, blocked and not-tested cases.
8. Major improvements and minor UI improvements separately.
9. A concise project progress report suitable for presenting to the PBL coordinator.

**Final instruction:** Do not merely create buttons or UI placeholders. Implement the actual functionality, connect it to the backend and database, and test the complete workflow. Clearly report anything that cannot be completed or verified. Preserve the existing Gram Setu project and improve it systematically.
