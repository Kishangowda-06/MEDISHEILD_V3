"""Multilingual (English / Hindi / Kannada) AI Healthcare Companion.

Runs fully offline: a curated medical-terminology glossary plus application-guidance intents, matched
on keywords in all three languages. It explains terms and helps people use MedShield. It does NOT
diagnose, interpret personal results, or give treatment/dose advice.
"""
import re

LANGS = ("en", "hi", "kn")

DISCLAIMER = {
    "en": "I can explain terms and help with MedShield, but I cannot diagnose or advise on treatment. Please talk to your doctor. In an emergency call your local emergency number (112 in India).",
    "hi": "मैं शब्दों को समझा सकता हूँ और MedShield में मदद कर सकता हूँ, लेकिन निदान या इलाज की सलाह नहीं दे सकता। कृपया अपने डॉक्टर से बात करें। आपात स्थिति में अपने स्थानीय आपातकालीन नंबर (भारत में 112) पर कॉल करें।",
    "kn": "ನಾನು ಪದಗಳನ್ನು ವಿವರಿಸಬಹುದು ಮತ್ತು MedShield ಬಳಕೆಗೆ ಸಹಾಯ ಮಾಡಬಹುದು, ಆದರೆ ರೋಗನಿರ್ಣಯ ಅಥವಾ ಚಿಕಿತ್ಸೆಯ ಸಲಹೆ ನೀಡಲಾರೆ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ವೈದ್ಯರೊಂದಿಗೆ ಮಾತನಾಡಿ. ತುರ್ತು ಸ್ಥಿತಿಯಲ್ಲಿ ನಿಮ್ಮ ಸ್ಥಳೀಯ ತುರ್ತು ಸಂಖ್ಯೆಗೆ (ಭಾರತದಲ್ಲಿ 112) ಕರೆ ಮಾಡಿ.",
}

