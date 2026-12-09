# GramSetu – Complete Conversational AI, Speech Recognition & Responsive UI/UX Upgrade

## Project Objective

Upgrade the existing GramSetu application into a fully conversational, multilingual, voice-first Gram Panchayat complaint management platform.

The primary objective is to make the application accessible to everyone, including people with limited literacy or digital experience.

Citizens should be able to register complaints simply by pressing a microphone button and explaining their problems naturally in their mother tongue. The AI must handle speech recognition, language identification, complaint understanding, department classification, location association, clarification, and registration through a natural human-like conversation.

Additionally, redesign the entire application UI/UX, including the citizen portal and Gram Panchayat office login/dashboard, with a modern visual identity and fully responsive layouts.

**IMPORTANT DEVELOPMENT INSTRUCTIONS:**
- Inspect the existing project architecture, source code, backend, frontend, database, and current integrations before making changes.
- Preserve existing working functionality.
- Do not unnecessarily rebuild or replace the entire application.
- Reuse existing components and services wherever practical.
- Implement changes in clearly separated stages.
- Do not use mock responses, simulated transcription, hardcoded AI classifications, or placeholder functionality in production features.
- Test every stage before proceeding to the next.

---

# STAGE 1: FIX THE EXISTING AUDIO RECORDING AND TRANSCRIPTION SYSTEM

## 1.1 Resolve the current transcription failure

The existing application records and saves audio successfully, but after submission, it displays an error similar to:

"Sorry, we couldn't understand the recording. But it is saved safely. You can try again."

This issue occurs even with English recordings.

Investigate the complete audio-processing pipeline and identify the actual cause.

Inspect:
- Frontend audio recording implementation.
- MediaRecorder configuration and supported MIME types.
- Audio file encoding and format compatibility.
- Backend audio upload endpoint.
- File storage and retrieval.
- Speech recognition service integration.
- API request/response handling.
- Backend logs and transcription exceptions.
- Language identification and transcription response processing.

Fix the underlying issue rather than suppressing the error message.

## 1.2 Audio processing requirements

Implement a reliable end-to-end audio pipeline:

1. Capture audio through the microphone.
2. Validate the recorded audio.
3. Convert or normalize audio into a format supported by the selected speech recognition engine when necessary.
4. Upload the recording securely to the backend.
5. Process the audio using a genuine multilingual Automatic Speech Recognition (ASR) engine.
6. Return the transcription and detected language.
7. Store the original audio and transcription.
8. Pass the transcription to the conversational AI engine.

Support appropriate handling of recording duration, silence, background noise, corrupted files, upload failures, and service timeouts.

The existing error message must be replaced with meaningful, recoverable error handling.

## 1.3 Speech recognition engine

Evaluate and integrate a reliable multilingual ASR solution.

Possible technologies to evaluate:
- OpenAI Whisper.
- AI4Bharat speech recognition models.
- Google Cloud Speech-to-Text.
- Other suitable multilingual Indian-language ASR solutions.

Select the engine based on actual language accuracy, Kannada dialect support, deployment requirements, latency, reliability, and cost.

Do not assume the current engine is suitable without testing it.

---

# STAGE 2: AUTOMATIC MULTILINGUAL LANGUAGE DETECTION

## 2.1 Supported initial languages

The first development phase must support:

- Kannada
- Hindi
- English

Additional Indian languages will be introduced in future phases.

## 2.2 Automatic language identification

Language selection must NOT be mandatory.

Implement automatic language detection directly within the speech recognition pipeline.

Expected workflow:

1. Citizen presses the microphone.
2. Citizen speaks naturally.
3. ASR automatically identifies the spoken language.
4. Speech is transcribed into text in the same original language.
5. The conversational AI continues in the detected language.

For example:
- Kannada speech → Kannada transcription.
- Hindi speech → Hindi transcription.
- English speech → English transcription.

An optional manual language selector may remain available for users who prefer it, but automatic detection must be the default.

## 2.3 Mixed-language recognition

Support natural code-switching and mixed-language conversations.

Example:

"ನಮ್ಮ street ನಲ್ಲಿ drainage problem ಇದೆ."

