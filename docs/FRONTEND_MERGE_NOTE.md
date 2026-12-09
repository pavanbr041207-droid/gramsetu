# FRONTEND MERGE NOTE (backend agent -> front-end agent)

Backend version: migration `0007`, 304 backend tests passing. (Revision 2 fixed six review points, listed at the end.) Everything below is **additive**: no existing field, endpoint, status code or error `detail` string changed.
The frozen files (`api.ts`, `types.ts`, `recorder.ts`, `vad.ts`, `speech.ts`, `pendingUploads.ts`) keep working unchanged until you merge this note.

Owner's custom admin command (CR #1): the placeholder `[OWNER: PASTE THE CUSTOM ADMIN COMMAND HERE]` was **not filled** in the prompt file I received. I implemented the schema exactly as written. If the owner's text differs, send it and I will change the backend.

---
## 1. New and changed endpoints

Base `http://localhost:8000/api/v1`. "Official" = `Authorization: Bearer <token>` (or the HttpOnly cookie, see KI-15 note in `API_CHANGES_S06_S12.md`).

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/theme/public` | public | Theme object. `ETag` + `Cache-Control: public, max-age=60`; send `If-None-Match` to get 304. Default (version 0) when nothing is saved. Never contains `updated_by`. |
| GET | `/admin/theme` | PANCHAYAT_ADMIN, SYSTEM_ADMIN | Same object + `updated_by`. |
| PUT | `/admin/theme` | PANCHAYAT_ADMIN, SYSTEM_ADMIN | Full replace. Body needs the `version` you loaded. 409 `THEME_VERSION_CONFLICT` if stale. |
| POST | `/admin/theme/reset` | PANCHAYAT_ADMIN, SYSTEM_ADMIN | Back to defaults, version +1. |
| GET | `/admin/theme/history` | PANCHAYAT_ADMIN, SYSTEM_ADMIN | Last 20 saves, field names only. |
| GET | `/panchayat/public` | public | **new key `theme`** (same object as `/theme/public`). |
| any | every endpoint returning a session (`/conversation/session`, `/message`, `/audio`, `/audio/retry`, `/clarify`, `/confirm`, `/edit-*`, `/language`, `/rerecord`, `/cancel`, `/submit-for-review`) | as before | **new keys `turns`, `photo_count`** in the session object. |
| GET | `/conversation/capture-config` | public | Silence seconds, finish words, limits. |
| POST | `/conversation/finish-check` | session token | Multipart `session_token` + `file` (last few seconds). Returns `{finish, checked}`. Nothing stored. |
| POST | `/conversation/photo` | session token | Camera. Multipart `session_token`, `consent=true`, `file`. |
| DELETE | `/conversation/photo/{id}?session_token=` | session token | Remove one photo. |
| GET | `/admin/voices` | PANCHAYAT_ADMIN, SYSTEM_ADMIN | Voice list + current. |
| GET | `/admin/voices/preview?voice=&lang=` | same | `{audio_base64, mime_type, voice, language, text}`. |
| PUT | `/admin/voice` | same | `{voice}`. |
| POST | `/conversation/session` | public | **new optional request field** `lock_language: boolean` (default false). |
| POST | `/telephony/inbound`, `/simulate-call` DIAL | webhook | now return `speech_segments` (kn, hi, en) and a TwiML with three `<Say>` and `<Record timeout="5">`. |
| POST | `/telephony/recording-upload` | webhook | multipart `call_sid`, `duration_seconds?`, `file` -> same pipeline as web audio. |

Real responses (from a live run):

```jsonc
// GET /theme/public (nothing saved yet)
{"preset":"govt_saffron_green","color_primary":"#166534","color_accent":"#FDBA74","color_background":"#FFF8F0","color_surface":"#FFFFFF","color_text":"#1F2937","color_danger":"#B91C1C","font_scale":100,"corner_style":"rounded","home_layout":"mic_center","show_track_link":true,"show_registry_link":true,"show_ivr_link":true,"headline_kn":"","headline_en":"","headline_hi":"","subheadline_kn":"","subheadline_en":"","subheadline_hi":"","banner_kn":"","banner_en":"","banner_hi":"","footer_kn":"","footer_en":"","footer_hi":"","version":0,"updated_at":null}