# term key -> (keywords in any language, {lang: explanation})
GLOSSARY = {
    "hypertension": (["hypertension", "high blood pressure", "उच्च रक्तचाप", "हाई बीपी", "ಅಧಿಕ ರಕ್ತದೊತ್ತಡ", "ಹೈಪರ್‌ಟೆನ್ಷನ್"], {
        "en": "Hypertension means blood pressure that stays higher than normal. It makes the heart and blood vessels work harder, so doctors monitor and treat it.",
        "hi": "हाइपरटेंशन यानी रक्तचाप का सामान्य से अधिक बना रहना। इससे हृदय और रक्त वाहिकाओं पर ज़्यादा ज़ोर पड़ता है, इसलिए डॉक्टर इसकी निगरानी और इलाज करते हैं।",
        "kn": "ಹೈಪರ್‌ಟೆನ್ಷನ್ ಎಂದರೆ ರಕ್ತದೊತ್ತಡ ಸಾಮಾನ್ಯಕ್ಕಿಂತ ಹೆಚ್ಚಾಗಿಯೇ ಇರುವುದು. ಇದರಿಂದ ಹೃದಯ ಮತ್ತು ರಕ್ತನಾಳಗಳ ಮೇಲೆ ಹೆಚ್ಚು ಒತ್ತಡ ಬೀಳುತ್ತದೆ; ಆದ್ದರಿಂದ ವೈದ್ಯರು ಇದನ್ನು ಗಮನಿಸಿ ಚಿಕಿತ್ಸೆ ನೀಡುತ್ತಾರೆ."}),
    "blood pressure": (["blood pressure", "bp", "रक्तचाप", "ब्लड प्रेशर", "ರಕ್ತದೊತ್ತಡ", "ಬಿಪಿ"], {
        "en": "Blood pressure is the force of blood against artery walls. It is written as two numbers, e.g. 120/80: the top (systolic) is when the heart beats, the bottom (diastolic) is between beats.",
        "hi": "रक्तचाप वह दबाव है जो रक्त धमनियों की दीवारों पर डालता है। इसे दो संख्याओं में लिखते हैं, जैसे 120/80: ऊपर वाली (सिस्टोलिक) दिल धड़कने के समय और नीचे वाली (डायस्टोलिक) दो धड़कनों के बीच की होती है।",
        "kn": "ರಕ್ತದೊತ್ತಡ ಎಂದರೆ ರಕ್ತ ಅಪಧಮನಿಗಳ ಗೋಡೆಗಳ ಮೇಲೆ ಬೀರುವ ಒತ್ತಡ. ಇದನ್ನು 120/80 ಹೀಗೆ ಎರಡು ಸಂಖ್ಯೆಗಳಲ್ಲಿ ಬರೆಯುತ್ತಾರೆ: ಮೇಲಿನದು (ಸಿಸ್ಟೋಲಿಕ್) ಹೃದಯ ಬಡಿಯುವಾಗ, ಕೆಳಗಿನದು (ಡಯಾಸ್ಟೋಲಿಕ್) ಬಡಿತಗಳ ನಡುವೆ."}),
    "diabetes": (["diabetes", "diabetic", "sugar", "मधुमेह", "डायबिटीज", "शुगर", "ಮಧುಮೇಹ", "ಡಯಾಬಿಟಿಸ್", "ಸಕ್ಕರೆ ಕಾಯಿಲೆ"], {
        "en": "Diabetes is a long-term condition where the body cannot keep blood sugar (glucose) in a healthy range, either because it makes too little insulin or cannot use it well.",
        "hi": "डायबिटीज़ एक लंबे समय की स्थिति है जिसमें शरीर रक्त शर्करा (ग्लूकोज़) को सही सीमा में नहीं रख पाता, क्योंकि इंसुलिन कम बनता है या ठीक से काम नहीं करता।",
        "kn": "ಡಯಾಬಿಟಿಸ್ ಒಂದು ದೀರ್ಘಕಾಲೀನ ಸ್ಥಿತಿ; ದೇಹವು ರಕ್ತದ ಸಕ್ಕರೆಯನ್ನು (ಗ್ಲೂಕೋಸ್) ಸರಿಯಾದ ಮಟ್ಟದಲ್ಲಿ ಇಡಲು ಆಗುವುದಿಲ್ಲ, ಏಕೆಂದರೆ ಇನ್ಸುಲಿನ್ ಕಡಿಮೆ ಉತ್ಪಾದನೆಯಾಗುತ್ತದೆ ಅಥವಾ ಸರಿಯಾಗಿ ಕೆಲಸ ಮಾಡುವುದಿಲ್ಲ."}),
    "hba1c": (["hba1c", "a1c", "glycated", "glycosylated", "एचबीए1सी", "ಎಚ್‌ಬಿಎ1ಸಿ"], {
        "en": "HbA1c is a blood test showing your average blood sugar over roughly the last 2–3 months. It is used to monitor diabetes control.",
        "hi": "HbA1c एक रक्त जाँच है जो पिछले लगभग 2–3 महीनों का औसत ब्लड शुगर दिखाती है। इसका उपयोग डायबिटीज़ के नियंत्रण की निगरानी में होता है।",
        "kn": "HbA1c ಒಂದು ರಕ್ತ ಪರೀಕ್ಷೆ; ಇದು ಕಳೆದ ಸುಮಾರು 2–3 ತಿಂಗಳ ಸರಾಸರಿ ರಕ್ತದ ಸಕ್ಕರೆ ಮಟ್ಟವನ್ನು ತೋರಿಸುತ್ತದೆ. ಮಧುಮೇಹ ನಿಯಂತ್ರಣವನ್ನು ಗಮನಿಸಲು ಇದನ್ನು ಬಳಸುತ್ತಾರೆ."}),
    "glucose": (["glucose", "fasting blood sugar", "fbs", "ppbs", "ग्लूकोज़", "ग्लूकोज", "ಗ್ಲೂಕೋಸ್"], {
        "en": "Glucose is the sugar in your blood that gives your body energy. 'Fasting' glucose is measured after not eating for several hours.",
        "hi": "ग्लूकोज़ आपके रक्त में मौजूद शर्करा है जो शरीर को ऊर्जा देती है। 'फास्टिंग' ग्लूकोज़ कई घंटे कुछ न खाने के बाद मापा जाता है।",
        "kn": "ಗ್ಲೂಕೋಸ್ ಎಂದರೆ ರಕ್ತದಲ್ಲಿರುವ ಸಕ್ಕರೆ; ಇದು ದೇಹಕ್ಕೆ ಶಕ್ತಿ ನೀಡುತ್ತದೆ. 'ಫಾಸ್ಟಿಂಗ್' ಗ್ಲೂಕೋಸ್ ಅನ್ನು ಹಲವು ಗಂಟೆ ಏನೂ ತಿನ್ನದ ನಂತರ ಅಳೆಯುತ್ತಾರೆ."}),
    "cholesterol": (["cholesterol", "ldl", "hdl", "lipid", "triglyceride", "कोलेस्ट्रॉल", "ಕೊಲೆಸ್ಟ್ರಾಲ್"], {
        "en": "Cholesterol is a fatty substance in blood. LDL is often called 'bad' cholesterol because too much can clog arteries; HDL is called 'good' because it helps remove cholesterol.",
        "hi": "कोलेस्ट्रॉल रक्त में पाया जाने वाला वसा जैसा पदार्थ है। LDL को 'खराब' कोलेस्ट्रॉल कहते हैं क्योंकि ज़्यादा होने पर धमनियाँ बंद हो सकती हैं; HDL 'अच्छा' है क्योंकि यह कोलेस्ट्रॉल हटाने में मदद करता है।",
        "kn": "ಕೊಲೆಸ್ಟ್ರಾಲ್ ರಕ್ತದಲ್ಲಿರುವ ಕೊಬ್ಬಿನಂಥ ಪದಾರ್ಥ. LDL ಅನ್ನು 'ಕೆಟ್ಟ' ಕೊಲೆಸ್ಟ್ರಾಲ್ ಎನ್ನುತ್ತಾರೆ, ಏಕೆಂದರೆ ಹೆಚ್ಚಾದರೆ ಅಪಧಮನಿಗಳು ಮುಚ್ಚಬಹುದು; HDL 'ಒಳ್ಳೆಯದು', ಏಕೆಂದರೆ ಅದು ಕೊಲೆಸ್ಟ್ರಾಲ್ ತೆಗೆಯಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ."}),
    "hemoglobin": (["hemoglobin", "haemoglobin", "hb", "हीमोग्लोबिन", "ಹಿಮೋಗ್ಲೋಬಿನ್"], {
        "en": "Haemoglobin is the protein in red blood cells that carries oxygen around the body. Low levels may cause tiredness and are checked in a blood count.",
        "hi": "हीमोग्लोबिन लाल रक्त कोशिकाओं का वह प्रोटीन है जो शरीर में ऑक्सीजन पहुँचाता है। इसका स्तर कम होने पर थकान हो सकती है; इसे रक्त जाँच में देखा जाता है।",
        "kn": "ಹಿಮೋಗ್ಲೋಬಿನ್ ಕೆಂಪು ರಕ್ತಕಣಗಳಲ್ಲಿರುವ ಪ್ರೋಟೀನ್; ಇದು ದೇಹಕ್ಕೆ ಆಮ್ಲಜನಕ ಸಾಗಿಸುತ್ತದೆ. ಕಡಿಮೆಯಾದರೆ ಆಯಾಸ ಉಂಟಾಗಬಹುದು; ರಕ್ತ ಪರೀಕ್ಷೆಯಲ್ಲಿ ಇದನ್ನು ನೋಡುತ್ತಾರೆ."}),
    "anemia": (["anemia", "anaemia", "एनीमिया", "खून की कमी", "ರಕ್ತಹೀನತೆ", "ಅನೀಮಿಯಾ"], {
        "en": "Anaemia means you have fewer healthy red blood cells or less haemoglobin than normal, so your body gets less oxygen. Causes include low iron or vitamins.",
        "hi": "एनीमिया यानी शरीर में स्वस्थ लाल रक्त कोशिकाएँ या हीमोग्लोबिन सामान्य से कम होना, जिससे शरीर को कम ऑक्सीजन मिलती है। कारणों में आयरन या विटामिन की कमी शामिल है।",
        "kn": "ರಕ್ತಹೀನತೆ ಎಂದರೆ ಆರೋಗ್ಯಕರ ಕೆಂಪು ರಕ್ತಕಣಗಳು ಅಥವಾ ಹಿಮೋಗ್ಲೋಬಿನ್ ಸಾಮಾನ್ಯಕ್ಕಿಂತ ಕಡಿಮೆ ಇರುವುದು; ಇದರಿಂದ ದೇಹಕ್ಕೆ ಕಡಿಮೆ ಆಮ್ಲಜನಕ ಸಿಗುತ್ತದೆ. ಕಬ್ಬಿಣ ಅಥವಾ ಜೀವಸತ್ವಗಳ ಕೊರತೆ ಕಾರಣವಾಗಬಹುದು."}),
    "cbc": (["cbc", "complete blood count", "full blood count", "सीबीसी", "ಸಿಬಿಸಿ"], {
        "en": "A CBC (complete blood count) is a common blood test that counts red cells, white cells and platelets and measures haemoglobin.",
        "hi": "CBC (संपूर्ण रक्त गणना) एक आम रक्त जाँच है जिसमें लाल कोशिकाएँ, श्वेत कोशिकाएँ और प्लेटलेट्स गिने जाते हैं तथा हीमोग्लोबिन मापा जाता है।",
        "kn": "CBC (ಸಂಪೂರ್ಣ ರಕ್ತ ಎಣಿಕೆ) ಒಂದು ಸಾಮಾನ್ಯ ರಕ್ತ ಪರೀಕ್ಷೆ; ಇದು ಕೆಂಪು ಕಣ, ಬಿಳಿ ಕಣ ಮತ್ತು ಪ್ಲೇಟ್‌ಲೆಟ್‌ಗಳನ್ನು ಎಣಿಸಿ ಹಿಮೋಗ್ಲೋಬಿನ್ ಅಳೆಯುತ್ತದೆ."}),
    "wbc": (["wbc", "white blood cell", "leukocyte", "श्वेत रक्त कोशिका", "ಬಿಳಿ ರಕ್ತಕಣ"], {
        "en": "White blood cells (WBC) are part of your immune system and fight infection. A high or low count can be a clue that the body is fighting something or that the immune system needs a closer look.",
        "hi": "श्वेत रक्त कोशिकाएँ (WBC) प्रतिरक्षा तंत्र का हिस्सा हैं और संक्रमण से लड़ती हैं। इनकी संख्या ज़्यादा या कम होना इस बात का संकेत हो सकता है कि शरीर किसी चीज़ से लड़ रहा है या प्रतिरक्षा तंत्र की जाँच ज़रूरी है।",
        "kn": "ಬಿಳಿ ರಕ್ತಕಣಗಳು (WBC) ರೋಗನಿರೋಧಕ ವ್ಯವಸ್ಥೆಯ ಭಾಗ; ಇವು ಸೋಂಕಿನ ವಿರುದ್ಧ ಹೋರಾಡುತ್ತವೆ. ಸಂಖ್ಯೆ ಹೆಚ್ಚು ಅಥವಾ ಕಡಿಮೆ ಇದ್ದರೆ ದೇಹ ಏನನ್ನೋ ಎದುರಿಸುತ್ತಿದೆ ಅಥವಾ ಹೆಚ್ಚಿನ ಪರೀಕ್ಷೆ ಬೇಕು ಎಂಬ ಸೂಚನೆ ಆಗಿರಬಹುದು."}),
    "platelets": (["platelet", "प्लेटलेट", "ಪ್ಲೇಟ್‌ಲೆಟ್", "ಪ್ಲೇಟ್ಲೆಟ್"], {
        "en": "Platelets are tiny blood cells that help your blood clot to stop bleeding.",
        "hi": "प्लेटलेट्स छोटी रक्त कोशिकाएँ हैं जो खून का थक्का बनाकर रक्तस्राव रोकने में मदद करती हैं।",
        "kn": "ಪ್ಲೇಟ್‌ಲೆಟ್‌ಗಳು ಸಣ್ಣ ರಕ್ತಕಣಗಳು; ಇವು ರಕ್ತ ಹೆಪ್ಪುಗಟ್ಟಿ ರಕ್ತಸ್ರಾವ ನಿಲ್ಲಲು ಸಹಾಯ ಮಾಡುತ್ತವೆ."}),
    "creatinine": (["creatinine", "kidney function", "क्रिएटिनिन", "ಕ್ರಿಯಾಟಿನಿನ್"], {
        "en": "Creatinine is a waste product filtered out by the kidneys. A blood creatinine test helps doctors see how well the kidneys are working.",
        "hi": "क्रिएटिनिन एक अपशिष्ट पदार्थ है जिसे गुर्दे छानते हैं। रक्त में क्रिएटिनिन की जाँच से डॉक्टर देखते हैं कि गुर्दे कितने ठीक से काम कर रहे हैं।",
        "kn": "ಕ್ರಿಯಾಟಿನಿನ್ ಮೂತ್ರಪಿಂಡಗಳು ಸೋಸಿ ಹೊರಹಾಕುವ ತ್ಯಾಜ್ಯ ಪದಾರ್ಥ. ರಕ್ತದ ಕ್ರಿಯಾಟಿನಿನ್ ಪರೀಕ್ಷೆಯಿಂದ ಮೂತ್ರಪಿಂಡಗಳು ಎಷ್ಟು ಚೆನ್ನಾಗಿ ಕೆಲಸ ಮಾಡುತ್ತಿವೆ ಎಂದು ವೈದ್ಯರು ತಿಳಿಯುತ್ತಾರೆ."}),
    "thyroid": (["thyroid", "tsh", "थायराइड", "थायरॉइड", "ಥೈರಾಯ್ಡ್"], {
        "en": "The thyroid is a gland in the neck that controls metabolism. TSH is a blood test that helps check whether the thyroid is underactive or overactive.",
        "hi": "थायराइड गले में स्थित एक ग्रंथि है जो चयापचय (मेटाबॉलिज़्म) को नियंत्रित करती है। TSH एक रक्त जाँच है जिससे पता चलता है कि थायराइड कम या ज़्यादा सक्रिय है या नहीं।",
        "kn": "ಥೈರಾಯ್ಡ್ ಕುತ್ತಿಗೆಯಲ್ಲಿರುವ ಗ್ರಂಥಿ; ಇದು ಚಯಾಪಚಯವನ್ನು ನಿಯಂತ್ರಿಸುತ್ತದೆ. TSH ಒಂದು ರಕ್ತ ಪರೀಕ್ಷೆ; ಥೈರಾಯ್ಡ್ ಕಡಿಮೆ ಅಥವಾ ಹೆಚ್ಚು ಕೆಲಸ ಮಾಡುತ್ತಿದೆಯೇ ಎಂದು ತಿಳಿಯಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ."}),
    "ecg": (["ecg", "ekg", "electrocardiogram", "ईसीजी", "ಇಸಿಜಿ"], {
        "en": "An ECG (electrocardiogram) records the electrical activity of the heart using small sensors on the chest. It helps detect rhythm problems and other heart conditions.",
        "hi": "ECG (इलेक्ट्रोकार्डियोग्राम) छाती पर लगे छोटे सेंसरों से हृदय की विद्युत गतिविधि रिकॉर्ड करता है। इससे धड़कन की लय की समस्याओं और हृदय की अन्य स्थितियों का पता चलता है।",
        "kn": "ECG (ಎಲೆಕ್ಟ್ರೋಕಾರ್ಡಿಯೋಗ್ರಾಂ) ಎದೆಯ ಮೇಲೆ ಇಟ್ಟ ಸಣ್ಣ ಸೆನ್ಸರ್‌ಗಳ ಮೂಲಕ ಹೃದಯದ ವಿದ್ಯುತ್ ಚಟುವಟಿಕೆಯನ್ನು ದಾಖಲಿಸುತ್ತದೆ. ಹೃದಯದ ಲಯದ ಸಮಸ್ಯೆಗಳನ್ನು ಪತ್ತೆ ಮಾಡಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ."}),
    "xray": (["x-ray", "xray", "x ray", "radiograph", "एक्स-रे", "एक्सरे", "ಎಕ್ಸ್-ರೇ", "ಎಕ್ಸ್ ರೇ"], {
        "en": "An X-ray is a quick imaging test that uses a small dose of radiation to take pictures of bones and some organs such as the lungs.",
        "hi": "एक्स-रे एक तेज़ इमेजिंग जाँच है जिसमें थोड़ी रेडिएशन से हड्डियों और फेफड़ों जैसे कुछ अंगों की तस्वीरें ली जाती हैं।",
        "kn": "ಎಕ್ಸ್-ರೇ ಒಂದು ತ್ವರಿತ ಇಮೇಜಿಂಗ್ ಪರೀಕ್ಷೆ; ಇದರಲ್ಲಿ ಸ್ವಲ್ಪ ವಿಕಿರಣ ಬಳಸಿ ಎಲುಬುಗಳು ಮತ್ತು ಶ್ವಾಸಕೋಶದಂತಹ ಕೆಲವು ಅಂಗಗಳ ಚಿತ್ರ ತೆಗೆಯುತ್ತಾರೆ."}),
    "mri": (["mri", "magnetic resonance", "एमआरआई", "ಎಂಆರ್‌ಐ"], {
        "en": "An MRI uses strong magnets and radio waves (no radiation) to make detailed pictures of soft tissues such as the brain, spine and joints.",
        "hi": "MRI मजबूत चुंबक और रेडियो तरंगों (बिना रेडिएशन) से मस्तिष्क, रीढ़ और जोड़ों जैसे कोमल ऊतकों की विस्तृत तस्वीरें बनाता है।",
        "kn": "MRI ಬಲವಾದ ಆಯಸ್ಕಾಂತ ಮತ್ತು ರೇಡಿಯೋ ತರಂಗಗಳನ್ನು (ವಿಕಿರಣವಿಲ್ಲದೆ) ಬಳಸಿ ಮೆದುಳು, ಬೆನ್ನುಹುರಿ ಮತ್ತು ಕೀಲುಗಳಂತಹ ಮೃದು ಅಂಗಾಂಶಗಳ ವಿವರವಾದ ಚಿತ್ರ ಮಾಡುತ್ತದೆ."}),
    "ct": (["ct scan", "cat scan", "computed tomography", "सीटी स्कैन", "ಸಿಟಿ ಸ್ಕ್ಯಾನ್"], {
        "en": "A CT scan combines many X-ray images from different angles to create detailed cross-section pictures of the inside of the body.",
        "hi": "सीटी स्कैन अलग-अलग कोणों से ली गई कई एक्स-रे तस्वीरों को जोड़कर शरीर के अंदर की विस्तृत अनुप्रस्थ काट वाली तस्वीरें बनाता है।",
        "kn": "ಸಿಟಿ ಸ್ಕ್ಯಾನ್ ವಿವಿಧ ಕೋನಗಳಿಂದ ತೆಗೆದ ಹಲವು ಎಕ್ಸ್-ರೇ ಚಿತ್ರಗಳನ್ನು ಸೇರಿಸಿ ದೇಹದ ಒಳಭಾಗದ ವಿವರವಾದ ಅಡ್ಡ-ಕೊಯ್ತದ ಚಿತ್ರಗಳನ್ನು ಮಾಡುತ್ತದೆ."}),
    "ultrasound": (["ultrasound", "sonography", "usg", "अल्ट्रासाउंड", "सोनोग्राफी", "ಅಲ್ಟ್ರಾಸೌಂಡ್", "ಸೋನೋಗ್ರಫಿ"], {
        "en": "An ultrasound uses sound waves to create live pictures of organs or a baby in the womb. It uses no radiation.",
        "hi": "अल्ट्रासाउंड ध्वनि तरंगों से अंगों या गर्भ में पल रहे शिशु की जीवंत तस्वीरें बनाता है। इसमें रेडिएशन नहीं होता।",
        "kn": "ಅಲ್ಟ್ರಾಸೌಂಡ್ ಧ್ವನಿ ತರಂಗಗಳನ್ನು ಬಳಸಿ ಅಂಗಗಳ ಅಥವಾ ಗರ್ಭದಲ್ಲಿರುವ ಮಗುವಿನ ಜೀವಂತ ಚಿತ್ರಗಳನ್ನು ಮಾಡುತ್ತದೆ. ಇದರಲ್ಲಿ ವಿಕಿರಣ ಇಲ್ಲ."}),
    "biopsy": (["biopsy", "बायोप्सी", "ಬಯಾಪ್ಸಿ"], {
        "en": "A biopsy is a procedure where a small sample of tissue is taken and examined under a microscope to find out what is causing a problem.",
        "hi": "बायोप्सी में ऊतक का एक छोटा नमूना लेकर माइक्रोस्कोप से जाँचा जाता है ताकि पता चले कि समस्या का कारण क्या है।",
        "kn": "ಬಯಾಪ್ಸಿ ಎಂದರೆ ಅಂಗಾಂಶದ ಸಣ್ಣ ಮಾದರಿ ತೆಗೆದು ಸೂಕ್ಷ್ಮದರ್ಶಕದಲ್ಲಿ ಪರೀಕ್ಷಿಸಿ ಸಮಸ್ಯೆಗೆ ಕಾರಣವೇನೆಂದು ತಿಳಿಯುವ ಪ್ರಕ್ರಿಯೆ."}),
    "benign": (["benign", "सौम्य", "ಸೌಮ್ಯ ಗಡ್ಡೆ", "ಬಿನೈನ್"], {
        "en": "Benign means not cancerous. A benign growth usually does not spread to other parts of the body, though it may still need follow-up.",
        "hi": "बेनाइन यानी कैंसर रहित। सौम्य गाँठ आमतौर पर शरीर के दूसरे हिस्सों में नहीं फैलती, हालाँकि फिर भी फॉलो-अप की ज़रूरत हो सकती है।",
        "kn": "ಬಿನೈನ್ ಎಂದರೆ ಕ್ಯಾನ್ಸರ್ ಅಲ್ಲದ್ದು. ಬಿನೈನ್ ಗಡ್ಡೆ ಸಾಮಾನ್ಯವಾಗಿ ದೇಹದ ಇತರ ಭಾಗಗಳಿಗೆ ಹರಡುವುದಿಲ್ಲ, ಆದರೂ ಮುಂದಿನ ತಪಾಸಣೆ ಬೇಕಾಗಬಹುದು."}),
    "malignant": (["malignant", "घातक", "ಮ್ಯಾಲಿಗ್ನೆಂಟ್", "ಮಾರಕ ಗಡ್ಡೆ"], {
        "en": "Malignant means cancerous: the cells can grow uncontrollably and may spread. Your doctor will explain what it means in your situation.",
        "hi": "मैलिग्नेंट यानी कैंसरयुक्त: कोशिकाएँ बेकाबू बढ़ सकती हैं और फैल सकती हैं। आपके डॉक्टर आपकी स्थिति में इसका मतलब समझाएँगे।",
        "kn": "ಮ್ಯಾಲಿಗ್ನೆಂಟ್ ಎಂದರೆ ಕ್ಯಾನ್ಸರ್ ಇರುವುದು: ಕೋಶಗಳು ನಿಯಂತ್ರಣವಿಲ್ಲದೆ ಬೆಳೆದು ಹರಡಬಹುದು. ನಿಮ್ಮ ಸ್ಥಿತಿಯಲ್ಲಿ ಇದರ ಅರ್ಥವನ್ನು ವೈದ್ಯರು ವಿವರಿಸುತ್ತಾರೆ."}),
    "antibiotic": (["antibiotic", "एंटीबायोटिक", "ಆ್ಯಂಟಿಬಯೋಟಿಕ್", "ಆಂಟಿಬಯೋಟಿಕ್"], {
        "en": "Antibiotics are medicines that kill or stop bacteria. They do not work against viruses such as colds or flu, and should be taken exactly as prescribed.",
        "hi": "एंटीबायोटिक वे दवाएँ हैं जो बैक्टीरिया को मारती या रोकती हैं। ये सर्दी-ज़ुकाम या फ्लू जैसे वायरस पर काम नहीं करतीं, और इन्हें ठीक वैसे ही लेना चाहिए जैसा डॉक्टर ने बताया हो।",
        "kn": "ಆ್ಯಂಟಿಬಯೋಟಿಕ್‌ಗಳು ಬ್ಯಾಕ್ಟೀರಿಯಾವನ್ನು ಕೊಲ್ಲುವ ಅಥವಾ ತಡೆಯುವ ಔಷಧಗಳು. ಶೀತ, ಜ್ವರದಂತಹ ವೈರಸ್‌ಗಳ ಮೇಲೆ ಇವು ಕೆಲಸ ಮಾಡುವುದಿಲ್ಲ; ವೈದ್ಯರು ಹೇಳಿದಂತೆಯೇ ತೆಗೆದುಕೊಳ್ಳಬೇಕು."}),
    "prescription": (["prescription", "rx", "dosage", "dose", "प्रिस्क्रिप्शन", "पर्ची", "ಪ್ರಿಸ್ಕ್ರಿಪ್ಷನ್", "ಚೀಟಿ"], {
        "en": "A prescription is a doctor's written instruction for a medicine: what to take, how much (dosage), how often and for how long. Always follow your own prescription and ask your pharmacist or doctor if unsure.",
        "hi": "प्रिस्क्रिप्शन दवा के बारे में डॉक्टर का लिखित निर्देश है: क्या लेना है, कितना (खुराक), कितनी बार और कितने दिन। हमेशा अपनी पर्ची के अनुसार दवा लें और संदेह हो तो फार्मासिस्ट या डॉक्टर से पूछें।",
        "kn": "ಪ್ರಿಸ್ಕ್ರಿಪ್ಷನ್ ಔಷಧದ ಬಗ್ಗೆ ವೈದ್ಯರ ಲಿಖಿತ ಸೂಚನೆ: ಏನು ತೆಗೆದುಕೊಳ್ಳಬೇಕು, ಎಷ್ಟು (ಡೋಸ್), ಎಷ್ಟು ಬಾರಿ ಮತ್ತು ಎಷ್ಟು ದಿನ. ಯಾವಾಗಲೂ ನಿಮ್ಮ ಚೀಟಿಯಂತೆ ತೆಗೆದುಕೊಳ್ಳಿ; ಸಂದೇಹವಿದ್ದರೆ ಫಾರ್ಮಸಿಸ್ಟ್ ಅಥವಾ ವೈದ್ಯರನ್ನು ಕೇಳಿ."}),
    "bmi": (["bmi", "body mass index", "बीएमआई", "ಬಿಎಂಐ"], {
        "en": "BMI (body mass index) is a number worked out from your weight and height. It is a rough screening tool for underweight, healthy weight or overweight, not a full measure of health.",
        "hi": "BMI (बॉडी मास इंडेक्स) आपके वज़न और ऊँचाई से निकाली गई संख्या है। यह कम वज़न, सामान्य वज़न या अधिक वज़न की मोटी जाँच है, स्वास्थ्य का पूरा माप नहीं।",
        "kn": "BMI (ಬಾಡಿ ಮಾಸ್ ಇಂಡೆಕ್ಸ್) ನಿಮ್ಮ ತೂಕ ಮತ್ತು ಎತ್ತರದಿಂದ ಲೆಕ್ಕ ಹಾಕುವ ಸಂಖ್ಯೆ. ಇದು ಕಡಿಮೆ ತೂಕ, ಸರಿಯಾದ ತೂಕ ಅಥವಾ ಹೆಚ್ಚು ತೂಕದ ಒಂದು ಸ್ಥೂಲ ಪರೀಕ್ಷೆ, ಆರೋಗ್ಯದ ಸಂಪೂರ್ಣ ಅಳತೆ ಅಲ್ಲ."}),
    "allergy": (["allergy", "allergic", "एलर्जी", "ಅಲರ್ಜಿ"], {
        "en": "An allergy is when the immune system overreacts to something harmless, such as pollen, dust, food or a medicine, causing symptoms like itching, rash or sneezing.",
        "hi": "एलर्जी तब होती है जब प्रतिरक्षा तंत्र किसी हानिरहित चीज़ (जैसे पराग, धूल, भोजन या दवा) पर अत्यधिक प्रतिक्रिया करता है, जिससे खुजली, चकत्ते या छींक जैसे लक्षण होते हैं।",
        "kn": "ಅಲರ್ಜಿ ಎಂದರೆ ಪರಾಗ, ಧೂಳು, ಆಹಾರ ಅಥವಾ ಔಷಧದಂತಹ ಹಾನಿಕಾರಕವಲ್ಲದ ವಸ್ತುವಿಗೆ ರೋಗನಿರೋಧಕ ವ್ಯವಸ್ಥೆ ಅತಿಯಾಗಿ ಪ್ರತಿಕ್ರಿಯಿಸುವುದು; ಇದರಿಂದ ಕಜ್ಜಿ, ದದ್ದು ಅಥವಾ ಸೀನು ಬರುತ್ತದೆ."}),
    "inflammation": (["inflammation", "inflamed", "सूजन", "ಉರಿಯೂತ"], {
        "en": "Inflammation is the body's response to injury or infection, often causing redness, swelling, warmth or pain.",
        "hi": "सूजन चोट या संक्रमण पर शरीर की प्रतिक्रिया है, जिसमें अक्सर लालिमा, सूजन, गर्मी या दर्द होता है।",
        "kn": "ಉರಿಯೂತ ಎಂದರೆ ಗಾಯ ಅಥವಾ ಸೋಂಕಿಗೆ ದೇಹದ ಪ್ರತಿಕ್ರಿಯೆ; ಇದರಿಂದ ಕೆಂಪಾಗುವುದು, ಬಾವು, ಬಿಸಿ ಅಥವಾ ನೋವು ಉಂಟಾಗುತ್ತದೆ."}),
    "vitamin d": (["vitamin d", "विटामिन डी", "ವಿಟಮಿನ್ ಡಿ"], {
        "en": "Vitamin D helps your body absorb calcium for healthy bones. Your skin makes it in sunlight; a blood test shows whether your level is low.",
        "hi": "विटामिन डी शरीर को कैल्शियम सोखने में मदद करता है जिससे हड्डियाँ मज़बूत रहती हैं। त्वचा धूप में इसे बनाती है; रक्त जाँच से पता चलता है कि स्तर कम है या नहीं।",
        "kn": "ವಿಟಮಿನ್ ಡಿ ಆರೋಗ್ಯಕರ ಎಲುಬುಗಳಿಗಾಗಿ ದೇಹ ಕ್ಯಾಲ್ಸಿಯಂ ಹೀರಿಕೊಳ್ಳಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ. ಚರ್ಮ ಬಿಸಿಲಿನಲ್ಲಿ ಇದನ್ನು ತಯಾರಿಸುತ್ತದೆ; ರಕ್ತ ಪರೀಕ್ಷೆಯಿಂದ ಮಟ್ಟ ಕಡಿಮೆ ಇದೆಯೇ ಎಂದು ತಿಳಿಯಬಹುದು."}),
    "urinalysis": (["urinalysis", "urine test", "urine routine", "मूत्र जाँच", "यूरिन टेस्ट", "ಮೂತ್ರ ಪರೀಕ್ಷೆ"], {
        "en": "A urinalysis tests a urine sample for signs of infection, kidney problems, diabetes and other conditions.",
        "hi": "यूरिनालिसिस में मूत्र के नमूने की जाँच करके संक्रमण, गुर्दे की समस्या, डायबिटीज़ और अन्य स्थितियों के संकेत देखे जाते हैं।",
        "kn": "ಮೂತ್ರ ಪರೀಕ್ಷೆಯಲ್ಲಿ ಮೂತ್ರದ ಮಾದರಿಯನ್ನು ಪರೀಕ್ಷಿಸಿ ಸೋಂಕು, ಮೂತ್ರಪಿಂಡ ಸಮಸ್ಯೆ, ಮಧುಮೇಹ ಮತ್ತು ಇತರ ಸ್ಥಿತಿಗಳ ಸೂಚನೆಗಳನ್ನು ನೋಡುತ್ತಾರೆ."}),
}

