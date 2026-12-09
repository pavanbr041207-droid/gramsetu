# GramSetu front end: complete overlay (supersedes Batch2 and Batch3 zips)

Unzip over your project root. Paths are identical to the project, so files are replaced in place.

## New files
components: ThemeProvider, SessionPhotos, AppearanceEditor, VoicePicker, TrackExtras, HierarchyChart, OfficialHeader
lib: errors.ts
pages: app/official/appointments, app/official/admin, app/official/taluk

## Replaced files
app: layout, page, globals.css, track, complaints, ivr, official/login, official/dashboard, official/settings
components: VoiceComplaintFlow (JSX only), IVRPhoneSimulator, Navbar, PanchayatHeader, LanguageButtons, StatusBadge, SLAProgressBar, TimelineView
lib: ui.ts (kn/en/hi keys), api.ts (FROZEN, additive), types.ts (FROZEN, additive)

## What the citizen sees (kn / hi / en)
Home with the big mic and all states, chat transcript from turns[], recording notice always visible, photo with consent, cancel card,
who-is-responsible chart, admin headline/banner/footer, admin colours/size/layout. Login. Track (public view without personal data;
last-4 view with officer name and phone, visit booking, photo on the complaint, feedback, reopen). Public registry. IVR helpline page
with microphone upload and the 3-language greeting as text.

## What officials see (English)
Dashboard (clickable cards, search/priority/escalated filters, translate a complaint), Appointments (confirm, complete, cancel, forward,
assign, desk), Admin tools (department reports, add employee and taluk officer, deactivate/reset, citizen messages and resend,
system check, clean-up), Taluk view (read only), Settings (identity incl. state, remove photo/logo, Appearance editor, Assistant voice, ...).

## Not included
- Change Request #2 (recorder: 5 s silence, finish-word check) and cookie login: need your decision (frozen files).
- Kannada/Hindi wording was written by the assistant: have native speakers review it.

## Run from apps/web
npx tsc --noEmit
npm run lint
npm run build
npm run test:vad
