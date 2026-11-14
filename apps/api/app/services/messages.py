"""All citizen-facing conversation text in Kannada, Hindi and English.
NOTE: Kannada/Hindi wording should be reviewed by native speakers before go-live."""

MESSAGES = {
 "en": {
  "greeting": "Namaste. Please press the microphone and tell us your problem in your own words.",
  "ask_village": "Which village is this problem in?",
  "ask_ward": "Which ward number is this?",
  "ask_landmark": "Can you tell me the nearest landmark, such as a school, temple or shop?",
  "ask_category": "What kind of problem is this? Please choose one.",
  "readback": "I understood your complaint like this: {summary}. Village: {village}.{ctype}{landmark} Please confirm, edit, or record again.",
  "readback_landmark": " Landmark: {landmark}.",
  "readback_type": " Type: {category}.",
  "readback_review": " This will be checked by a Panchayat officer after you confirm.",
  "other_issues": " You mentioned other problems too. Please report each one separately after this.",
  "registered_success": "Your complaint is registered. Your number is {ticket_id}. Please note it down.",
  "review_submitted": "We saved your recording. A Panchayat officer will listen to it and register your complaint. Your number is {ticket_id}.",
  "transcription_failed": "Sorry, we could not understand the recording, but it is saved safely. You can try again, type your problem, or send it to the office as it is.",
  "empty_speech": "We could not hear anything. Please speak close to the phone and try again.",
  "not_a_complaint": "I can help you register a complaint. Please tell me what problem you want to report.",
  "cancelled": "Cancelled. Your recording stays saved with the Panchayat for records.",
  "need_contact": "Please enter your name and mobile number so we can send you updates.",
  "invalid_village": "I could not find that village. Please choose your village from the list.",
  "invalid_field": "That value is not valid. Please choose from the list.",
  "rerecord": "Okay. Please press the microphone and tell us again.",
  "edited": "Updated. Please check and confirm.",
  "cannot_register": "We still need some details before registering.",
 },
 "hi": {
  "greeting": "नमस्ते। कृपया माइक दबाएं और अपनी समस्या अपने शब्दों में बताएं।",
  "ask_village": "यह समस्या किस गाँव में है?",
  "ask_ward": "यह कौन से वार्ड नंबर में है?",
  "ask_landmark": "कृपया पास की कोई पहचान बताएं, जैसे स्कूल, मंदिर या दुकान।",
  "ask_category": "यह किस तरह की समस्या है? कृपया एक चुनें।",
  "readback": "मैंने आपकी शिकायत ऐसे समझी: {summary}। गाँव: {village}।{ctype}{landmark} कृपया पुष्टि करें, बदलें, या दोबारा रिकॉर्ड करें।",
  "readback_landmark": " पहचान: {landmark}।",
  "readback_type": " प्रकार: {category}।",
  "readback_review": " पुष्टि के बाद पंचायत अधिकारी इसकी जाँच करेंगे।",
  "other_issues": " आपने और भी समस्याएँ बताई हैं। कृपया हर समस्या अलग से दर्ज करें।",
  "registered_success": "आपकी शिकायत दर्ज हो गई है। आपका नंबर {ticket_id} है। कृपया इसे लिख लें।",
  "review_submitted": "आपकी रिकॉर्डिंग सुरक्षित रख ली गई है। पंचायत अधिकारी इसे सुनकर शिकायत दर्ज करेंगे। आपका नंबर {ticket_id} है।",
  "transcription_failed": "क्षमा करें, रिकॉर्डिंग समझ नहीं आई, लेकिन वह सुरक्षित रखी गई है। आप दोबारा कोशिश कर सकते हैं, समस्या लिख सकते हैं, या इसे वैसे ही कार्यालय को भेज सकते हैं।",
  "empty_speech": "कुछ सुनाई नहीं दिया। कृपया फोन के पास बोलें और दोबारा कोशिश करें।",
  "not_a_complaint": "मैं शिकायत दर्ज करने में मदद कर सकता हूँ। कृपया बताएं कि आप कौन सी समस्या दर्ज करना चाहते हैं।",
  "cancelled": "रद्द किया गया। आपकी रिकॉर्डिंग पंचायत के रिकॉर्ड में सुरक्षित रहेगी।",
  "need_contact": "कृपया अपना नाम और मोबाइल नंबर लिखें ताकि हम आपको जानकारी भेज सकें।",
  "invalid_village": "वह गाँव नहीं मिला। कृपया सूची से अपना गाँव चुनें।",
  "invalid_field": "यह मान सही नहीं है। कृपया सूची से चुनें।",
  "rerecord": "ठीक है। कृपया माइक दबाकर दोबारा बताएं।",
  "edited": "बदल दिया गया। कृपया देखकर पुष्टि करें।",
  "cannot_register": "दर्ज करने से पहले कुछ जानकारी और चाहिए।",
 },
 "kn": {
  "greeting": "ನಮಸ್ಕಾರ. ದಯವಿಟ್ಟು ಮೈಕ್ ಒತ್ತಿ ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ನಿಮ್ಮ ಮಾತಿನಲ್ಲಿ ಹೇಳಿ.",
  "ask_village": "ಈ ಸಮಸ್ಯೆ ಯಾವ ಗ್ರಾಮದಲ್ಲಿ ಇದೆ?",
  "ask_ward": "ಇದು ಯಾವ ವಾರ್ಡ್ ಸಂಖ್ಯೆಯಲ್ಲಿದೆ?",
  "ask_landmark": "ಹತ್ತಿರದ ಗುರುತು ಹೇಳಿ, ಉದಾಹರಣೆಗೆ ಶಾಲೆ, ದೇವಸ್ಥಾನ ಅಥವಾ ಅಂಗಡಿ.",
  "ask_category": "ಇದು ಯಾವ ರೀತಿಯ ಸಮಸ್ಯೆ? ದಯವಿಟ್ಟು ಒಂದನ್ನು ಆಯ್ಕೆ ಮಾಡಿ.",
  "readback": "ನಾನು ನಿಮ್ಮ ದೂರನ್ನು ಹೀಗೆ ಅರ್ಥಮಾಡಿಕೊಂಡೆ: {summary}. ಗ್ರಾಮ: {village}.{ctype}{landmark} ದಯವಿಟ್ಟು ಖಚಿತಪಡಿಸಿ, ಬದಲಾಯಿಸಿ, ಅಥವಾ ಮತ್ತೆ ರೆಕಾರ್ಡ್ ಮಾಡಿ.",
  "readback_landmark": " ಗುರುತು: {landmark}.",
  "readback_type": " ವಿಧ: {category}.",
  "readback_review": " ನೀವು ಖಚಿತಪಡಿಸಿದ ನಂತರ ಪಂಚಾಯತ್ ಅಧಿಕಾರಿ ಇದನ್ನು ಪರಿಶೀಲಿಸುತ್ತಾರೆ.",
  "other_issues": " ನೀವು ಬೇರೆ ಸಮಸ್ಯೆಗಳನ್ನೂ ಹೇಳಿದ್ದೀರಿ. ದಯವಿಟ್ಟು ಪ್ರತಿಯೊಂದನ್ನು ಪ್ರತ್ಯೇಕವಾಗಿ ದಾಖಲಿಸಿ.",
  "registered_success": "ನಿಮ್ಮ ದೂರು ನೋಂದಾಯಿಸಲಾಗಿದೆ. ನಿಮ್ಮ ಸಂಖ್ಯೆ {ticket_id}. ದಯವಿಟ್ಟು ಬರೆದಿಟ್ಟುಕೊಳ್ಳಿ.",
  "review_submitted": "ನಿಮ್ಮ ರೆಕಾರ್ಡಿಂಗ್ ಸುರಕ್ಷಿತವಾಗಿ ಉಳಿಸಲಾಗಿದೆ. ಪಂಚಾಯತ್ ಅಧಿಕಾರಿ ಅದನ್ನು ಕೇಳಿ ದೂರು ನೋಂದಾಯಿಸುತ್ತಾರೆ. ನಿಮ್ಮ ಸಂಖ್ಯೆ {ticket_id}.",
  "transcription_failed": "ಕ್ಷಮಿಸಿ, ರೆಕಾರ್ಡಿಂಗ್ ಅರ್ಥವಾಗಲಿಲ್ಲ, ಆದರೆ ಅದು ಸುರಕ್ಷಿತವಾಗಿ ಉಳಿದಿದೆ. ನೀವು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಬಹುದು, ಸಮಸ್ಯೆಯನ್ನು ಬರೆಯಬಹುದು, ಅಥವಾ ಹಾಗೆಯೇ ಕಚೇರಿಗೆ ಕಳುಹಿಸಬಹುದು.",
  "empty_speech": "ಏನೂ ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಫೋನ್ ಹತ್ತಿರ ಮಾತನಾಡಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
  "not_a_complaint": "ನಾನು ದೂರು ನೋಂದಾಯಿಸಲು ಸಹಾಯ ಮಾಡಬಲ್ಲೆ. ನೀವು ಯಾವ ಸಮಸ್ಯೆಯನ್ನು ವರದಿ ಮಾಡಬೇಕು ಎಂದು ಹೇಳಿ.",
  "cancelled": "ರದ್ದುಪಡಿಸಲಾಗಿದೆ. ನಿಮ್ಮ ರೆಕಾರ್ಡಿಂಗ್ ಪಂಚಾಯತ್ ದಾಖಲೆಗಳಲ್ಲಿ ಸುರಕ್ಷಿತವಾಗಿರುತ್ತದೆ.",
  "need_contact": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಹೆಸರು ಮತ್ತು ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ನಮೂದಿಸಿ, ಆಗ ನಾವು ನಿಮಗೆ ಮಾಹಿತಿ ಕಳುಹಿಸಬಹುದು.",
  "invalid_village": "ಆ ಗ್ರಾಮ ಸಿಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಪಟ್ಟಿಯಿಂದ ನಿಮ್ಮ ಗ್ರಾಮ ಆಯ್ಕೆ ಮಾಡಿ.",
  "invalid_field": "ಈ ಮೌಲ್ಯ ಸರಿಯಲ್ಲ. ದಯವಿಟ್ಟು ಪಟ್ಟಿಯಿಂದ ಆಯ್ಕೆ ಮಾಡಿ.",
  "rerecord": "ಸರಿ. ದಯವಿಟ್ಟು ಮೈಕ್ ಒತ್ತಿ ಮತ್ತೆ ಹೇಳಿ.",
  "edited": "ಬದಲಾಯಿಸಲಾಗಿದೆ. ದಯವಿಟ್ಟು ನೋಡಿ ಖಚಿತಪಡಿಸಿ.",
  "cannot_register": "ನೋಂದಾಯಿಸುವ ಮೊದಲು ಇನ್ನಷ್ಟು ವಿವರಗಳು ಬೇಕು.",
 },
}

PENDING_REVIEW_LABEL = {
 "en": "Voice complaint saved. Waiting for officer review.",
 "hi": "आवाज़ वाली शिकायत सुरक्षित है। अधिकारी की जाँच की प्रतीक्षा है।",
 "kn": "ಧ್ವನಿ ದೂರು ಉಳಿಸಲಾಗಿದೆ. ಅಧಿಕಾರಿಯ ಪರಿಶೀಲನೆಗಾಗಿ ಕಾಯಲಾಗುತ್ತಿದೆ.",
}


def msg(key: str, lang: str, **kw) -> str:
    table = MESSAGES.get(lang) or MESSAGES["en"]
    text = table.get(key) or MESSAGES["en"][key]
    return text.format(**kw) if kw else text