# application guidance: intent -> (keywords, {lang: answer})
FAQ = {
    "appointment": (["appointment", "book", "doctor search", "find doctor", "अपॉइंटमेंट", "बुक", "डॉक्टर खोज", "ಅಪಾಯಿಂಟ್‌ಮೆಂಟ್", "ಬುಕ್", "ವೈದ್ಯರನ್ನು ಹುಡುಕ"], {
        "en": "To book: open 'Find doctors', search by name, doctor ID or specialty, choose a doctor, pick a date and an available time slot, add a reason and confirm. Track or cancel it under 'My appointments'.",
        "hi": "बुक करने के लिए: 'Find doctors' खोलें, नाम, डॉक्टर ID या विशेषज्ञता से खोजें, डॉक्टर चुनें, तारीख और उपलब्ध समय चुनें, कारण लिखें और पुष्टि करें। 'My appointments' में इसे ट्रैक या रद्द करें।",
        "kn": "ಬುಕ್ ಮಾಡಲು: 'Find doctors' ತೆರೆಯಿರಿ, ಹೆಸರು, ವೈದ್ಯರ ID ಅಥವಾ ವಿಶೇಷತೆಯಿಂದ ಹುಡುಕಿ, ವೈದ್ಯರನ್ನು ಆಯ್ಕೆಮಾಡಿ, ದಿನಾಂಕ ಮತ್ತು ಲಭ್ಯವಿರುವ ಸಮಯ ಆರಿಸಿ, ಕಾರಣ ಬರೆದು ದೃಢೀಕರಿಸಿ. 'My appointments' ನಲ್ಲಿ ಟ್ರ್ಯಾಕ್ ಅಥವಾ ರದ್ದು ಮಾಡಿ."}),
    "upload": (["upload", "vault", "my documents", "report file", "अपलोड", "दस्तावेज़", "ಅಪ್‌ಲೋಡ್", "ದಾಖಲೆ"], {
        "en": "Go to 'Medical vault' and choose 'Upload'. Pick a category, add a title and select a PDF, JPG, PNG or TXT file (max 10 MB). It is encrypted before it is stored and a SHA-256 fingerprint is saved to detect any later change.",
        "hi": "'Medical vault' में जाकर 'Upload' चुनें। श्रेणी चुनें, शीर्षक लिखें और PDF, JPG, PNG या TXT फ़ाइल (अधिकतम 10 MB) चुनें। स्टोर करने से पहले इसे एन्क्रिप्ट किया जाता है और बाद के किसी बदलाव का पता लगाने के लिए SHA-256 फ़िंगरप्रिंट सहेजा जाता है।",
        "kn": "'Medical vault' ಗೆ ಹೋಗಿ 'Upload' ಆಯ್ಕೆಮಾಡಿ. ವರ್ಗ ಆರಿಸಿ, ಶೀರ್ಷಿಕೆ ಬರೆದು PDF, JPG, PNG ಅಥವಾ TXT ಫೈಲ್ (ಗರಿಷ್ಠ 10 MB) ಆಯ್ಕೆಮಾಡಿ. ಸಂಗ್ರಹಿಸುವ ಮೊದಲು ಅದನ್ನು ಎನ್‌ಕ್ರಿಪ್ಟ್ ಮಾಡಲಾಗುತ್ತದೆ ಮತ್ತು ನಂತರದ ಬದಲಾವಣೆ ಪತ್ತೆಹಚ್ಚಲು SHA-256 ಫಿಂಗರ್‌ಪ್ರಿಂಟ್ ಉಳಿಸಲಾಗುತ್ತದೆ."}),
    "consent": (["consent", "permission", "approve", "request", "share", "allow", "सहमति", "अनुमति", "मंज़ूर", "ಒಪ್ಪಿಗೆ", "ಅನುಮತಿ"], {
        "en": "Doctors and hospital staff cannot see your records unless you allow it. Open 'Consent requests' to see who asked, why and for how long. You choose exactly which documents to share and for how many hours, or you can reject. You can revoke an approval at any time.",
        "hi": "डॉक्टर और अस्पताल कर्मचारी आपकी अनुमति के बिना आपके रिकॉर्ड नहीं देख सकते। 'Consent requests' में देखें कि किसने, क्यों और कितने समय के लिए माँगा है। आप तय करते हैं कि कौन-से दस्तावेज़ और कितने घंटे साझा करने हैं, या अस्वीकार कर सकते हैं। आप कभी भी अनुमति वापस ले सकते हैं।",
        "kn": "ನಿಮ್ಮ ಅನುಮತಿ ಇಲ್ಲದೆ ವೈದ್ಯರು ಮತ್ತು ಆಸ್ಪತ್ರೆ ಸಿಬ್ಬಂದಿ ನಿಮ್ಮ ದಾಖಲೆಗಳನ್ನು ನೋಡಲಾರರು. 'Consent requests' ನಲ್ಲಿ ಯಾರು, ಏಕೆ ಮತ್ತು ಎಷ್ಟು ಸಮಯಕ್ಕೆ ಕೇಳಿದ್ದಾರೆ ಎಂದು ನೋಡಿ. ಯಾವ ದಾಖಲೆಗಳು ಮತ್ತು ಎಷ್ಟು ಗಂಟೆ ಹಂಚಬೇಕು ಎಂದು ನೀವೇ ಆರಿಸಬಹುದು ಅಥವಾ ತಿರಸ್ಕರಿಸಬಹುದು. ಯಾವಾಗ ಬೇಕಾದರೂ ಅನುಮತಿ ಹಿಂಪಡೆಯಬಹುದು."}),
    "revoke": (["revoke", "stop sharing", "withdraw", "cancel access", "वापस", "रद्द करें", "ಹಿಂಪಡೆ", "ರದ್ದು"], {
        "en": "Open 'Consent requests', find the approved item and press 'Revoke'. Access stops immediately; the doctor can no longer open those documents.",
        "hi": "'Consent requests' खोलें, स्वीकृत आइटम ढूँढें और 'Revoke' दबाएँ। पहुँच तुरंत बंद हो जाती है; डॉक्टर उन दस्तावेज़ों को नहीं खोल पाएगा।",
        "kn": "'Consent requests' ತೆರೆಯಿರಿ, ಅನುಮೋದಿತ ಐಟಂ ಹುಡುಕಿ 'Revoke' ಒತ್ತಿ. ಪ್ರವೇಶ ತಕ್ಷಣ ನಿಲ್ಲುತ್ತದೆ; ವೈದ್ಯರು ಆ ದಾಖಲೆಗಳನ್ನು ತೆರೆಯಲು ಆಗುವುದಿಲ್ಲ."}),
    "integrity": (["integrity", "sha", "tamper", "modified", "hash", "encrypt", "सुरक्षित", "एन्क्रिप्ट", "ಎನ್‌ಕ್ರಿಪ್ಟ್", "ಸುರಕ್ಷ"], {
        "en": "Every file is encrypted at rest. When you upload, MedShield records its SHA-256 fingerprint. Press 'Verify integrity' on a document to recompute it - if the file was changed in any way, the check fails and an alert is raised.",
        "hi": "हर फ़ाइल स्टोरेज में एन्क्रिप्टेड रहती है। अपलोड करते समय MedShield उसका SHA-256 फ़िंगरप्रिंट दर्ज करता है। दस्तावेज़ पर 'Verify integrity' दबाने से यह दोबारा निकाला जाता है - अगर फ़ाइल में कोई भी बदलाव हुआ तो जाँच विफल होगी और अलर्ट बनेगा।",
        "kn": "ಪ್ರತಿ ಫೈಲ್ ಸಂಗ್ರಹದಲ್ಲಿ ಎನ್‌ಕ್ರಿಪ್ಟ್ ಆಗಿರುತ್ತದೆ. ಅಪ್‌ಲೋಡ್ ಮಾಡುವಾಗ MedShield ಅದರ SHA-256 ಫಿಂಗರ್‌ಪ್ರಿಂಟ್ ದಾಖಲಿಸುತ್ತದೆ. ದಾಖಲೆಯ ಮೇಲೆ 'Verify integrity' ಒತ್ತಿದರೆ ಅದನ್ನು ಮತ್ತೆ ಲೆಕ್ಕ ಹಾಕುತ್ತದೆ - ಫೈಲ್‌ನಲ್ಲಿ ಯಾವುದೇ ಬದಲಾವಣೆ ಆಗಿದ್ದರೆ ಪರಿಶೀಲನೆ ವಿಫಲವಾಗಿ ಎಚ್ಚರಿಕೆ ಬರುತ್ತದೆ."}),
    "verification": (["verify doctor", "verification", "pending", "licence", "license", "approval", "सत्यापन", "लंबित", "ಪರಿಶೀಲನೆ", "ಬಾಕಿ"], {
        "en": "Doctors and hospital staff must be verified by an administrator before they can use their portal. After you register, your account shows 'pending' until the admin checks your name and licence/registration ID.",
        "hi": "डॉक्टर और अस्पताल कर्मचारियों को पोर्टल इस्तेमाल करने से पहले प्रशासक द्वारा सत्यापित होना ज़रूरी है। पंजीकरण के बाद आपका खाता तब तक 'pending' रहता है जब तक प्रशासक आपका नाम और लाइसेंस/पंजीकरण ID जाँच नहीं लेता।",
        "kn": "ವೈದ್ಯರು ಮತ್ತು ಆಸ್ಪತ್ರೆ ಸಿಬ್ಬಂದಿ ತಮ್ಮ ಪೋರ್ಟಲ್ ಬಳಸುವ ಮೊದಲು ನಿರ್ವಾಹಕರಿಂದ ಪರಿಶೀಲನೆಗೊಳ್ಳಬೇಕು. ನೋಂದಣಿಯ ನಂತರ ನಿರ್ವಾಹಕರು ನಿಮ್ಮ ಹೆಸರು ಮತ್ತು ಪರವಾನಗಿ/ನೋಂದಣಿ ID ಪರಿಶೀಲಿಸುವವರೆಗೆ ನಿಮ್ಮ ಖಾತೆ 'pending' ಎಂದು ತೋರಿಸುತ್ತದೆ."}),
    "access_request": (["request access", "patient id", "access request", "रिकॉर्ड का अनुरोध", "ಪ್ರವೇಶ ಕೋರಿಕೆ"], {
        "en": "Doctors: open 'Request records', enter the patient's MedShield ID and full name, the kinds of records you need, the purpose and the duration. The patient then decides. Approved records appear under 'Shared with me' until they expire or are revoked.",
        "hi": "डॉक्टर: 'Request records' खोलें, मरीज़ की MedShield ID और पूरा नाम, ज़रूरी रिकॉर्ड का प्रकार, उद्देश्य और अवधि भरें। फिर मरीज़ निर्णय लेता है। स्वीकृत रिकॉर्ड समाप्त होने या वापस लिए जाने तक 'Shared with me' में दिखते हैं।",
        "kn": "ವೈದ್ಯರು: 'Request records' ತೆರೆಯಿರಿ, ರೋಗಿಯ MedShield ID ಮತ್ತು ಪೂರ್ಣ ಹೆಸರು, ಬೇಕಾದ ದಾಖಲೆ ಪ್ರಕಾರ, ಉದ್ದೇಶ ಮತ್ತು ಅವಧಿ ನಮೂದಿಸಿ. ನಂತರ ರೋಗಿ ನಿರ್ಧರಿಸುತ್ತಾರೆ. ಅನುಮೋದಿತ ದಾಖಲೆಗಳು ಅವಧಿ ಮುಗಿಯುವವರೆಗೆ ಅಥವಾ ಹಿಂಪಡೆಯುವವರೆಗೆ 'Shared with me' ನಲ್ಲಿ ಕಾಣಿಸುತ್ತವೆ."}),
    "staff_upload": (["submit report", "lab report", "laboratory", "hospital staff", "रिपोर्ट जमा", "ಪ್ರಯೋಗಾಲಯ", "ವರದಿ ಸಲ್ಲಿ"], {
        "en": "Hospital/lab staff: open 'Submit report', enter the patient's ID and full name, the report title and category. Once the patient approves, upload the file from 'My requests'. Each approval allows one upload within its time window.",
        "hi": "अस्पताल/लैब कर्मचारी: 'Submit report' खोलें, मरीज़ की ID और पूरा नाम, रिपोर्ट का शीर्षक और श्रेणी भरें। मरीज़ के स्वीकृत करने पर 'My requests' से फ़ाइल अपलोड करें। हर स्वीकृति समय सीमा में एक अपलोड की अनुमति देती है।",
        "kn": "ಆಸ್ಪತ್ರೆ/ಲ್ಯಾಬ್ ಸಿಬ್ಬಂದಿ: 'Submit report' ತೆರೆಯಿರಿ, ರೋಗಿಯ ID ಮತ್ತು ಪೂರ್ಣ ಹೆಸರು, ವರದಿಯ ಶೀರ್ಷಿಕೆ ಮತ್ತು ವರ್ಗ ನಮೂದಿಸಿ. ರೋಗಿ ಒಪ್ಪಿದ ನಂತರ 'My requests' ನಿಂದ ಫೈಲ್ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ. ಪ್ರತಿ ಅನುಮೋದನೆ ಸಮಯದ ಮಿತಿಯೊಳಗೆ ಒಂದು ಅಪ್‌ಲೋಡ್‌ಗೆ ಅವಕಾಶ ನೀಡುತ್ತದೆ."}),
    "alerts": (["alert", "anomaly", "suspicious", "audit", "log", "security", "अलर्ट", "संदिग्ध", "ಎಚ್ಚರಿಕೆ", "ಸಂಶಯಾಸ್ಪದ"], {
        "en": "Administrators: 'Security alerts' lists unusual access patterns flagged by the AI model, with the reasons. An alert is only a prompt for review - it does not prove misuse and it never blocks anyone by itself. 'Audit log' shows every important action in a tamper-evident chain.",
        "hi": "प्रशासक: 'Security alerts' में AI मॉडल द्वारा चिह्नित असामान्य एक्सेस पैटर्न कारणों सहित दिखते हैं। अलर्ट सिर्फ समीक्षा का संकेत है - यह दुरुपयोग साबित नहीं करता और अपने-आप किसी को रोकता नहीं। 'Audit log' में हर महत्वपूर्ण कार्य छेड़छाड़-प्रमाणित श्रृंखला में दिखता है।",
        "kn": "ನಿರ್ವಾಹಕರು: 'Security alerts' ನಲ್ಲಿ AI ಮಾದರಿ ಗುರುತಿಸಿದ ಅಸಾಮಾನ್ಯ ಪ್ರವೇಶ ವಿನ್ಯಾಸಗಳು ಕಾರಣಗಳೊಂದಿಗೆ ಕಾಣುತ್ತವೆ. ಎಚ್ಚರಿಕೆ ಕೇವಲ ಪರಿಶೀಲನೆಗೆ ಸೂಚನೆ - ಅದು ದುರ್ಬಳಕೆಯನ್ನು ಸಾಬೀತು ಮಾಡುವುದಿಲ್ಲ, ತಾನಾಗಿ ಯಾರನ್ನೂ ತಡೆಯುವುದಿಲ್ಲ. 'Audit log' ನಲ್ಲಿ ಪ್ರತಿ ಮುಖ್ಯ ಕ್ರಿಯೆ ತಿದ್ದಲಾಗದ ಸರಪಳಿಯಲ್ಲಿ ಕಾಣುತ್ತದೆ."}),
    "password": (["password", "login", "locked", "forgot", "पासवर्ड", "लॉगिन", "ಪಾಸ್‌ವರ್ಡ್", "ಲಾಗಿನ್"], {
        "en": "Use the login page for your own role (patient, doctor, hospital staff or administrator) - each portal only accepts its own accounts. Passwords need 10+ characters with letters and digits. After 5 wrong attempts the account is locked for 15 minutes.",
        "hi": "अपनी भूमिका (मरीज़, डॉक्टर, अस्पताल कर्मचारी या प्रशासक) का लॉगिन पेज इस्तेमाल करें - हर पोर्टल केवल अपने खाते स्वीकार करता है। पासवर्ड कम से कम 10 अक्षरों का और अक्षर व अंक वाला होना चाहिए। 5 गलत प्रयासों के बाद खाता 15 मिनट के लिए लॉक हो जाता है।",
        "kn": "ನಿಮ್ಮ ಪಾತ್ರದ (ರೋಗಿ, ವೈದ್ಯ, ಆಸ್ಪತ್ರೆ ಸಿಬ್ಬಂದಿ ಅಥವಾ ನಿರ್ವಾಹಕ) ಲಾಗಿನ್ ಪುಟ ಬಳಸಿ - ಪ್ರತಿ ಪೋರ್ಟಲ್ ತನ್ನದೇ ಖಾತೆಗಳನ್ನು ಮಾತ್ರ ಸ್ವೀಕರಿಸುತ್ತದೆ. ಪಾಸ್‌ವರ್ಡ್ ಕನಿಷ್ಠ 10 ಅಕ್ಷರ, ಅಕ್ಷರ ಮತ್ತು ಅಂಕೆಗಳಿರಬೇಕು. 5 ತಪ್ಪು ಪ್ರಯತ್ನಗಳ ನಂತರ ಖಾತೆ 15 ನಿಮಿಷ ಲಾಕ್ ಆಗುತ್ತದೆ."}),
}

