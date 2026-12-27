import { useCallback, useEffect, useRef, useState } from "react";

interface SpeechRecognitionEventLike {
  results: {
    [index: number]: { [index: number]: { transcript: string }; isFinal?: boolean };
    length: number;
  };
  resultIndex?: number;
}

interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  start: () => void;
  stop: () => void;
  onresult: ((ev: SpeechRecognitionEventLike) => void) | null;
  onerror: ((ev: { error: string }) => void) | null;
  onend: (() => void) | null;
}

type RecCtor = new () => SpeechRecognitionLike;

const STOP_RE =
  /^\s*(?:hey\s+aura[,\s]+|aura[,\s]+)?(?:stop(?:\s+it|\s+everything|\s+now|\s+that)?|wait|pause|freeze|cancel(?:\s+that|\s+everything)?|halt|don'?t\s+continue|hold\s+on)\s*[.!?]*\s*$/i;

export function isLocalStopPhrase(text: string): boolean {
  return STOP_RE.test(text.trim());
}

function getRecognitionCtor(): RecCtor | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as {
    SpeechRecognition?: RecCtor;
    webkitSpeechRecognition?: RecCtor;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

export function useVoice(
  onFinalTranscript: (text: string) => void,
  onImmediateStop?: (phrase: string) => void,
) {
  const [isListening, setIsListening] = useState(false);
  const [continuousSession, setContinuousSession] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [voiceError, setVoiceError] = useState<string | null>(null);

  const recRef = useRef<SpeechRecognitionLike | null>(null);
  const continuousRef = useRef(false);
  const cbRef = useRef(onFinalTranscript);
  const stopCbRef = useRef(onImmediateStop);
  cbRef.current = onFinalTranscript;
  stopCbRef.current = onImmediateStop;

  const recognitionSupported = getRecognitionCtor() !== null;
  const synthesisSupported = typeof window !== "undefined" && "speechSynthesis" in window;

  const stopSpeaking = useCallback(() => {
    if (synthesisSupported) {
      window.speechSynthesis.cancel();
    }
    setIsSpeaking(false);
  }, [synthesisSupported]);

  const speak = useCallback(
    (text: string) => {
      if (!voiceEnabled || !synthesisSupported || !text.trim()) return;
      try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text.trim());
        utter.rate = 1.04;
        utter.pitch = 1.0;
        const voices = window.speechSynthesis.getVoices();
        const preferred = voices.find(
          (v) =>
            v.lang.startsWith("en") &&
            /(natural|google|aria|samantha|zira|jenny)/i.test(v.name),
        );
        if (preferred) utter.voice = preferred;
        utter.onstart = () => setIsSpeaking(true);
        utter.onend = () => setIsSpeaking(false);
        utter.onerror = () => setIsSpeaking(false);
        window.speechSynthesis.speak(utter);
      } catch {
        setIsSpeaking(false);
      }
    },
    [voiceEnabled, synthesisSupported],
  );

  const startRecognitionInstance = useCallback(
    (continuous: boolean) => {
      const Ctor = getRecognitionCtor();
      if (!Ctor) {
        setVoiceError("Voice input isn't supported in this browser. Try Chrome or Edge, or type below.");
        setContinuousSession(false);
        continuousRef.current = false;
        return;
      }
      try {
        const rec = new Ctor();
        rec.lang = "en-US";
        rec.continuous = continuous;
        rec.interimResults = true;
        rec.maxAlternatives = 1;
        rec.onresult = (ev) => {
          const idx = ev.resultIndex ?? ev.results.length - 1;
          const result = ev.results[idx];
          const transcript = result?.[0]?.transcript?.trim() ?? "";
          if (!transcript) return;

          // PRIORITY ZERO: Local instant stop detection EVEN on interim transcript!
          if (isLocalStopPhrase(transcript)) {
            stopSpeaking();
            stopCbRef.current?.(transcript);
            return;
          }

          if (result.isFinal !== false) {
            cbRef.current(transcript);
          }
        };
        rec.onerror = (ev) => {
          if (ev.error === "not-allowed") {
            setContinuousSession(false);
            continuousRef.current = false;
            setIsListening(false);
            setVoiceError("Microphone permission denied. Allow mic access in your browser.");
          } else if (ev.error !== "aborted" && ev.error !== "no-speech") {
            setVoiceError(`Voice notice (${ev.error}). You can keep typing.`);
          }
        };
        rec.onend = () => {
          setIsListening(false);
          // Auto-restart ONLY when user explicitly enabled Live Continuous Voice session
          if (continuousRef.current) {
            setTimeout(() => {
              if (continuousRef.current) startRecognitionInstance(true);
            }, 250);
          }
        };
        recRef.current = rec;
        rec.start();
        setIsListening(true);
      } catch {
        setIsListening(false);
      }
    },
    [stopSpeaking],
  );

  const stopListening = useCallback(() => {
    continuousRef.current = false;
    setContinuousSession(false);
    try {
      recRef.current?.stop();
    } catch {
      // ignore
    }
    setIsListening(false);
  }, []);

  const toggleListening = useCallback(() => {
    setVoiceError(null);
    if (isListening) {
      stopListening();
      return;
    }
    stopSpeaking();
    startRecognitionInstance(false);
  }, [isListening, stopListening, stopSpeaking, startRecognitionInstance]);

  const toggleContinuousSession = useCallback(() => {
    setVoiceError(null);
    if (continuousRef.current) {
      stopListening();
      return;
    }
    continuousRef.current = true;
    setContinuousSession(true);
    startRecognitionInstance(true);
  }, [stopListening, startRecognitionInstance]);

  useEffect(() => {
    return () => {
      continuousRef.current = false;
      try {
        recRef.current?.stop();
      } catch {
        // ignore
      }
      if (synthesisSupported) {
        window.speechSynthesis.cancel();
      }
    };
  }, [synthesisSupported]);

  return {
    isListening,
    continuousSession,
    isSpeaking,
    voiceEnabled,
    setVoiceEnabled,
    voiceError,
    setVoiceError,
    recognitionSupported,
    synthesisSupported,
    toggleListening,
    toggleContinuousSession,
    stopListening,
    speak,
    stopSpeaking,
  };
}
