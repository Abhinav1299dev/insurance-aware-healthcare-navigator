import { createContext, useCallback, useContext, useEffect, useState } from 'react'

// Interface language for patients and families: English, Hindi or Marathi.
// The English text is the key, so any string without a translation falls back to English.
// Policy clauses, hospital names and computed figures are never translated: they are shown exactly as sourced.
export const LANGS = [['en', 'English'], ['hi', 'हिन्दी'], ['mr', 'मराठी']]

const HI = {
  // navigation and shell
  'Dashboard': 'डैशबोर्ड', 'Home': 'होम', 'Find care': 'इलाज खोजें', 'My policies': 'मेरी पॉलिसी', 'My claims': 'मेरे क्लेम',
  'History': 'इतिहास', 'Hospitals': 'अस्पताल', 'Insurance desk': 'बीमा डेस्क', 'Tariffs and packages': 'टैरिफ और पैकेज',
  'Operations': 'संचालन', 'Hospital analytics': 'अस्पताल विश्लेषण', 'Claims queue': 'क्लेम कतार', 'Network hospitals': 'नेटवर्क अस्पताल',
  'All claims': 'सभी क्लेम', 'Patient tools': 'मरीज़ के टूल', 'Policies': 'पॉलिसी', 'Admin console': 'एडमिन कंसोल',
  'Patient': 'मरीज़', 'Hospital desk': 'अस्पताल डेस्क', 'Claims officer': 'क्लेम अधिकारी', 'Administrator': 'प्रशासक',
  'Sign out': 'साइन आउट', 'Language': 'भाषा', 'Sign in': 'साइन इन',
  // notifications
  'Notifications': 'सूचनाएँ', 'Mark all read': 'सब पढ़ा हुआ', 'No notifications yet': 'अभी कोई सूचना नहीं',
  'Updates on your claims appear here.': 'आपके क्लेम की जानकारी यहाँ दिखेगी।',
  // patient dashboard
  'Good to see you': 'आपका स्वागत है', 'Plan a treatment with your insurance cover in view.': 'अपने बीमा कवर को ध्यान में रखकर इलाज की योजना बनाएँ।',
  'Find a hospital': 'अस्पताल खोजें', 'Policies on file': 'दर्ज पॉलिसी', 'Sum insured': 'बीमा राशि', 'Searches': 'खोजें',
  'Last estimate (top pick)': 'पिछला अनुमान (सबसे अच्छा)', 'Recent searches': 'हाल की खोजें', 'View all': 'सभी देखें',
  'Treatment': 'इलाज', 'Admission': 'भर्ती', 'Top hospital': 'सबसे अच्छा अस्पताल', 'You pay': 'आप देंगे',
  'Your cover at a glance': 'आपका कवर एक नज़र में', 'Details': 'विवरण', 'Room rent limit': 'कमरा किराया सीमा',
  'Co-payment': 'सह-भुगतान', 'Deductible': 'कटौती', 'Pre-existing disease wait': 'पुरानी बीमारी की प्रतीक्षा',
  'Cover started': 'कवर शुरू', 'My cashless claims': 'मेरे कैशलेस क्लेम', 'When is each treatment covered?': 'कौन-सा इलाज कब से कवर है?',
  'Policy details': 'पॉलिसी विवरण', 'None': 'कोई नहीं', 'months': 'महीने',
  'What you can do here': 'आप यहाँ क्या कर सकते हैं',
  // e-health card
  'E-health card': 'ई-हेल्थ कार्ड', 'Show this at the hospital insurance desk': 'इसे अस्पताल के बीमा डेस्क पर दिखाएँ',
  'Card number': 'कार्ड नंबर', 'Member': 'सदस्य', 'Plan': 'प्लान', 'Room limit / day': 'कमरा सीमा / दिन',
  'Valid from': 'मान्य तिथि से', 'Scan to verify': 'जाँचने के लिए स्कैन करें', 'Print card': 'कार्ड प्रिंट करें',
  'Treatments covered now': 'अभी कवर इलाज', 'Still in waiting period': 'प्रतीक्षा अवधि में',
  'No room limit': 'कोई कमरा सीमा नहीं', 'Verified': 'सत्यापित', 'Genuine card': 'असली कार्ड',
  // claims
  'Intimated': 'सूचना दी गई', 'Pre-auth sent': 'प्री-ऑथ भेजा गया', 'Pre-authorisation sent': 'प्री-ऑथराइज़ेशन भेजा गया',
  'Query raised': 'प्रश्न पूछा गया', 'Pre-auth submitted': 'प्री-ऑथ भेजा गया', 'Pre-auth approved': 'प्री-ऑथ मंज़ूर', 'Approved': 'मंज़ूर', 'Rejected': 'अस्वीकृत', 'Final bill submitted': 'अंतिम बिल जमा',
  'Final bill': 'अंतिम बिल', 'Settled': 'भुगतान हो गया', 'Cancelled': 'रद्द', 'Insurer': 'बीमा कंपनी',
  'Documents': 'दस्तावेज़', 'Upload': 'अपलोड', 'Uploaded files': 'अपलोड की गई फ़ाइलें',
  'PDF, JPG or PNG, up to 10 MB': 'PDF, JPG या PNG, 10 MB तक',
  // role card
  'Plan treatment with your cover in view': 'अपने कवर के साथ इलाज की योजना',
  'Upload your policy and see what it really covers': 'अपनी पॉलिसी अपलोड करें और देखें कि असल में क्या कवर है',
  'Find hospitals ranked by what you will pay': 'आपके खर्च के हिसाब से अस्पतालों की रैंकिंग',
  'See why each hospital ranks where it does, with policy clauses': 'हर अस्पताल की रैंक का कारण, पॉलिसी क्लॉज़ के साथ',
  'Start a cashless claim and track it live': 'कैशलेस क्लेम शुरू करें और लाइव ट्रैक करें',
  'Print an admission plan with a document checklist': 'दस्तावेज़ सूची के साथ भर्ती योजना प्रिंट करें',
  // landing
  'Know what you will pay': 'जानिए आप कितना देंगे', 'before': 'पहले', 'you are admitted.': 'भर्ती होने से।',
  'Start planning': 'योजना शुरू करें', 'How it works': 'यह कैसे काम करता है', 'Create free account': 'मुफ़्त खाता बनाएँ',
  'Explainable AI for health insurance': 'स्वास्थ्य बीमा के लिए समझाने योग्य AI',
}