// PUT /admin/theme  {"version":0,"preset":"custom","color_primary":"#166534", ... ,"font_scale":112,"corner_style":"soft","home_layout":"mic_with_leader","headline_kn":"ನಮಸ್ಕಾರ","headline_en":"Welcome","headline_hi":"नमस्ते"}  -> 200
{ ...same fields..., "font_scale":112, "corner_style":"soft", "home_layout":"mic_with_leader", "headline_en":"Welcome", "version":1, "updated_at":"2026-12-07T12:01:26.190791Z", "updated_by":"admin" }

// PUT with a stale version -> 409
{"detail":"The appearance was changed by someone else. Reload and try again.","code":"THEME_VERSION_CONFLICT","params":{"current_version":1}}

// PUT with color_text "#BBBBBB" -> 422
{"detail":"Colours are too hard to read (text_on_background: 1.82:1, needs 4.5:1)","code":"THEME_LOW_CONTRAST","params":{"pair":"text_on_background","ratio":1.82,"required":4.5,"failing":[{"pair":"text_on_background","ratio":1.82,"required":4.5},{"pair":"text_on_surface","ratio":1.92,"required":4.5},{"pair":"text_on_accent","ratio":1.14,"required":4.5}]}}

// PUT with banner_en only -> 422
{"detail":"banner: give all three languages (Kannada, English, Hindi) or leave all empty","code":"THEME_LANG_INCOMPLETE","params":{"field":"banner","missing":["kn","hi"]}}

// GET /admin/theme/history
[{"version":1,"updated_at":"2026-12-07T12:01:26.192309Z","updated_by":"admin","action":"SAVE","changed_fields":["corner_style","font_scale","headline_en","headline_hi","headline_kn","home_layout","preset"]}]

// session object, new keys (after the citizen said the complaint)
{"current_state":"ASKING_CLARIFICATION","language":"en","language_mode":"auto","photo_count":0,
 "turns":[
  {"seq":1,"role":"assistant","text":"Namaste. Please tell me your problem.","language":"en","created_at":"2026-12-07T12:01:26.229894Z"},
  {"seq":2,"role":"assistant","text":"ನಮಸ್ಕಾರ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ಹೇಳಿ.","language":"kn","created_at":"2026-12-07T12:01:26.229904Z"},
  {"seq":3,"role":"assistant","text":"नमस्ते। कृपया अपनी समस्या बताइए।","language":"hi","created_at":"2026-12-07T12:01:26.229909Z"},
  {"seq":4,"role":"citizen","text":"Drainage is blocked in Belur near the temple","language":"en","created_at":"2026-12-07T12:01:26.256933Z"},
  {"seq":5,"role":"assistant","text":"Can you tell me the nearest landmark, such as a school, temple or shop?","language":"en","created_at":"2026-12-07T12:01:26.256939Z"}]}