The system should understand the complete sentence without forcing the citizen to speak exclusively in one language.

Preserve the original transcription and meaning. If an English normalized version is required for administrative classification, store it separately.

## 2.4 Language consistency

The conversational assistant must respond in the detected language.

Maintain the detected language throughout the complaint session unless the citizen changes languages.

If language detection confidence is low, ask the citizen to repeat or clarify through voice instead of silently assuming the language.

---

# STAGE 3: IMPLEMENT A HUMAN-LIKE CONVERSATIONAL COMPLAINT SYSTEM

This is the most important functional upgrade of GramSetu.

The system must operate as a conversational voice assistant, not as a traditional form-based complaint portal.

## 3.1 Voice-first interaction

The citizen interface should prioritize:

- One prominent microphone button.
- Clear recording indicators.
- Audio processing indicators.
- Conversational response display.
- Audio playback of assistant responses.
- Voice-based confirmation.
- Voice-based corrections.

Typing must never be compulsory.

Text input can remain as an optional accessibility alternative, but the complete complaint registration process must be possible through voice alone.

## 3.2 Conversational workflow

Implement the following interaction sequence:

**Step 1 – Welcome**

The assistant greets the citizen in the detected or preferred language.

Example:

"ನಮಸ್ಕಾರ! ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ತಿಳಿಸಿ. ನಾನು ನಿಮಗೆ ಸಹಾಯ ಮಾಡುತ್ತೇನೆ."

**Step 2 – Citizen explains the complaint**

The citizen presses the microphone and describes the problem naturally.

Example:

"ನಮ್ಮ ಊರಿನಲ್ಲಿ ಕಳೆದ ಮೂರು ದಿನಗಳಿಂದ ನೀರು ಬರುತ್ತಿಲ್ಲ."

Do not require predefined keywords, categories, or structured sentences.

**Step 3 – Speech transcription**

Transcribe the citizen's speech in the original language.

Display the transcription for transparency, but do not require the citizen to read it.

**Step 4 – AI understanding**

Use conversational AI/NLU to extract:

- Complaint description.
- Complaint category.
- Important keywords.
- Problem type.
- Affected location.
- Relevant department.
- Urgency or severity.
- Missing information.

Do not depend exclusively on basic keyword matching.

**Step 5 – Contextual clarification**

If information is missing or ambiguous, the assistant should ask relevant follow-up questions through voice.

Example:

"ನೀರು ನಿಮ್ಮ ಸಂಪೂರ್ಣ ಪ್ರದೇಶದಲ್ಲೇ ಬರುತ್ತಿಲ್ಲವೇ ಅಥವಾ ಕೆಲವು ಮನೆಗಳಿಗೆ ಮಾತ್ರ ಸಮಸ್ಯೆ ಇದೆಯೇ?"

The system must maintain conversation context across multiple turns.

Avoid asking questions for information that is already known.

**Step 6 – Department classification**

Automatically map the complaint to the appropriate configured Gram Panchayat department.

Possible categories include:

- Water supply.
- Road maintenance.
- Drainage.
- Sanitation.
- Street lighting.
- Waste management.
- Public infrastructure.
- Other configured services.

**Step 7 – Readback and confirmation**

Before registration, summarize the complaint through voice in the citizen's language.

Example:

"ನಿಮ್ಮ ಸಮಸ್ಯೆ ಕಳೆದ ಮೂರು ದಿನಗಳಿಂದ ನೀರು ಸರಬರಾಜು ಆಗದಿರುವ ಬಗ್ಗೆ. ಈ ದೂರನ್ನು ನೀರು ಸರಬರಾಜು ಇಲಾಖೆಗೆ ಕಳುಹಿಸಬೇಕೇ?"

The citizen should be able to:
- Confirm registration.
- Correct the complaint.
- Provide additional information.

All these actions should be possible through conversational voice commands.

**Step 8 – Registration**

Only after explicit citizen confirmation:

- Generate a unique complaint ID.
- Save the complaint.
- Associate the Panchayat and jurisdiction.
- Assign the appropriate department.
- Notify the responsible officer.
- Preserve the original audio and transcription.
- Generate a registration confirmation.

