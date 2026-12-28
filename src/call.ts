// Local call controls only. Exact, complete utterances avoid mistaking
// "cancel my appointment" for a hang-up, or a time for consent.
export type CallLanguage = "en" | "hi" | "mix";
type Control = "end" | "pause" | "again" | "new" | CallLanguage;
const controls: [Control, RegExp][] = [
  [
    "end",
    /^(?:(?:end|disconnect|stop|hang up)(?: the| this| my)? call|hang up|stop listening|goodbye|bye(?: bye)?|call (?:band|khatam|cut) (?:karo|kar do|kijiye)|(?:कॉल|काल|फोन|फ़ोन) (?:बंद|खत्म|ख़त्म|कट) (?:करो|कर दो|करें|कीजिए|कर दीजिए)|फोन रख दो|कॉल काट दो|अलविदा|बाय(?: बाय)?)$/u,
  ],
  [
    "pause",
    /^(?:pause(?: the| my)? call|call (?:pause|rok) (?:karo|do|kar do)|कॉल (?:रोकें|रोक दो|रोक दीजिए|पॉज़ करो|पॉज करो))$/u,
  ],
  [
    "again",
    /^(?:repeat(?: that| please| the answer)?|say (?:that |it )?again|play (?:that|reply) again|(?:dobara|dubara|phir se|fir se|ek baar aur|repeat) (?:bolo|boliye|batao|karo|kar do)|(?:दोबारा|दुबारा|फिर से|एक बार और|रिपीट) (?:बोलो|बोलिए|बताओ|बताइए|कहो|कहिए|करो|करें|कर दो)|दोहराएँ|दोहराएं)$/u,
  ],
  [
    "new",
    /^(?:new (?:request|question)|start (?:over|again|a new request)|next question|naya (?:sawal|sawaal|request)|nayi request|नया (?:सवाल|अनुरोध|काम)|नई (?:रिक्वेस्ट|रिक्वेस्ट शुरू करो)|फिर से शुरू करें|न्यू रिक्वेस्ट)$/u,
  ],
  [
    "en",
    /^(?:switch to english|(?:speak|talk) (?:in )?english|english (?:mein|me|में) (?:bolo|boliye|बोलो)|(?:इंग्लिश|अंग्रेजी|अंग्रेज़ी) में (?:बोलो|बात करो|बोलिए)|स्विच टू इंग्लिश)$/u,
  ],
  [
    "hi",
    /^(?:switch to hindi|(?:speak|talk) (?:in )?hindi|hindi (?:mein|me) (?:bolo|boliye)|(?:हिंदी|हिन्दी) में (?:बोलो|बात करो|बोलिए)|स्विच टू हिंदी)$/u,
  ],
  [
    "mix",
    /^(?:switch to hinglish|(?:speak|talk) (?:in )?hinglish|hinglish (?:mein|me) (?:bolo|boliye)|(?:हिंग्लिश|हिंगलिश) में (?:बोलो|बात करो|बोलिए)|स्विच टू हिंग्लिश)$/u,
  ],
];
export function callControl(text: string): Control | undefined {
  const phrase = text
    .normalize("NFC")
    .toLowerCase()
    .replace(/[,.!?।]+/gu, " ")
    .trim()
    .replace(/\s+/g, " ")
    .replace(/^(?:medivo |please |मेडिवो |कृपया )/, "")
    .replace(/ (?:please|प्लीज|प्लीज़)$/, "");
  return controls.find(([, pattern]) => pattern.test(phrase))?.[0];
}
