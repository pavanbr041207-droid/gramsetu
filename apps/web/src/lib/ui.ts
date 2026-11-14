// Citizen-facing UI strings. Kannada/Hindi wording should be reviewed by native speakers before go-live.
import type { Lang } from './useLang';

const en = {
  appName: 'GramSetu',
  chooseLanguage: 'Choose your language',
  headline: 'Tell us your village problem',
  tapToSpeak: 'Press the microphone and speak',
  howItWorks: 'Speak in your own words. We will write it down, read it back to you, and register it only after you say yes.',
  consentTitle: 'Your voice will be recorded',
  consentText: 'Your recording is saved as proof of your complaint and heard only by Panchayat officers. You can stop any time.',
  consentAgree: 'I agree, start recording',
  recording: 'Recording…', paused: 'Paused', pause: 'Pause', resume: 'Resume', stop: 'Stop',
  listenBack: 'Listen to your recording', sendRecording: 'Send', recordAgain: 'Record again', cancel: 'Cancel',
  uploading: 'Sending your recording…', uploadFailed: 'Could not send. Your recording is still here.', retry: 'Try again',
  understanding: 'Understanding your problem…',
  micUnavailable: 'Microphone is not available on this device or browser. You can type your problem instead.',
  micDenied: 'Microphone permission was not given. Please allow the microphone, or type your problem.',
  typeInstead: 'Type instead', typeHere: 'Type your problem here', send: 'Send',
  readAloud: 'Read aloud', stopReading: 'Stop', yourWords: 'What you said',
  summaryTitle: 'Please check your complaint',
  village: 'Village', landmark: 'Landmark', category: 'Type of problem', description: 'Complaint',
  confirm: 'Yes, register it', edit: 'Edit', saveEdit: 'Save change', repeat: 'Hear again',
  yourName: 'Your name', yourPhone: 'Mobile number', phoneHint: '10 digits, for updates only',
  chooseVillage: 'Choose your village', chooseCategory: 'Choose the type of problem', skip: 'Skip',
  answer: 'Your answer', needsReview: 'An officer will also check this complaint.',
  failedTitle: 'We could not understand the recording',
  failedBody: 'Your recording is safe. Choose what to do next.',
  sendToOffice: 'Send recording to the office as it is', typeProblem: 'Type the problem',
  successTitle: 'Complaint registered', ticketNumber: 'Your complaint number', writeItDown: 'Please write this number down.',
  trackIt: 'Track this complaint', newComplaint: 'Report another problem',
  cancelled: 'Cancelled. Your recording stays with the Panchayat for records.',
  contact: 'Contact', office: 'Panchayat office', leader: 'Panchayat leader', leaderNotSet: 'Leader details are not set yet',
  // tracking
  trackTitle: 'Track your complaint', ticketPlaceholder: 'GS-2026-123456', check: 'Check', last4: 'Last 4 digits of your mobile',
  seeMore: 'See full details', status: 'Status', rateUs: 'How was the service?', submitFeedback: 'Send feedback',
  reopen: 'Problem still there? Reopen', reopenReason: 'Tell us what is still wrong', submit: 'Submit',
  registryTitle: 'Public complaint register', registryNote: 'Shows only ticket, type, village and status. No names or phone numbers.',
  officialLogin: 'Official login', home: 'Home', track: 'Track', register: 'Register',
  genericError: 'Something went wrong. Please try again.', network: 'No internet connection. Please try again.',
};
type Dict = typeof en;