// GET /conversation/capture-config
{"silence_stop_seconds":5.0,"max_recording_seconds":120,"finish_words":{"kn":[...],"hi":[...],"en":[...]},"finish_check_max_bytes":1500000,"detect_language":true,"max_photos":3}
```

## 2. TypeScript changes for `src/lib/types.ts`

```ts
export type ThemePreset = "govt_saffron_green" | "govt_blue" | "earth" | "high_contrast" | "custom";
export interface Theme {
  preset: ThemePreset;
  color_primary: string; color_accent: string; color_background: string; color_surface: string; color_text: string; color_danger: string; // "#RRGGBB"
  font_scale: 100 | 112 | 125;
  corner_style: "soft" | "rounded" | "sharp";
  home_layout: "mic_center" | "mic_with_leader";
  show_track_link: boolean; show_registry_link: boolean; show_ivr_link: boolean;
  headline_kn: string; headline_en: string; headline_hi: string;       // max 80
  subheadline_kn: string; subheadline_en: string; subheadline_hi: string; // max 160
  banner_kn: string; banner_en: string; banner_hi: string;               // max 200, "" = no banner
  footer_kn: string; footer_en: string; footer_hi: string;               // max 160
  version: number;
  updated_at: string | null;
}
export interface AdminTheme extends Theme { updated_by: string | null }
export type ThemeSave = Omit<AdminTheme, "updated_at" | "updated_by">;   // PUT body; colours optional unless preset === "custom"
export interface ThemeHistoryItem { version: number; updated_at: string; updated_by: string | null; action: "SAVE" | "RESET"; changed_fields: string[] }

export interface ConversationTurn { seq: number; role: "assistant" | "citizen"; text: string; language: "kn" | "hi" | "en"; created_at: string }
// add to ConversationSession:
//   turns: ConversationTurn[]; photo_count: number;
// add to PublicPanchayat:
//   theme: Theme | null;

export interface ApiErrorBody { detail: string | unknown[]; code: string; params: Record<string, unknown> }
// ApiError gains:  code: string;  params: Record<string, unknown>;

