"""All citizen-facing conversation text in Kannada, Hindi and English.
NOTE: Kannada/Hindi wording should be reviewed by native speakers before go-live."""

MESSAGES = {
 "en": {
  "greeting": "Namaste. Please press the microphone and tell us your problem in your own words.",
  "ask_village": "Which village is this problem in?",
  "ask_ward": "Which ward number is this?",
  "ask_landmark": "Can you tell me the nearest landmark, such as a school, temple or shop?",
  "ask_category": "What kind of problem is this? Please choose one.",
  "readback": "I understood your complaint like this: {summary}. Village: {village}.{landmark}{dept}",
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
  "greeting_voice": "Namaste. Please tell me your problem.",
  "language_unclear": "I could not tell which language you spoke. Please say it again in Kannada, Hindi or English.",
  "service_unavailable": "Our speech service is not working right now, but your recording is saved safely. A Panchayat officer will listen to it and register your complaint. Your number is {ticket_id}.",
  "ask_name": "May I know your name?",
  "ask_phone": "Please say your mobile number, one digit at a time.",
  "confirm_phone": "Your number is {digits}. Is that correct? Say yes or no.",
  "name_retry": "I could not catch your name. Please say it again.",
  "phone_retry": "I could not catch the number. Please say it again, one digit at a time.",
  "phone_skipped": "Okay. I will register your complaint without a mobile number, so you will not get updates.",
  "correction_prompt": "Okay. What should I change? Please tell me again.",
  "dept_announce": " I will send this to the {department} department.",
  "register_question": " Shall I register it? Say yes or no.",
  "speak_again": "Sorry, I could not hear you well. Please speak again.",
  "landmark_none": "Okay, no landmark.",
  "edit_which": "Which one would you like to change: the problem, the village, the landmark, your name, or your mobile number?",
  "edit_unclear": "Please say which one: problem, village, landmark, name, or number.",
  "ask_problem_again": "Okay. Please tell me your problem again.",
  "edit_nothing": "Okay, nothing changed.",
  "village_fixed": "Your village is {village} and it cannot be changed here.",
  "retry_unclear": "I did not catch a complaint. Please tell me your problem in a few words.",
  "retry_example": "Please speak a little closer and say what is wrong, for example: the drain near the school is blocked.",
  "paused_resume": "I could not hear you. Tap the microphone when you are ready, and we will continue.",
 },
 "hi": {
  "greeting": "नमस्ते। कृपया माइक दबाएं और अपनी समस्या अपने शब्दों में बताएं।",
  "ask_village": "यह समस्या किस गाँव में है?",
  "ask_ward": "यह कौन से वार्ड नंबर में है?",
  "ask_landmark": "कृपया पास की कोई पहचान बताएं, जैसे स्कूल, मंदिर या दुकान।",
  "ask_category": "यह किस तरह की समस्या है? कृपया एक चुनें।",
  "readback": "मैंने आपकी शिकायत ऐसे समझी: {summary}। गाँव: {village}।{landmark}{dept}",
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
  "greeting_voice": "नमस्ते। कृपया अपनी समस्या बताइए।",
  "language_unclear": "मैं समझ नहीं पाया कि आपने कौन सी भाषा बोली। कृपया कन्नड़, हिंदी या अंग्रेज़ी में फिर से बोलिए।",
  "service_unavailable": "हमारी आवाज़ पहचानने की सेवा अभी काम नहीं कर रही, लेकिन आपकी रिकॉर्डिंग सुरक्षित है। पंचायत अधिकारी इसे सुनकर शिकायत दर्ज करेंगे। आपका नंबर {ticket_id} है।",
  "ask_name": "कृपया अपना नाम बताइए।",
  "ask_phone": "कृपया अपना मोबाइल नंबर एक-एक अंक बोलकर बताइए।",
  "confirm_phone": "आपका नंबर {digits} है। क्या यह सही है? हाँ या नहीं बोलिए।",
  "name_retry": "नाम समझ नहीं आया। कृपया फिर से बोलिए।",
  "phone_retry": "नंबर समझ नहीं आया। कृपया एक-एक अंक करके फिर से बोलिए।",
  "phone_skipped": "ठीक है। मैं आपकी शिकायत बिना मोबाइल नंबर के दर्ज करूँगा, इसलिए आपको जानकारी नहीं मिलेगी।",
  "correction_prompt": "ठीक है। क्या बदलना है? कृपया फिर से बताइए।",
  "dept_announce": " मैं इसे {department} विभाग को भेजूँगा।",
  "register_question": " क्या मैं इसे दर्ज करूँ? हाँ या नहीं बोलिए।",
  "speak_again": "क्षमा करें, ठीक से सुनाई नहीं दिया। कृपया फिर से बोलिए।",
  "landmark_none": "ठीक है, कोई पहचान नहीं।",
  "edit_which": "आप क्या बदलना चाहते हैं: समस्या, गाँव, पहचान, आपका नाम, या मोबाइल नंबर?",
  "edit_unclear": "कृपया बताइए: समस्या, गाँव, पहचान, नाम, या नंबर।",
  "ask_problem_again": "ठीक है। कृपया अपनी समस्या फिर से बताइए।",
  "edit_nothing": "ठीक है, कुछ नहीं बदला।",
  "village_fixed": "आपका गाँव {village} है और इसे यहाँ बदला नहीं जा सकता।",
  "retry_unclear": "मुझे शिकायत समझ नहीं आई। कृपया अपनी समस्या कुछ शब्दों में बताइए।",
  "retry_example": "कृपया थोड़ा पास से बोलिए और बताइए क्या गड़बड़ है, जैसे: स्कूल के पास नाली बंद है।",
  "paused_resume": "मुझे सुनाई नहीं दिया। जब आप तैयार हों, माइक दबाइए, हम आगे बढ़ेंगे।",
 },
 "kn": {
  "greeting": "ನಮಸ್ಕಾರ. ದಯವಿಟ್ಟು ಮೈಕ್ ಒತ್ತಿ ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ನಿಮ್ಮ ಮಾತಿನಲ್ಲಿ ಹೇಳಿ.",
  "ask_village": "ಈ ಸಮಸ್ಯೆ ಯಾವ ಗ್ರಾಮದಲ್ಲಿ ಇದೆ?",
  "ask_ward": "ಇದು ಯಾವ ವಾರ್ಡ್ ಸಂಖ್ಯೆಯಲ್ಲಿದೆ?",
  "ask_landmark": "ಹತ್ತಿರದ ಗುರುತು ಹೇಳಿ, ಉದಾಹರಣೆಗೆ ಶಾಲೆ, ದೇವಸ್ಥಾನ ಅಥವಾ ಅಂಗಡಿ.",
  "ask_category": "ಇದು ಯಾವ ರೀತಿಯ ಸಮಸ್ಯೆ? ದಯವಿಟ್ಟು ಒಂದನ್ನು ಆಯ್ಕೆ ಮಾಡಿ.",
  "readback": "ನಾನು ನಿಮ್ಮ ದೂರನ್ನು ಹೀಗೆ ಅರ್ಥಮಾಡಿಕೊಂಡೆ: {summary}. ಗ್ರಾಮ: {village}.{landmark}{dept}",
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
  "greeting_voice": "ನಮಸ್ಕಾರ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ಹೇಳಿ.",
  "language_unclear": "ನೀವು ಯಾವ ಭಾಷೆಯಲ್ಲಿ ಮಾತನಾಡಿದ್ದೀರಿ ಎಂದು ತಿಳಿಯಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಕನ್ನಡ, ಹಿಂದಿ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಮತ್ತೆ ಹೇಳಿ.",
  "service_unavailable": "ನಮ್ಮ ಧ್ವನಿ ಗುರುತಿಸುವ ಸೇವೆ ಈಗ ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲ, ಆದರೆ ನಿಮ್ಮ ರೆಕಾರ್ಡಿಂಗ್ ಸುರಕ್ಷಿತವಾಗಿದೆ. ಪಂಚಾಯತ್ ಅಧಿಕಾರಿ ಅದನ್ನು ಕೇಳಿ ದೂರು ನೋಂದಾಯಿಸುತ್ತಾರೆ. ನಿಮ್ಮ ಸಂಖ್ಯೆ {ticket_id}.",
  "ask_name": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಹೆಸರು ಹೇಳಿ.",
  "ask_phone": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಮೊಬೈಲ್ ಸಂಖ್ಯೆಯನ್ನು ಒಂದೊಂದು ಅಂಕೆಯಾಗಿ ಹೇಳಿ.",
  "confirm_phone": "ನಿಮ್ಮ ಸಂಖ್ಯೆ {digits}. ಇದು ಸರಿಯೇ? ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ.",
  "name_retry": "ಹೆಸರು ಅರ್ಥವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ.",
  "phone_retry": "ಸಂಖ್ಯೆ ಅರ್ಥವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಒಂದೊಂದು ಅಂಕೆಯಾಗಿ ಮತ್ತೆ ಹೇಳಿ.",
  "phone_skipped": "ಸರಿ. ಮೊಬೈಲ್ ಸಂಖ್ಯೆ ಇಲ್ಲದೆ ನಿಮ್ಮ ದೂರನ್ನು ನೋಂದಾಯಿಸುತ್ತೇನೆ, ಹಾಗಾಗಿ ನಿಮಗೆ ಮಾಹಿತಿ ಸಿಗುವುದಿಲ್ಲ.",
  "correction_prompt": "ಸರಿ. ಏನು ಬದಲಾಯಿಸಬೇಕು? ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ.",
  "dept_announce": " ನಾನು ಇದನ್ನು {department} ಇಲಾಖೆಗೆ ಕಳುಹಿಸುತ್ತೇನೆ.",
  "register_question": " ನಾನು ಇದನ್ನು ನೋಂದಾಯಿಸಬೇಕೇ? ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ.",
  "speak_again": "ಕ್ಷಮಿಸಿ, ಸರಿಯಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಹೇಳಿ.",
  "landmark_none": "ಸರಿ, ಗುರುತು ಇಲ್ಲ.",
  "edit_which": "ಯಾವುದನ್ನು ಬದಲಾಯಿಸಬೇಕು: ಸಮಸ್ಯೆ, ಗ್ರಾಮ, ಗುರುತು, ನಿಮ್ಮ ಹೆಸರು, ಅಥವಾ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ?",
  "edit_unclear": "ದಯವಿಟ್ಟು ಹೇಳಿ: ಸಮಸ್ಯೆ, ಗ್ರಾಮ, ಗುರುತು, ಹೆಸರು, ಅಥವಾ ಸಂಖ್ಯೆ.",
  "ask_problem_again": "ಸರಿ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ಮತ್ತೆ ಹೇಳಿ.",
  "edit_nothing": "ಸರಿ, ಏನೂ ಬದಲಾಗಿಲ್ಲ.",
  "village_fixed": "ನಿಮ್ಮ ಗ್ರಾಮ {village}. ಇದನ್ನು ಇಲ್ಲಿ ಬದಲಾಯಿಸಲು ಸಾಧ್ಯವಿಲ್ಲ.",
  "retry_unclear": "ನನಗೆ ದೂರು ಅರ್ಥವಾಗಲಿಲ್ಲ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ಕೆಲವು ಮಾತುಗಳಲ್ಲಿ ಹೇಳಿ.",
  "retry_example": "ದಯವಿಟ್ಟು ಸ್ವಲ್ಪ ಹತ್ತಿರ ಮಾತನಾಡಿ ಮತ್ತು ಏನು ತೊಂದರೆ ಎಂದು ಹೇಳಿ, ಉದಾಹರಣೆಗೆ: ಶಾಲೆಯ ಹತ್ತಿರ ಚರಂಡಿ ಕಟ್ಟಿಕೊಂಡಿದೆ.",
  "paused_resume": "ನನಗೆ ಕೇಳಿಸಲಿಲ್ಲ. ನೀವು ಸಿದ್ಧರಾದಾಗ ಮೈಕ್ ಒತ್ತಿ, ನಾವು ಮುಂದುವರಿಯೋಣ.",
 },
}