**Step 9 – Spoken confirmation**

The assistant announces the successful registration and complaint ID in the citizen's language.

---

# STAGE 4: ONE-TIME GRAM PANCHAYAT CONFIGURATION

Implement a centralized Gram Panchayat configuration system.

The Gram Panchayat administrator should configure the office details and jurisdiction once.

Required configuration:

- Gram Panchayat name.
- Office location.
- Village and jurisdiction details.
- Ward and area information.
- Available departments.
- Department responsibilities.
- Officer details.
- Employee assignments.

## Automatic jurisdiction association

Once the administrator completes the initial configuration, citizens must not be required to manually select their Gram Panchayat or office during complaint registration.

Automatically associate complaints with the configured Gram Panchayat.

For affected-location identification:

- Use the configured jurisdiction as the default.
- Use GPS/location services when available and permitted.
- Allow natural-language location descriptions.
- Ask follow-up questions when the affected location is ambiguous.
- Never assume the citizen's current GPS location is necessarily the complaint location.

## Department mapping

Create a configurable department-classification mechanism.

The AI should identify the relevant department using the complaint's meaning and configured department responsibilities.

Department mapping must be configurable by the administrator rather than permanently hardcoded.

---

# STAGE 5: CONVERSATIONAL UI/UX REDESIGN

Redesign the existing citizen portal to provide an intuitive, modern, accessible experience.

## 5.1 Citizen portal design

Requirements:

- Prominent and visually attractive microphone button.
- Modern conversational interface.
- Clear recording and processing animations.
- Distinct citizen and assistant conversation elements.
- Audio playback for assistant responses.
- Clear complaint confirmation interface.
- Minimal navigation and unnecessary visual elements.
- Accessible typography and readable text.
- Appropriate touch-target sizes.
- Support for Kannada, Hindi and English text rendering.

The microphone should be the primary interaction element.

Avoid making the application look like a conventional form-filling website.

## 5.2 Button and interaction design

The current buttons appear too ordinary.

Redesign them with a consistent component system.

Implement:

- Modern rounded or softly elevated buttons.
- Consistent visual hierarchy.
- Appropriate icons.
- Smooth hover and pressed states.
- Clear active, disabled, loading and success states.
- Subtle transitions and micro-interactions.
- Accessible contrast and touch feedback.

The microphone interaction should have appropriate recording animations and clear visual feedback.

Avoid excessive animations that affect performance or accessibility.

---

# STAGE 6: GRAM PANCHAYAT OFFICE PORTAL REDESIGN

The existing office login portal has an unattractive dark colour scheme and needs a complete visual improvement.

Redesign the login page and administrative dashboard using a professional, modern, government-service-oriented visual identity.

## Design direction

Use a light-first design system with a balanced colour palette.

Suggested palette:

- Primary: Deep forest green.
- Secondary: Teal.
- Background: Warm off-white.
- Surface: White.
- Accent: Muted saffron or warm gold.
- Text: Deep charcoal.
- Borders: Soft neutral grey.

Avoid:
- Excessively dark backgrounds.
- Harsh colour combinations.
- Overly saturated gradients.
- Generic default login-page styling.
- Excessive shadows and decorative elements.

## Login page

Create a polished login experience containing:

- GramSetu branding.
- Gram Panchayat identification.
- Clean login card.
- Username/email field.
- Password field.
- Password visibility toggle.
- Login action.
- Appropriate validation messages.
- Loading and error states.
- Responsive layout.

Preserve the existing authentication and authorization mechanisms.

## Office dashboard

Improve the visual consistency of:

- Dashboard overview.
- Total complaints.
- Pending complaints.
- Resolved complaints.
- Department-wise complaints.
- Complaint management.
- Officer assignments.
- Notifications.
- Reports and analytics.
- Administrative settings.

Use well-designed cards, tables, charts and navigation components.

Maintain clear information hierarchy and avoid overcrowding.

---

# STAGE 7: COMPLETE RESPONSIVE DESIGN – ALL DEVICES AND ORIENTATIONS

This requirement applies to the entire application, not just the login page.

Implement a mobile-first responsive design system.

## Supported devices