export interface CaptureConfig { silence_stop_seconds: number; max_recording_seconds: number; finish_words: Record<"kn"|"hi"|"en", string[]>; finish_check_max_bytes: number; detect_language: boolean; max_photos: number }
export interface VoiceOption { id: string; label: string; gender: "male" | "female" | "unknown" }
export interface VoiceList { current: string; default: string; voices: VoiceOption[]; tts_provider: string; server_voice_active: boolean; note: string | null }
export interface VoicePreview { audio_base64: string; mime_type: string; voice: string; language: string; text: string }
export interface StartSessionRequest { /* existing */ lock_language?: boolean }
```

## 3. New functions for `src/lib/api.ts`

How `request()` should read the new error keys (keep reading `detail` and `status` as now):

```ts
const body = await res.json().catch(() => null);
const code = body?.code ?? `HTTP_${res.status}`;
const params = body?.params ?? {};
const detail = typeof body?.detail === "string" ? body.detail : (body?.params?.fields?.[0]?.msg ?? "Request failed");
throw new ApiError(res.status, detail, code, params);   // status 0 / network paths unchanged
```

| Function | Method + path |
|---|---|
| `getThemePublic(etag?)` | GET `/theme/public` (send `If-None-Match`; treat 304 as "unchanged") |
| `getAdminTheme()` | GET `/admin/theme` |
| `saveTheme(body: ThemeSave)` | PUT `/admin/theme` |
| `resetTheme()` | POST `/admin/theme/reset` |
| `getThemeHistory()` | GET `/admin/theme/history` |
| `getCaptureConfig()` | GET `/conversation/capture-config` |
| `finishCheck(sessionToken, clip: Blob)` | POST `/conversation/finish-check` (multipart) |
| `addSessionPhoto(sessionToken, file: Blob, consent: true)` | POST `/conversation/photo` (multipart) |
| `removeSessionPhoto(sessionToken, photoId)` | DELETE `/conversation/photo/{id}?session_token=` |
| `getVoices()` / `previewVoice(voice, lang)` / `setVoice(voice)` | GET `/admin/voices`, GET `/admin/voices/preview`, PUT `/admin/voice` |
| `startSession` | add optional `lock_language` |
| IVR simulator | after the greeting, record audio and POST it to `/telephony/recording-upload` (same recorder code as the home page); show `speech_segments` as text in three languages |

## 4. Error codes now present

| Code | HTTP | Where | `params` |
|---|---|---|---|
| `LOGIN_INVALID` | 401 | `/auth/login` | `{}` (never says which part was wrong) |
| `LOGIN_LOCKED` | 429 | `/auth/login` | `retry_after_seconds` (+ `Retry-After` header) |
| `PASSWORD_WEAK` | 422 | change password | `min_length, needs_upper, needs_lower, needs_digit` |
| `PASSWORD_SAME_AS_OLD` | 422 | change password | `{}` |
| `AUTH_EXPIRED` | 401 | any official route | `{}` |
| `FORBIDDEN_ROLE` | 403 | any official route | `{}` |
| `FORBIDDEN_TALUK` | 403 | taluk officer outside their taluk | `{}` |
| `CSRF_HEADER_MISSING` | 403 | cookie login without `X-Requested-With: GramSetu` | `{}` |
| `TICKET_NOT_FOUND` | 404 | public tracking | `{}` |
| `TICKET_LAST4_MISMATCH` | 403 | owner tracking | `{}` |
| `SESSION_NOT_FOUND` | 404 | conversation | `{}` |
| `SESSION_EXPIRED` | 410 | conversation | `{}` |
| `RATE_LIMITED` | 429 | any limited route | `retry_after_seconds` (+ `Retry-After`) |
| `AUDIO_TOO_LARGE` | 413 | audio upload | `max_bytes` or `max_seconds` |
| `AUDIO_UNSUPPORTED` | 415 | audio upload | `{}` |
| `IMAGE_TOO_LARGE` / `IMAGE_UNSUPPORTED` | 413 / 415 | photos | `max_bytes` / `{}` |
| `VALIDATION_ERROR` | 422 | any request body | `fields: [{field, msg}]` (`detail` stays the original list) |
| `THEME_VERSION_CONFLICT` | 409 | PUT theme | `current_version` |
| `THEME_LOW_CONTRAST` | 422 | PUT theme | `pair, ratio, required, failing[]` (`pair` is `text_on_background`, `text_on_surface`, `white_on_primary`, `text_on_accent`, `danger_on_background`, `danger_on_surface`) |
| `THEME_LANG_INCOMPLETE` | 422 | PUT theme | `field, missing[]` |
| `THEME_TEXT_TOO_LONG` | 422 | PUT theme | `field, max` |
| `THEME_COLORS_REQUIRED` | 422 | custom preset without all six colours | `missing[]` |
| `THEME_INVALID_PRESET` / `_FONT_SCALE` / `_CORNER` / `_LAYOUT` | 422 | PUT theme | `allowed[]` |
| `HTTP_<status>` | any | everything else | `{}` |

## 5. Limits the front end must respect

* Colours `^#[0-9A-Fa-f]{6}$`. Contrast must be at least 4.5:1: text on background, text on surface, white on primary, text on accent, danger on background, danger on surface. Show the live ratio in the admin form and disable Save when it fails; the server still checks.
* A named preset fixes its colours on the server. Only `custom` uses the six colour fields. `high_contrast` can change only `font_scale` and the text blocks: the server also fixes `corner_style` to `sharp`, `home_layout` to `mic_center` and all three `show_*_link` to true (it replaces what you send, no error).
* `font_scale` 100 / 112 / 125. `corner_style` soft / rounded / sharp. `home_layout` mic_center / mic_with_leader.
* Text maxima after cleaning: headline 80, subheadline 160, banner 200, footer 160. Each block needs all three languages or none. HTML tags, URLs and control characters are removed by the server: render the values as plain text (`textContent`), never as HTML.
* PUT must send the `version` it loaded. On 409 reload and let the admin retry.
* Photos: consent must be true, JPEG/PNG/WebP, at most `max_photos` (3) per conversation. Finish-check clips: at most `finish_check_max_bytes`, send only the last few seconds.
* Recorder behaviour to implement with `capture-config`: stop and send after `silence_stop_seconds` of quiet (outdoor noise is expected: use a noise-adaptive threshold, not a fixed volume), or when the citizen says a finish word. Suggested flow: when the VAD sees a pause of about 1.5 s, call `finish-check` with the last 3 s; if `finish: true`, stop and upload the whole recording. The word itself is removed from the complaint by the server.
* Voice for "cancel": nothing for the UI to do except show the new state. When `current_state === "CANCELLED"` the server has already deleted the recordings, photos and text. The `turns` then hold only the cancel notice.
* The page must not assume the language it opened in: the server follows the language that is spoken (`language`, `language_mode: "auto"`). Pass `lock_language: true` only when the citizen taps a language button.