NAME_NOT_GIVEN = {"en": "Name not given", "hi": "नाम नहीं बताया", "kn": "ಹೆಸರು ಹೇಳಿಲ್ಲ"}

PENDING_REVIEW_LABEL = {
 "en": "Voice complaint saved. Waiting for officer review.",
 "hi": "आवाज़ वाली शिकायत सुरक्षित है। अधिकारी की जाँच की प्रतीक्षा है।",
 "kn": "ಧ್ವನಿ ದೂರು ಉಳಿಸಲಾಗಿದೆ. ಅಧಿಕಾರಿಯ ಪರಿಶೀಲನೆಗಾಗಿ ಕಾಯಲಾಗುತ್ತಿದೆ.",
}


def msg(key: str, lang: str, **kw) -> str:
    table = MESSAGES.get(lang) or MESSAGES["en"]
    text = table.get(key) or MESSAGES["en"][key]
    return text.format(**kw) if kw else text


def multi(key: str, first: str = "kn", **kw):
    """The same prompt in all three languages, as [{"language","text"}] spoken one after another (phone language first)."""
    order = [first] + [l for l in ("kn", "hi", "en") if l != first]
    return [{"language": l, "text": msg(key, l, **kw)} for l in order]


# S-13 additions
MESSAGES['en']['discarded'] = 'Cancelled. Your recording and details have been deleted. Nothing was registered.'
MESSAGES['en']['recording_notice'] = 'This call is recorded so that an officer can listen to your complaint.'
MESSAGES['en']['helpline_intro'] = 'GramSetu Gram Panchayat helpline. Please speak your complaint after the beep. Stay quiet for five seconds when you are done, or say finish.'
MESSAGES['hi']['discarded'] = 'रद्द किया गया। आपकी रिकॉर्डिंग और जानकारी हटा दी गई है। कुछ भी दर्ज नहीं हुआ।'
MESSAGES['hi']['recording_notice'] = 'यह कॉल रिकॉर्ड की जा रही है ताकि अधिकारी आपकी शिकायत सुन सकें।'
MESSAGES['hi']['helpline_intro'] = 'ग्राम सेतु ग्राम पंचायत हेल्पलाइन। बीप के बाद अपनी शिकायत बोलिए। पूरा होने पर पाँच सेकंड चुप रहिए, या खत्म बोलिए।'
MESSAGES['kn']['discarded'] = 'ರದ್ದುಪಡಿಸಲಾಗಿದೆ. ನಿಮ್ಮ ರೆಕಾರ್ಡಿಂಗ್ ಮತ್ತು ವಿವರಗಳನ್ನು ಅಳಿಸಲಾಗಿದೆ. ಏನನ್ನೂ ನೋಂದಾಯಿಸಿಲ್ಲ.'
MESSAGES['kn']['recording_notice'] = 'ಅಧಿಕಾರಿಗಳು ನಿಮ್ಮ ದೂರನ್ನು ಕೇಳಲು ಈ ಕರೆಯನ್ನು ರೆಕಾರ್ಡ್ ಮಾಡಲಾಗುತ್ತಿದೆ.'
MESSAGES['kn']['helpline_intro'] = 'ಗ್ರಾಮ ಸೇತು ಗ್ರಾಮ ಪಂಚಾಯತ್ ಸಹಾಯವಾಣಿ. ಬೀಪ್ ನಂತರ ನಿಮ್ಮ ದೂರನ್ನು ಹೇಳಿ. ಮುಗಿದ ಮೇಲೆ ಐದು ಸೆಕೆಂಡ್ ಮೌನವಾಗಿರಿ ಅಥವಾ ಮುಗಿಯಿತು ಎನ್ನಿ.'
