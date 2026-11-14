/* Browser speech helper used ONLY by the IVR phone simulator (a developer tool). The citizen flow records audio and uses server-side recognition. */
interface Recog { continuous: boolean; interimResults: boolean; lang: string; onresult: ((e: { results: { 0: { 0: { transcript: string } } } }) => void) | null; onerror: ((e: { error: string }) => void) | null; onend: (() => void) | null; start: () => void; stop: () => void }
type RecogCtor = new () => Recog;

export class BrowserSpeechService {
  private recognition: Recog | null = null;
  private isSupported: boolean = false;

  constructor() {
    if (typeof window !== 'undefined') {
      const SpeechRecognition =
        (window as unknown as { SpeechRecognition?: RecogCtor; webkitSpeechRecognition?: RecogCtor }).SpeechRecognition ||
        (window as unknown as { webkitSpeechRecognition?: RecogCtor }).webkitSpeechRecognition;
      if (SpeechRecognition) {
        this.recognition = new SpeechRecognition();
        this.recognition.continuous = false;
        this.recognition.interimResults = false;
        this.isSupported = true;
      }
    }
  }

  public getSupported(): boolean {
    return this.isSupported;
  }

  public startListening(
    language: string = 'en',
    onResult: (text: string) => void,
    onError: (err: unknown) => void,
    onEnd: () => void
  ) {
    if (!this.recognition) {
      onError(new Error('Speech recognition not supported in this browser. Please use text fallback.'));
      return;
    }

    const langCode = language === 'hi' ? 'hi-IN' : language === 'kn' ? 'kn-IN' : 'en-IN';
    this.recognition.lang = langCode;

    this.recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      onResult(transcript);
    };

    this.recognition.onerror = (event) => {
      onError(event.error);
    };

    this.recognition.onend = () => {
      onEnd();
    };

    try {
      this.recognition.start();
    } catch (e) {
      // Already active
      console.warn('Recognition start exception:', e);
    }
  }

  public stopListening() {
    if (this.recognition) {
      try {
        this.recognition.stop();
      } catch (e) {
        // ignore
      }
    }
  }

  public speak(text: string, language: string = 'en', onEnd?: () => void) {
    if (typeof window === 'undefined' || !window.speechSynthesis) return;

    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const langCode = language === 'hi' ? 'hi-IN' : language === 'kn' ? 'kn-IN' : 'en-IN';
    utterance.lang = langCode;
    utterance.rate = 0.95; // Slightly slower, very clear for rural citizens

    if (onEnd) {
      utterance.onend = () => onEnd();
      utterance.onerror = () => onEnd();
    }

    window.speechSynthesis.speak(utterance);
  }

  public stopSpeaking() {
    if (typeof window !== 'undefined' && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
  }
}

export const speechService = new BrowserSpeechService();