const MR = {
  'Dashboard': 'डॅशबोर्ड', 'Home': 'मुख्यपृष्ठ', 'Find care': 'उपचार शोधा', 'My policies': 'माझ्या पॉलिसी', 'My claims': 'माझे क्लेम',
  'History': 'इतिहास', 'Hospitals': 'रुग्णालये', 'Insurance desk': 'विमा डेस्क', 'Tariffs and packages': 'दर आणि पॅकेज',
  'Operations': 'कामकाज', 'Hospital analytics': 'रुग्णालय विश्लेषण', 'Claims queue': 'क्लेम रांग', 'Network hospitals': 'नेटवर्क रुग्णालये',
  'All claims': 'सर्व क्लेम', 'Patient tools': 'रुग्णांची साधने', 'Policies': 'पॉलिसी', 'Admin console': 'ॲडमिन कन्सोल',
  'Patient': 'रुग्ण', 'Hospital desk': 'रुग्णालय डेस्क', 'Claims officer': 'क्लेम अधिकारी', 'Administrator': 'प्रशासक',
  'Sign out': 'साइन आउट', 'Language': 'भाषा', 'Sign in': 'साइन इन',
  'Notifications': 'सूचना', 'Mark all read': 'सर्व वाचले', 'No notifications yet': 'अजून सूचना नाहीत',
  'Updates on your claims appear here.': 'तुमच्या क्लेमची माहिती इथे दिसेल.',
  'Good to see you': 'तुमचे स्वागत आहे', 'Plan a treatment with your insurance cover in view.': 'तुमचे विमा संरक्षण लक्षात घेऊन उपचाराचे नियोजन करा.',
  'Find a hospital': 'रुग्णालय शोधा', 'Policies on file': 'नोंदलेल्या पॉलिसी', 'Sum insured': 'विमा रक्कम', 'Searches': 'शोध',
  'Last estimate (top pick)': 'मागील अंदाज (सर्वोत्तम)', 'Recent searches': 'अलीकडील शोध', 'View all': 'सर्व पहा',
  'Treatment': 'उपचार', 'Admission': 'दाखल', 'Top hospital': 'सर्वोत्तम रुग्णालय', 'You pay': 'तुम्ही भरणार',
  'Your cover at a glance': 'तुमचे संरक्षण एका नजरेत', 'Details': 'तपशील', 'Room rent limit': 'खोली भाडे मर्यादा',
  'Co-payment': 'सह-भरणा', 'Deductible': 'वजावट', 'Pre-existing disease wait': 'जुन्या आजाराची प्रतीक्षा',
  'Cover started': 'संरक्षण सुरू', 'My cashless claims': 'माझे कॅशलेस क्लेम', 'When is each treatment covered?': 'कोणता उपचार केव्हापासून संरक्षित?',
  'Policy details': 'पॉलिसी तपशील', 'None': 'नाही', 'months': 'महिने',
  'What you can do here': 'तुम्ही इथे काय करू शकता',
  'E-health card': 'ई-हेल्थ कार्ड', 'Show this at the hospital insurance desk': 'हे रुग्णालयाच्या विमा डेस्कवर दाखवा',
  'Card number': 'कार्ड क्रमांक', 'Member': 'सदस्य', 'Plan': 'प्लॅन', 'Room limit / day': 'खोली मर्यादा / दिवस',
  'Valid from': 'पासून वैध', 'Scan to verify': 'तपासण्यासाठी स्कॅन करा', 'Print card': 'कार्ड छापा',
  'Treatments covered now': 'आता संरक्षित उपचार', 'Still in waiting period': 'प्रतीक्षा कालावधीत',
  'No room limit': 'खोली मर्यादा नाही', 'Verified': 'पडताळले', 'Genuine card': 'खरे कार्ड',
  'Intimated': 'सूचना दिली', 'Pre-auth sent': 'प्री-ऑथ पाठवले', 'Pre-authorisation sent': 'प्री-ऑथरायझेशन पाठवले',
  'Query raised': 'प्रश्न विचारला', 'Pre-auth submitted': 'प्री-ऑथ पाठवले', 'Pre-auth approved': 'प्री-ऑथ मंजूर', 'Approved': 'मंजूर', 'Rejected': 'नामंजूर', 'Final bill submitted': 'अंतिम बिल सादर',
  'Final bill': 'अंतिम बिल', 'Settled': 'रक्कम दिली', 'Cancelled': 'रद्द', 'Insurer': 'विमा कंपनी',
  'Documents': 'कागदपत्रे', 'Upload': 'अपलोड', 'Uploaded files': 'अपलोड केलेल्या फाइल',
  'PDF, JPG or PNG, up to 10 MB': 'PDF, JPG किंवा PNG, 10 MB पर्यंत',
  'Plan treatment with your cover in view': 'तुमच्या संरक्षणासह उपचाराचे नियोजन',
  'Upload your policy and see what it really covers': 'पॉलिसी अपलोड करा आणि खरोखर काय संरक्षित आहे ते पहा',
  'Find hospitals ranked by what you will pay': 'तुमच्या खर्चानुसार रुग्णालयांची क्रमवारी',
  'See why each hospital ranks where it does, with policy clauses': 'प्रत्येक रुग्णालयाच्या क्रमाचे कारण, पॉलिसी कलमांसह',
  'Start a cashless claim and track it live': 'कॅशलेस क्लेम सुरू करा आणि थेट पाहा',
  'Print an admission plan with a document checklist': 'कागदपत्र यादीसह दाखल योजना छापा',
  'Know what you will pay': 'तुम्ही किती भरणार ते जाणून घ्या', 'before': 'आधी', 'you are admitted.': 'दाखल होण्याच्या.',
  'Start planning': 'नियोजन सुरू करा', 'How it works': 'हे कसे काम करते', 'Create free account': 'मोफत खाते तयार करा',
  'Explainable AI for health insurance': 'आरोग्य विम्यासाठी स्पष्ट करता येणारी AI',
}

const DICT = { hi: HI, mr: MR }
const Ctx = createContext({ lang: 'en', setLang: () => {}, t: (s) => s })

export function LangProvider({ children }) {
  const [lang, setLangState] = useState(() => {
    try { return localStorage.getItem('lang') || 'en' } catch { return 'en' }
  })
  const setLang = useCallback((l) => {
    setLangState(l)
    try { localStorage.setItem('lang', l) } catch { /* storage blocked: keep it for this visit */ }
  }, [])
  useEffect(() => { document.documentElement.lang = lang }, [lang])
  const t = useCallback((s) => DICT[lang]?.[s] ?? s, [lang])
  return <Ctx.Provider value={{ lang, setLang, t }}>{children}</Ctx.Provider>
}

export const useT = () => useContext(Ctx)

export function LangSelect() {
  const { lang, setLang, t } = useT()
  return (
    <select className="lang-select" value={lang} aria-label={t('Language')} onChange={(e) => setLang(e.target.value)}>
      {LANGS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
    </select>
  )
}