GREETING = {
    "en": "Hello! I can explain medical terms (for example HbA1c, ECG, anaemia) and help you use MedShield. What would you like to know?",
    "hi": "नमस्ते! मैं चिकित्सा शब्द (जैसे HbA1c, ECG, एनीमिया) समझा सकता हूँ और MedShield इस्तेमाल करने में मदद कर सकता हूँ। आप क्या जानना चाहेंगे?",
    "kn": "ನಮಸ್ಕಾರ! ನಾನು ವೈದ್ಯಕೀಯ ಪದಗಳನ್ನು (ಉದಾ: HbA1c, ECG, ರಕ್ತಹೀನತೆ) ವಿವರಿಸಬಹುದು ಮತ್ತು MedShield ಬಳಸಲು ಸಹಾಯ ಮಾಡಬಹುದು. ನಿಮಗೇನು ತಿಳಿಯಬೇಕು?",
}
FALLBACK = {
    "en": "I did not find that. Try a medical term (like 'cholesterol' or 'MRI') or ask how to book an appointment, upload a document, approve or revoke consent, or check document integrity.",
    "hi": "यह मुझे नहीं मिला। कोई चिकित्सा शब्द (जैसे 'कोलेस्ट्रॉल' या 'MRI') आज़माएँ, या पूछें कि अपॉइंटमेंट कैसे बुक करें, दस्तावेज़ कैसे अपलोड करें, सहमति कैसे दें/वापस लें, या दस्तावेज़ की अखंडता कैसे जाँचें।",
    "kn": "ಅದು ನನಗೆ ಸಿಗಲಿಲ್ಲ. ವೈದ್ಯಕೀಯ ಪದ ('ಕೊಲೆಸ್ಟ್ರಾಲ್' ಅಥವಾ 'MRI' ನಂತಹ) ಪ್ರಯತ್ನಿಸಿ, ಅಥವಾ ಅಪಾಯಿಂಟ್‌ಮೆಂಟ್ ಬುಕ್ ಮಾಡುವುದು, ದಾಖಲೆ ಅಪ್‌ಲೋಡ್, ಒಪ್ಪಿಗೆ ನೀಡುವುದು/ಹಿಂಪಡೆಯುವುದು ಅಥವಾ ದಾಖಲೆಯ ಸಮಗ್ರತೆ ಪರಿಶೀಲನೆ ಬಗ್ಗೆ ಕೇಳಿ.",
}
SUGGESTIONS = {
    "en": ["What is HbA1c?", "How do I book an appointment?", "How does consent work?", "What does an ECG do?"],
    "hi": ["HbA1c क्या है?", "अपॉइंटमेंट कैसे बुक करूँ?", "सहमति कैसे काम करती है?", "ECG क्या करता है?"],
    "kn": ["HbA1c ಎಂದರೇನು?", "ಅಪಾಯಿಂಟ್‌ಮೆಂಟ್ ಹೇಗೆ ಬುಕ್ ಮಾಡಲಿ?", "ಒಪ್ಪಿಗೆ ಹೇಗೆ ಕೆಲಸ ಮಾಡುತ್ತದೆ?", "ECG ಏನು ಮಾಡುತ್ತದೆ?"],
}