const hi: Dict = {
  ...en,
  headline: 'अपने गाँव की समस्या बताइए',
  chooseLanguage: 'अपनी भाषा चुनें',
  tapToSpeak: 'माइक दबाएं और बोलें',
  howItWorks: 'अपने शब्दों में बोलें। हम उसे लिखेंगे, आपको पढ़कर सुनाएंगे, और आपकी हाँ के बाद ही दर्ज करेंगे।',
  consentTitle: 'आपकी आवाज़ रिकॉर्ड होगी',
  consentText: 'आपकी रिकॉर्डिंग शिकायत के सबूत के रूप में सुरक्षित रहती है और केवल पंचायत अधिकारी सुनते हैं। आप कभी भी रोक सकते हैं।',
  consentAgree: 'मैं सहमत हूँ, रिकॉर्डिंग शुरू करें',
  recording: 'रिकॉर्ड हो रहा है…', paused: 'रुका हुआ', pause: 'रोकें', resume: 'जारी रखें', stop: 'समाप्त',
  listenBack: 'अपनी रिकॉर्डिंग सुनें', sendRecording: 'भेजें', recordAgain: 'दोबारा रिकॉर्ड करें', cancel: 'रद्द करें',
  uploading: 'रिकॉर्डिंग भेजी जा रही है…', uploadFailed: 'भेज नहीं सके। आपकी रिकॉर्डिंग यहीं सुरक्षित है।', retry: 'फिर कोशिश करें',
  understanding: 'आपकी समस्या समझी जा रही है…',
  micUnavailable: 'इस फोन या ब्राउज़र में माइक उपलब्ध नहीं है। आप समस्या लिख सकते हैं।',
  micDenied: 'माइक की अनुमति नहीं मिली। कृपया अनुमति दें या समस्या लिखें।',
  typeInstead: 'लिखकर बताएं', typeHere: 'यहाँ अपनी समस्या लिखें', send: 'भेजें',
  readAloud: 'पढ़कर सुनाएं', stopReading: 'रोकें', yourWords: 'आपने कहा',
  summaryTitle: 'कृपया अपनी शिकायत जाँचें',
  village: 'गाँव', landmark: 'पहचान', category: 'समस्या का प्रकार', description: 'शिकायत',
  confirm: 'हाँ, दर्ज करें', edit: 'बदलें', saveEdit: 'बदलाव सहेजें', repeat: 'फिर सुनें',
  yourName: 'आपका नाम', yourPhone: 'मोबाइल नंबर', phoneHint: '10 अंक, केवल जानकारी के लिए',
  chooseVillage: 'अपना गाँव चुनें', chooseCategory: 'समस्या का प्रकार चुनें', skip: 'छोड़ें',
  answer: 'आपका उत्तर', needsReview: 'एक अधिकारी भी इस शिकायत की जाँच करेंगे।',
  failedTitle: 'हम रिकॉर्डिंग समझ नहीं पाए',
  failedBody: 'आपकी रिकॉर्डिंग सुरक्षित है। आगे क्या करना है चुनें।',
  sendToOffice: 'रिकॉर्डिंग जैसी है वैसी कार्यालय को भेजें', typeProblem: 'समस्या लिखें',
  successTitle: 'शिकायत दर्ज हो गई', ticketNumber: 'आपकी शिकायत संख्या', writeItDown: 'कृपया यह नंबर लिख लें।',
  trackIt: 'शिकायत की स्थिति देखें', newComplaint: 'दूसरी समस्या दर्ज करें',
  cancelled: 'रद्द किया गया। आपकी रिकॉर्डिंग पंचायत के रिकॉर्ड में सुरक्षित रहेगी।',
  contact: 'संपर्क', office: 'पंचायत कार्यालय', leader: 'पंचायत प्रमुख', leaderNotSet: 'प्रमुख का विवरण अभी नहीं भरा गया',
  trackTitle: 'अपनी शिकायत की स्थिति देखें', check: 'देखें', last4: 'मोबाइल के अंतिम 4 अंक',
  seeMore: 'पूरा विवरण देखें', status: 'स्थिति', rateUs: 'सेवा कैसी रही?', submitFeedback: 'राय भेजें',
  reopen: 'समस्या अब भी है? फिर से खोलें', reopenReason: 'क्या अब भी ठीक नहीं है बताएं', submit: 'भेजें',
  registryTitle: 'सार्वजनिक शिकायत रजिस्टर', registryNote: 'केवल टिकट, प्रकार, गाँव और स्थिति दिखती है। नाम या फोन नंबर नहीं।',
  officialLogin: 'अधिकारी लॉगिन', home: 'मुख्य पृष्ठ', track: 'स्थिति', register: 'रजिस्टर',
  genericError: 'कुछ गड़बड़ हो गई। कृपया फिर कोशिश करें।', network: 'इंटरनेट नहीं है। कृपया फिर कोशिश करें।',
};