- Smartphones.
- Tablets.
- Laptops.
- Desktop computers.
- Different screen sizes and resolutions.

## Orientation support

The UI must dynamically rearrange when switching between:

- Portrait orientation.
- Landscape orientation.

This must work for both mobile devices and tablets, and for narrow or resized laptop browser windows.

## Technical requirements

- Use responsive CSS layouts.
- Use CSS Grid and Flexbox appropriately.
- Implement breakpoint-based layouts.
- Use flexible widths and heights.
- Avoid fixed-width components that cause overflow.
- Use responsive typography.
- Use adaptive navigation.
- Make tables and dashboards usable on smaller screens.
- Ensure modals, forms, cards and charts fit available screen space.
- Use appropriate orientation-aware layouts where necessary.
- Support browser resizing and display scaling.

Do not simply shrink the desktop UI to fit mobile screens.

Instead, rearrange components based on available viewport dimensions.

### Expected behaviour

**Mobile portrait:**
- Vertically stacked content.
- Prominent microphone button.
- Compact navigation.
- Large touch targets.

**Mobile landscape:**
- Efficient use of horizontal space.
- Rearranged conversation layout.
- No clipped or overlapping components.

**Laptop landscape:**
- Full administrative dashboard.
- Sidebar navigation.
- Multi-column layouts where appropriate.

**Laptop portrait or narrow browser:**
- Collapsible navigation.
- Stacked dashboard sections.
- Responsive tables and cards.

---

# STAGE 8: TESTING AND QUALITY ASSURANCE

Do not consider the implementation complete until the following tests pass.

## Speech recognition tests

Test actual recordings in:
- Kannada.
- Hindi.
- English.
- Mixed Kannada-English conversations.

Test:
- Different accents.
- Rural speech patterns.
- Background noise.
- Short and long recordings.
- Different microphone devices.
- Slow and fast speech.
- Silence and incomplete recordings.

Measure transcription accuracy using representative real-world samples.

## Conversational AI tests

Verify:
- Correct language identification.
- Same-language transcription.
- Context retention across multiple turns.
- Accurate complaint understanding.
- Correct department classification.
- Appropriate follow-up questions.
- Voice-based confirmation.
- Correction handling.
- No registration without confirmation.

## Responsive UI tests

Test the application at different viewport sizes and orientations.

Verify:
- No horizontal overflow.
- No overlapping components.
- No clipped buttons.
- No inaccessible navigation.
- Proper scaling of typography.
- Consistent spacing.
- Proper orientation transitions.
- Usability on touch and desktop devices.

## Regression tests

Ensure existing authentication, complaint records, database relationships, admin functionality and other working features remain operational.

---

# DEVELOPMENT EXECUTION ORDER

Implement the changes in the following order:

| Stage | Work | Priority |
|---|---|---|
| 1 | Fix audio recording and transcription | Critical |
| 2 | Automatic multilingual language detection | Critical |
| 3 | Conversational AI complaint registration | Critical |
| 4 | Automatic Panchayat and department mapping | High |
| 5 | Citizen portal redesign | High |
| 6 | Office login and dashboard redesign | High |
| 7 | Responsive and orientation-aware layouts | High |
| 8 | Testing, optimization and regression | Critical |

## FINAL INSTRUCTIONS TO THE CODING AGENT

Before beginning implementation:

1. Examine the complete existing codebase.
2. Identify the current frontend framework, backend framework, database, audio engine and AI integrations.
3. Identify existing bugs and dependencies.
4. Prepare a stage-wise implementation plan based on the actual architecture.
5. Identify files and modules that need modification.
6. Implement each stage without breaking existing features.
7. Test and verify each stage before moving forward.

Do not claim that any feature is complete until it has been implemented and tested.

**The final product vision:**

GramSetu should feel like a real human assistant for Gram Panchayat services.

A citizen should only need to press a microphone, explain their problem in their own language, answer any necessary questions, and confirm the complaint.

Everything else — speech recognition, transcription, language detection, understanding, department classification, jurisdiction mapping and complaint registration — should happen automatically through the conversational system.

The application must be visually polished, accessible, reliable and fully responsive across all supported devices and orientations.