# questions seeking personal medical advice -> disclaimer instead of an answer
_ADVICE = re.compile(
    r"(should i (take|stop|use)|how much (should|do) i take|can i take|what (medicine|tablet|drug)|diagnos|am i (sick|dying)|"
    r"chest pain|can't breathe|cannot breathe|overdose|suicid|"
    r"क्या मुझे .*(लेना|दवा)|कितनी खुराक|सीने में दर्द|"
    r"ನಾನು .*(ತೆಗೆದುಕೊಳ್ಳ)|ಎದೆ ನೋವು|ಎಷ್ಟು ಡೋಸ್)", re.I)

_NORMAL = re.compile(r"[\s\-_]+")


def _hit(text: str, kw: str) -> bool:
    kw = kw.lower()
    if re.fullmatch(r"[a-z0-9\- ]+", kw) and len(kw) <= 4:
        return re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", text) is not None
    return kw in text


def find_terms(text: str) -> list[str]:
    t = text.lower()
    return [k for k, (kws, _) in GLOSSARY.items() if any(_hit(t, kw) for kw in kws)]


def explain_terms(text: str, lang: str) -> list[dict]:
    lang = lang if lang in LANGS else "en"
    return [{"term": k, "explanation": GLOSSARY[k][1][lang]} for k in find_terms(text)]