## 6. Test results (repo status words)

| Item | Status |
|---|---|
| CR#1 theme: role matrix, hex/enum/unknown fields, contrast, HTML/URL/control stripping, three-language rule, length limits, version conflict, reset, history, default, public hides `updated_by` | VERIFIED (pytest) |
| CR#2 turns: order, per-language greeting turns, silent recording adds no citizen turn, no placeholder rows, cap 50, UTC `Z` timestamps | VERIFIED (pytest) |
| CR#3 error codes: all codes in the table, `detail` unchanged, `Retry-After`, 410/404 voice-flow details byte-identical | VERIFIED (pytest) |
| CR#4 privacy: public tracking and registry contain no name, phone (or any 4+ digit part), address, landmark, description, transcript, audio id, officer. Public fields are only: tracking `category, created_at, overdue, sla_deadline, status, ticket_id, timeline, updated_at, village_name`; registry `category, created_at, status, ticket_id, village_name` | VERIFIED, no field failed |
| Migration 0007 on a fresh database and on a copy (RUN_ALL rehearses it on a copy of the real database first) | VERIFIED on test data; NOT TESTED on the owner's 41 complaints / 15 users (RUN_ALL does this on the owner's machine) |
| Language auto-detect, finish word, cancel-discard, camera, voice list/preview/choice, IVR three languages | VERIFIED with a fake speech service; NOT TESTED with real Sarvam audio, a real microphone or a real phone call |
| Revision 2: `updated_at` moves on every save; simultaneous saves (first-ever and later) give exactly one 200 and the rest 409, never 500; danger contrast; high_contrast fixes corners/layout/links; stable `seq` | VERIFIED (pytest) |
| Full backend suite | 304 passed, 0 failed |

## 7. Decided differently or not done

* The theme `version` of a never-saved theme is `0`; the first PUT must send `0` and gets `1`.
* For a named preset the server **replaces** any colours you send with the preset's colours (no error). Use `custom` to choose colours.
* Audit for theme saves is the `panchayat_theme_history` table (who, when, changed field names). The existing `ComplaintEvent` audit is per-complaint and could not hold it.
* Voice catalogue: names are Sarvam speaker ids. The preview calls Sarvam; a name that the owner's account does not offer fails there with Sarvam's own message. The list can be replaced with `SARVAM_TTS_VOICES` in `.env`.
* "Say finish" is detected on the server from a short tail clip (`finish-check`) because the browser cannot recognise Kannada words reliably. It costs one Sarvam call per pause, so call it only after a pause, not continuously.
* Cancel only discards a conversation that has not yet registered a complaint. After a ticket exists the citizen cannot delete it by voice (track it with the ticket).

## 8. Revision 2 (review points)
1. `PanchayatTheme.updated_at` now has `onupdate`; every save moves it.
2. Saving is an atomic compare-and-swap on `version` (insert guarded by the unique key for the first save). Two admins at once: one gets 200, the other 409 `THEME_VERSION_CONFLICT` with `current_version`. No 500.
3. `turns[].seq` is now the position in the whole conversation. It keeps counting after the 50-turn window starts dropping old turns, so `seq` is a stable key (the first turn in the window may have `seq` greater than 1).
4. `color_danger` is checked on background and on surface (4.5:1).
5. `high_contrast` fixes `corner_style` (sharp), `home_layout`, and the link switches as well.
6. Custom admin command: still **not received**. The backend follows the written schema. Send the text and it will be applied.
