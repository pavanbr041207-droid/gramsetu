export interface TranslationSet {
  portalTitle: string;
  portalSubtitle: string;
  speakComplaint: string;
  trackComplaint: string;
  myComplaints: string;
  officialLogin: string;
  ivrHelpline: string;
  listeningPrompt: string;
  tapToSpeak: string;
  listeningState: string;
  processingState: string;
  clarificationRequired: string;
  confirmComplaintTitle: string;
  confirmPrompt: string;
  registerButton: string;
  cancelButton: string;
  trySampleVoice: string;
  ticketRegisteredTitle: string;
  ticketIdLabel: string;
  targetResolutionLabel: string;
  viewTrackTicket: string;
  registerAnother: string;
  categoryLabel: string;
  villageLabel: string;
  landmarkLabel: string;
  statusLabel: string;
  priorityLabel: string;
  descriptionLabel: string;
  originalTranscriptLabel: string;
  addPhotoEvidence: string;
  captureGPS: string;
  reopenTicket: string;
  reopenReasonPlaceholder: string;
  officialPortalTitle: string;
  categories: Record<string, string>;
  statuses: Record<string, string>;
  voiceCommandsHint: string;
}

export const translations: Record<string, TranslationSet> = {
  en: {
    portalTitle: 'GramSetu',
    portalSubtitle: 'Gram Panchayat Conversational Complaint & Maintenance Portal',
    speakComplaint: 'Speak a Complaint',
    trackComplaint: 'Track Complaint',
    myComplaints: 'All Complaints',
    officialLogin: 'Official Portal',
    ivrHelpline: 'IVR Helpline (Toll-Free)',
    listeningPrompt: 'Tell us your problem naturally. E.g. "Drainage near school in Rampur is blocked."',
    tapToSpeak: 'Tap to Speak',
    listeningState: 'Listening to your voice...',
    processingState: 'Understanding your problem...',
    clarificationRequired: 'Information Needed to Route Accurately',
    confirmComplaintTitle: 'Review & Confirm Complaint',
    confirmPrompt: 'Please verify the extracted complaint details before registration.',
    registerButton: 'Confirm & Register (Say "Register it")',
    cancelButton: 'Cancel',
    trySampleVoice: 'Or try sample voice inputs:',
    ticketRegisteredTitle: 'Complaint Successfully Registered!',
    ticketIdLabel: 'Ticket ID',
    targetResolutionLabel: 'Target SLA Deadline',
    viewTrackTicket: 'Track This Ticket',
    registerAnother: 'Report Another Issue',
    categoryLabel: 'Category',
    villageLabel: 'Village',
    landmarkLabel: 'Landmark',
    statusLabel: 'Status',
    priorityLabel: 'Priority',
    descriptionLabel: 'Cleaned Description',
    originalTranscriptLabel: 'Your Spoken Words',
    addPhotoEvidence: 'Attach Photo Evidence',
    captureGPS: 'Attach GPS Location',
    reopenTicket: 'Reopen Complaint',
    reopenReasonPlaceholder: 'Explain why the issue is still unresolved...',
    officialPortalTitle: 'Gram Panchayat Official Workspace',
    voiceCommandsHint: 'Spoken Commands Supported: "Report a problem", "Change location", "Register it", "Check status", "Cancel"',
    categories: {
      WATER_SUPPLY: 'Drinking Water Supply',
      DRAINAGE_SEWAGE: 'Drainage & Sewage',
      ROADS: 'Roads & Pathways',
      STREET_LIGHTING: 'Street Lighting',
      WASTE_MANAGEMENT: 'Waste Management',
      PUBLIC_HEALTH_SANITATION: 'Public Health & Sanitation',
      PUBLIC_ASSETS: 'Public Buildings & Assets',
      OTHER: 'Other Grievances',
    },
    statuses: {
      SUBMITTED: 'Submitted',
      PENDING_VERIFICATION: 'Pending verification',
      REGISTERED: 'Registered',
      ACKNOWLEDGED: 'Acknowledged',
      ASSIGNED: 'Assigned',
      IN_PROGRESS: 'In Progress',
      WAITING_FOR_CITIZEN: 'Waiting for Citizen',
      RESOLVED: 'Resolved',
      CLOSED: 'Closed',
      REOPENED: 'Reopened',
    },
  },
  hi: {
    portalTitle: 'ग्रामसेतु',
    portalSubtitle: 'ग्राम पंचायत नागरिक शिकायत एवं संधारण पोर्टल',
    speakComplaint: 'बोलकर शिकायत दर्ज करें',
    trackComplaint: 'शिकायत की स्थिति जांचें',
    myComplaints: 'सभी शिकायतें',
    officialLogin: 'अधिकारी पोर्टल',
    ivrHelpline: 'टोल-फ्री हेल्पलाइन',
    listeningPrompt: 'अपनी समस्या बोलकर बताएं। जैसे: "रामपुर में स्कूल के पास नाली बंद है।"',
    tapToSpeak: 'बोलने के लिए दबाएं',
    listeningState: 'आपकी आवाज सुनी जा रही है...',
    processingState: 'आपकी शिकायत समझी जा रही है...',
    clarificationRequired: 'शिकायत दर्ज करने हेतु आवश्यक जानकारी',
    confirmComplaintTitle: 'शिकायत की समीक्षा एवं पुष्टि करें',
    confirmPrompt: 'कृपया पंजीकरण से पहले विवरण की पुष्टि करें।',
    registerButton: 'पुष्टि करें और दर्ज करें ("दर्ज करें" बोलें)',
    cancelButton: 'रद्द करें',
    trySampleVoice: 'या उदाहरण वाक्य चुनें:',
    ticketRegisteredTitle: 'आपकी शिकायत सफलतापूर्वक दर्ज कर ली गई है!',
    ticketIdLabel: 'टिकट संख्या',
    targetResolutionLabel: 'निवारण की समय सीमा',
    viewTrackTicket: 'स्थिति ट्रैक करें',
    registerAnother: 'अन्य शिकायत दर्ज करें',
    categoryLabel: 'श्रेणी',
    villageLabel: 'गांव',
    landmarkLabel: 'स्थान / पहचान',
    statusLabel: 'स्थिति',
    priorityLabel: 'प्राथमिकता',
    descriptionLabel: 'शिकायत का संक्षिप्त विवरण',
    originalTranscriptLabel: 'आपके द्वारा बोले गए शब्द',
    addPhotoEvidence: 'फोटो प्रमाण जोड़ें',
    captureGPS: 'जीपीएस स्थान जोड़ें',
    reopenTicket: 'शिकायत पुनः खोलें',
    reopenReasonPlaceholder: 'कृपया बताएं समस्या का समाधान क्यों नहीं हुआ...',
    officialPortalTitle: 'ग्राम पंचायत प्रशासनिक कार्यक्षेत्र',
    voiceCommandsHint: 'उपलब्ध आवाज निर्देश: "समस्या बताएं", "स्थान बदलें", "दर्ज करें", "स्थिति देखें", "रद्द करें"',
    categories: {
      WATER_SUPPLY: 'पेयजल आपूर्ति',
      DRAINAGE_SEWAGE: 'नाली एवं सीवेज',
      ROADS: 'सड़कें एवं रास्ते',
      STREET_LIGHTING: 'स्ट्रीट लाइट',
      WASTE_MANAGEMENT: 'कचरा प्रबंधन एवं स्वच्छता',
      PUBLIC_HEALTH_SANITATION: 'जन स्वास्थ्य एवं स्वच्छता',
      PUBLIC_ASSETS: 'सार्वजनिक भवन एवं संपत्ति',
      OTHER: 'अन्य शिकायतें',
    },
    statuses: {
      SUBMITTED: 'प्राप्त हुई',
      PENDING_VERIFICATION: 'जाँच की प्रतीक्षा',
      REGISTERED: 'दर्ज',
      ACKNOWLEDGED: 'स्वीकृत',
      ASSIGNED: 'कार्य सौंपा गया',
      IN_PROGRESS: 'प्रगति पर',
      WAITING_FOR_CITIZEN: 'नागरिक से जानकारी प्रतीक्षित',
      RESOLVED: 'निराकरण पूर्ण',
      CLOSED: 'बंद',
      REOPENED: 'पुनः खुली',
    },
  },
  kn: {
    portalTitle: 'ಗ್ರಾಮಸೇತು',
    portalSubtitle: 'ಗ್ರಾಮ ಪಂಚಾಯತ್ ಧ್ವನಿ ಆಧಾರಿತ ಸಾರ್ವಜನಿಕ ದೂರು ಮತ್ತು ನಿರ್ವಹಣಾ ಪೋರ್ಟಲ್',
    speakComplaint: 'ಮಾತನಾಡಿ ದೂರು ದಾಖಲಿಸಿ',
    trackComplaint: 'ದೂರಿನ ಸ್ಥಿತಿ ತಿಳಿಯಿರಿ',
    myComplaints: 'ಎಲ್ಲಾ ದೂರುಗಳು',
    officialLogin: 'ಅಧಿಕಾರಿಗಳ ಲಾಗಿನ್',
    ivrHelpline: 'ಉಚಿತ ದೂರವಾಣಿ ಸಹಾಯವಾಣಿ',
    listeningPrompt: 'ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ಸರಳವಾಗಿ ಮಾತನಾಡಿ. ಉದಾ: "ರಾಮಪುರದಲ್ಲಿ ಶಾಲೆಯ ಹತ್ತಿರ ಚರಂಡಿ ಮುಚ್ಚಿಹೋಗಿದೆ."',
    tapToSpeak: 'ಮಾತನಾಡಲು ಒತ್ತಿರಿ',
    listeningState: 'ನಿಮ್ಮ ಧ್ವನಿಯನ್ನು ಆಲಿಸಲಾಗುತ್ತಿದೆ...',
    processingState: 'ದೂರನ್ನು ಅರ್ಥೈಸಿಕೊಳ್ಳಲಾಗುತ್ತಿದೆ...',
    clarificationRequired: 'ದೂರು ದಾಖಲಿಸಲು ವಿವರಗಳ ಅಗತ್ಯವಿದೆ',
    confirmComplaintTitle: 'ದೂರಿನ ಪರಿಶೀಲನೆ ಮತ್ತು ದೃಢೀಕರಣ',
    confirmPrompt: 'ದೂರು ದಾಖಲಿಸುವ ಮೊದಲು ವಿವರಗಳನ್ನು ದೃಢೀಕರಿಸಿ.',
    registerButton: 'ದೃಢೀಕರಿಸಿ ಮತ್ತು ದಾಖಲಿಸಿ ("ದಾಖಲಿಸಿ" ಎಂದು ಹೇಳಿ)',
    cancelButton: 'ರದ್ದುಗೊಳಿಸಿ',
    trySampleVoice: 'ಅಥವಾ ಈ ಮಾದರಿ ಧ್ವನಿ ವಾಕ್ಯಗಳನ್ನು ಬಳಸಿ:',
    ticketRegisteredTitle: 'ದೂರನ್ನು ಯಶಸ್ವಿಯಾಗಿ ದಾಖಲಿಸಲಾಗಿದೆ!',
    ticketIdLabel: 'ಟಿಕೆಟ್ ಸಂಖ್ಯೆ',
    targetResolutionLabel: 'ಪರಿಹಾರದ ನಿಗದಿತ ಗಡುವು',
    viewTrackTicket: 'ಸ್ಥಿತಿ ಪರಿಶೀಲಿಸಿ',
    registerAnother: 'ಮತ್ತೊಂದು ದೂರು ದಾಖಲಿಸಿ',
    categoryLabel: 'ವರ್ಗ',
    villageLabel: 'ಗ್ರಾಮ',
    landmarkLabel: 'ಸ್ಥಳ / ಗುರುತು',
    statusLabel: 'ಸ್ಥಿತಿ',
    priorityLabel: 'ಆದ್ಯತೆ',
    descriptionLabel: 'ವಿವರಣೆ',
    originalTranscriptLabel: 'ನೀವು ಮಾತನಾಡಿದ ಮೂಲ ಪದಗಳು',
    addPhotoEvidence: 'ಭಾವಚಿತ್ರ ಲಗತ್ತಿಸಿ',
    captureGPS: 'ಜಿಪಿಎಸ್ ಸ್ಥಳ ಲಗತ್ತಿಸಿ',
    reopenTicket: 'ದೂರನ್ನು ಪುನಃ ತೆರೆಯಿರಿ',
    reopenReasonPlaceholder: 'ಸಮಸ್ಯೆ ಬಗೆಹರಿಯದಿರಲು ಕಾರಣವೇನು ತಿಳಿಸಿ...',
    officialPortalTitle: 'ಗ್ರಾಮ ಪಂಚಾಯತ್ ಅಧಿಕೃತ ಕಚೇರಿ',
    voiceCommandsHint: 'ಧ್ವನಿ ಆಜ್ಞೆಗಳು: "ದೂರು ದಾಖಲಿಸಿ", "ಸ್ಥಳ ಬದಲಾಯಿಸಿ", "ಸ್ಥಿತಿ ತಿಳಿಸಿ", "ರದ್ದು"',
    categories: {
      WATER_SUPPLY: 'ಕುಡಿಯುವ ನೀರು ಸರಬರಾಜು',
      DRAINAGE_SEWAGE: 'ಚರಂಡಿ ಮತ್ತು ಒಳಚರಂಡಿ',
      ROADS: 'ರಸ್ತೆಗಳು ಮತ್ತು ಪಾದಚಾರಿ ಮಾರ್ಗ',
      STREET_LIGHTING: 'ಬೀದಿ ದೀಪಗಳು',
      WASTE_MANAGEMENT: 'ಘನತ್ಯಾಜ್ಯ ನಿರ್ವಹಣೆ',
      PUBLIC_HEALTH_SANITATION: 'ಸಾರ್ವಜನಿಕ ಆರೋಗ್ಯ ಮತ್ತು ನೈರ್ಮಲ್ಯ',
      PUBLIC_ASSETS: 'ಸಾರ್ವಜನಿಕ ಕಟ್ಟಡ ಮತ್ತು ಆಸ್ತಿ',
      OTHER: 'ಇತರೆ ಸಮಸ್ಯೆಗಳು',
    },
    statuses: {
      SUBMITTED: 'ದಾಖಲಾಗಿದೆ',
      PENDING_VERIFICATION: 'ಪರಿಶೀಲನೆಗೆ ಕಾಯುತ್ತಿದೆ',
      REGISTERED: 'ನೋಂದಾಯಿಸಲಾಗಿದೆ',
      ACKNOWLEDGED: 'ಸ್ವೀಕರಿಸಲಾಗಿದೆ',
      ASSIGNED: 'ಹಂಚಿಕೆ ಮಾಡಲಾಗಿದೆ',
      IN_PROGRESS: 'ಕಾರ್ಯ ಪ್ರಗತಿಯಲ್ಲಿದೆ',
      WAITING_FOR_CITIZEN: 'ವಿವರಣೆ ನಿರೀಕ್ಷಿಸಲಾಗಿದೆ',
      RESOLVED: 'ಪರಿಹರಿಸಲಾಗಿದೆ',
      CLOSED: 'ಮುಕ್ತಾಯಗೊಂಡಿದೆ',
      REOPENED: 'ಮರುತೆರೆಯಲಾಗಿದೆ',
    },
  },
};