def reply(message: str, lang: str) -> dict:
    lang = lang if lang in LANGS else "en"
    msg = (message or "").strip()
    if not msg:
        return {"reply": GREETING[lang], "suggestions": SUGGESTIONS[lang], "lang": lang}
    low = msg.lower()
    if re.fullmatch(r"(hi|hello|hey|namaste|namaskara|नमस्ते|ನಮಸ್ಕಾರ)[!. ]*", low):
        return {"reply": GREETING[lang], "suggestions": SUGGESTIONS[lang], "lang": lang}
    if _ADVICE.search(low):
        return {"reply": DISCLAIMER[lang], "suggestions": SUGGESTIONS[lang], "lang": lang, "disclaimer": True}
    terms = find_terms(low)
    best, best_n = None, 0
    for k, (kws, _) in FAQ.items():
        n = sum(1 for kw in kws if _hit(low, kw))
        if n > best_n:
            best, best_n = k, n
    parts = []
    if terms:
        parts += [GLOSSARY[k][1][lang] for k in terms[:3]]
    if best and (not terms or best_n >= 2):
        parts.append(FAQ[best][1][lang])
    if not parts:
        return {"reply": FALLBACK[lang], "suggestions": SUGGESTIONS[lang], "lang": lang}
    out = "\n\n".join(parts)
    if terms:
        out += "\n\n" + {"en": "(General information only - ask your doctor about your own results.)",
                         "hi": "(केवल सामान्य जानकारी - अपने परिणामों के बारे में डॉक्टर से पूछें।)",
                         "kn": "(ಇದು ಸಾಮಾನ್ಯ ಮಾಹಿತಿ ಮಾತ್ರ - ನಿಮ್ಮ ಫಲಿತಾಂಶಗಳ ಬಗ್ಗೆ ವೈದ್ಯರನ್ನು ಕೇಳಿ.)"}[lang]
    return {"reply": out, "suggestions": SUGGESTIONS[lang], "lang": lang}