const kn: Dict = {
  ...en,
  headline: 'ನಿಮ್ಮ ಊರಿನ ಸಮಸ್ಯೆ ಹೇಳಿ',
  chooseLanguage: 'ನಿಮ್ಮ ಭಾಷೆ ಆಯ್ಕೆ ಮಾಡಿ',
  tapToSpeak: 'ಮೈಕ್ ಒತ್ತಿ ಮಾತನಾಡಿ',
  howItWorks: 'ನಿಮ್ಮ ಮಾತಿನಲ್ಲಿ ಹೇಳಿ. ನಾವು ಅದನ್ನು ಬರೆದು, ನಿಮಗೆ ಓದಿ ಹೇಳುತ್ತೇವೆ, ನೀವು ಹೌದು ಎಂದ ನಂತರವೇ ನೋಂದಾಯಿಸುತ್ತೇವೆ.',
  consentTitle: 'ನಿಮ್ಮ ಧ್ವನಿ ರೆಕಾರ್ಡ್ ಆಗುತ್ತದೆ',
  consentText: 'ನಿಮ್ಮ ರೆಕಾರ್ಡಿಂಗ್ ದೂರಿನ ಸಾಕ್ಷ್ಯವಾಗಿ ಸುರಕ್ಷಿತವಾಗಿರುತ್ತದೆ ಮತ್ತು ಪಂಚಾಯತ್ ಅಧಿಕಾರಿಗಳು ಮಾತ್ರ ಕೇಳುತ್ತಾರೆ. ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ ನಿಲ್ಲಿಸಬಹುದು.',
  consentAgree: 'ನಾನು ಒಪ್ಪುತ್ತೇನೆ, ರೆಕಾರ್ಡಿಂಗ್ ಶುರು ಮಾಡಿ',
  recording: 'ರೆಕಾರ್ಡ್ ಆಗುತ್ತಿದೆ…', paused: 'ನಿಲ್ಲಿಸಲಾಗಿದೆ', pause: 'ನಿಲ್ಲಿಸಿ', resume: 'ಮುಂದುವರಿಸಿ', stop: 'ಮುಗಿಸಿ',
  listenBack: 'ನಿಮ್ಮ ರೆಕಾರ್ಡಿಂಗ್ ಕೇಳಿ', sendRecording: 'ಕಳುಹಿಸಿ', recordAgain: 'ಮತ್ತೆ ರೆಕಾರ್ಡ್ ಮಾಡಿ', cancel: 'ರದ್ದು ಮಾಡಿ',
  uploading: 'ರೆಕಾರ್ಡಿಂಗ್ ಕಳುಹಿಸಲಾಗುತ್ತಿದೆ…', uploadFailed: 'ಕಳುಹಿಸಲಾಗಲಿಲ್ಲ. ನಿಮ್ಮ ರೆಕಾರ್ಡಿಂಗ್ ಇಲ್ಲೇ ಸುರಕ್ಷಿತವಾಗಿದೆ.', retry: 'ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ',
  understanding: 'ನಿಮ್ಮ ಸಮಸ್ಯೆ ಅರ್ಥಮಾಡಿಕೊಳ್ಳಲಾಗುತ್ತಿದೆ…',
  micUnavailable: 'ಈ ಫೋನ್ ಅಥವಾ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಮೈಕ್ ಲಭ್ಯವಿಲ್ಲ. ನೀವು ಸಮಸ್ಯೆಯನ್ನು ಬರೆಯಬಹುದು.',
  micDenied: 'ಮೈಕ್ ಅನುಮತಿ ಸಿಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಅನುಮತಿ ನೀಡಿ ಅಥವಾ ಸಮಸ್ಯೆ ಬರೆಯಿರಿ.',
  typeInstead: 'ಬರೆದು ತಿಳಿಸಿ', typeHere: 'ಇಲ್ಲಿ ನಿಮ್ಮ ಸಮಸ್ಯೆ ಬರೆಯಿರಿ', send: 'ಕಳುಹಿಸಿ',
  readAloud: 'ಓದಿ ಹೇಳಿ', stopReading: 'ನಿಲ್ಲಿಸಿ', yourWords: 'ನೀವು ಹೇಳಿದ್ದು',
  summaryTitle: 'ದಯವಿಟ್ಟು ನಿಮ್ಮ ದೂರನ್ನು ಪರಿಶೀಲಿಸಿ',
  village: 'ಗ್ರಾಮ', landmark: 'ಗುರುತು', category: 'ಸಮಸ್ಯೆಯ ವಿಧ', description: 'ದೂರು',
  confirm: 'ಹೌದು, ನೋಂದಾಯಿಸಿ', edit: 'ಬದಲಾಯಿಸಿ', saveEdit: 'ಬದಲಾವಣೆ ಉಳಿಸಿ', repeat: 'ಮತ್ತೆ ಕೇಳಿ',
  yourName: 'ನಿಮ್ಮ ಹೆಸರು', yourPhone: 'ಮೊಬೈಲ್ ಸಂಖ್ಯೆ', phoneHint: '10 ಅಂಕೆಗಳು, ಮಾಹಿತಿ ಕಳುಹಿಸಲು ಮಾತ್ರ',
  chooseVillage: 'ನಿಮ್ಮ ಗ್ರಾಮ ಆಯ್ಕೆ ಮಾಡಿ', chooseCategory: 'ಸಮಸ್ಯೆಯ ವಿಧ ಆಯ್ಕೆ ಮಾಡಿ', skip: 'ಬಿಡಿ',
  answer: 'ನಿಮ್ಮ ಉತ್ತರ', needsReview: 'ಒಬ್ಬ ಅಧಿಕಾರಿಯೂ ಈ ದೂರನ್ನು ಪರಿಶೀಲಿಸುತ್ತಾರೆ.',
  failedTitle: 'ರೆಕಾರ್ಡಿಂಗ್ ಅರ್ಥವಾಗಲಿಲ್ಲ',
  failedBody: 'ನಿಮ್ಮ ರೆಕಾರ್ಡಿಂಗ್ ಸುರಕ್ಷಿತವಾಗಿದೆ. ಮುಂದೇನು ಮಾಡಬೇಕು ಆಯ್ಕೆ ಮಾಡಿ.',
  sendToOffice: 'ರೆಕಾರ್ಡಿಂಗ್ ಹಾಗೆಯೇ ಕಚೇರಿಗೆ ಕಳುಹಿಸಿ', typeProblem: 'ಸಮಸ್ಯೆ ಬರೆಯಿರಿ',
  successTitle: 'ದೂರು ನೋಂದಾಯಿಸಲಾಗಿದೆ', ticketNumber: 'ನಿಮ್ಮ ದೂರಿನ ಸಂಖ್ಯೆ', writeItDown: 'ದಯವಿಟ್ಟು ಈ ಸಂಖ್ಯೆ ಬರೆದಿಟ್ಟುಕೊಳ್ಳಿ.',
  trackIt: 'ದೂರಿನ ಸ್ಥಿತಿ ನೋಡಿ', newComplaint: 'ಇನ್ನೊಂದು ಸಮಸ್ಯೆ ದಾಖಲಿಸಿ',
  cancelled: 'ರದ್ದುಪಡಿಸಲಾಗಿದೆ. ನಿಮ್ಮ ರೆಕಾರ್ಡಿಂಗ್ ಪಂಚಾಯತ್ ದಾಖಲೆಗಳಲ್ಲಿ ಸುರಕ್ಷಿತವಾಗಿರುತ್ತದೆ.',
  contact: 'ಸಂಪರ್ಕ', office: 'ಪಂಚಾಯತ್ ಕಚೇರಿ', leader: 'ಪಂಚಾಯತ್ ಮುಖ್ಯಸ್ಥರು', leaderNotSet: 'ಮುಖ್ಯಸ್ಥರ ವಿವರ ಇನ್ನೂ ಸೇರಿಸಿಲ್ಲ',
  trackTitle: 'ನಿಮ್ಮ ದೂರಿನ ಸ್ಥಿತಿ ನೋಡಿ', check: 'ನೋಡಿ', last4: 'ಮೊಬೈಲ್‌ನ ಕೊನೆಯ 4 ಅಂಕೆಗಳು',
  seeMore: 'ಪೂರ್ಣ ವಿವರ ನೋಡಿ', status: 'ಸ್ಥಿತಿ', rateUs: 'ಸೇವೆ ಹೇಗಿತ್ತು?', submitFeedback: 'ಅಭಿಪ್ರಾಯ ಕಳುಹಿಸಿ',
  reopen: 'ಸಮಸ್ಯೆ ಇನ್ನೂ ಇದೆಯೇ? ಮತ್ತೆ ತೆರೆಯಿರಿ', reopenReason: 'ಇನ್ನೂ ಏನು ಸರಿಯಾಗಿಲ್ಲ ತಿಳಿಸಿ', submit: 'ಕಳುಹಿಸಿ',
  registryTitle: 'ಸಾರ್ವಜನಿಕ ದೂರು ನೋಂದಣಿ', registryNote: 'ಟಿಕೆಟ್, ವಿಧ, ಗ್ರಾಮ ಮತ್ತು ಸ್ಥಿತಿ ಮಾತ್ರ ಕಾಣಿಸುತ್ತದೆ. ಹೆಸರು ಅಥವಾ ಫೋನ್ ಸಂಖ್ಯೆ ಇಲ್ಲ.',
  officialLogin: 'ಅಧಿಕಾರಿ ಲಾಗಿನ್', home: 'ಮುಖಪುಟ', track: 'ಸ್ಥಿತಿ', register: 'ನೋಂದಣಿ',
  genericError: 'ಏನೋ ತಪ್ಪಾಗಿದೆ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.', network: 'ಇಂಟರ್ನೆಟ್ ಇಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.',
};

export const UI: Record<Lang, Dict> = { en, hi, kn };
export type UIKey = keyof Dict;

export const SPEECH_LANG: Record<Lang, string> = { kn: 'kn-IN', hi: 'hi-IN', en: 'en-IN' };

export function categoryName(c: { name_en: string; name_kn?: string; name_hi?: string } | undefined, lang: Lang): string {
  if (!c) return '';
  return (lang === 'kn' ? c.name_kn : lang === 'hi' ? c.name_hi : undefined) || c.name_en;
}
export function villageName(v: { name: string; name_kn?: string; name_hi?: string } | undefined, lang: Lang): string {
  if (!v) return '';
  return (lang === 'kn' ? v.name_kn : lang === 'hi' ? v.name_hi : undefined) || v.name;
}
