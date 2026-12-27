"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type VoiceLang = "en-IN" | "hi-IN";

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  0: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionErrorEventLike {
  error: string;
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onstart: (() => void) | null;
  onresult: ((ev: SpeechRecognitionEventLike) => void) | null;
  onerror: ((ev: SpeechRecognitionErrorEventLike) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}

type SpeechRecognitionCtor = new () => SpeechRecognitionLike;

function stripMarkdownForSpeech(text: string): string {
  return text
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, " ")
    .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
    .replace(/[#>*_~-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function useVoiceChat(onTranscript: (text: string) => void) {
  const [lang, setLang] = useState<VoiceLang>("en-IN");
  const [listening, setListening] = useState(false);
  const [speakingId, setSpeakingId] = useState<string | null>(null);
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [voiceError, setVoiceError] = useState<string | null>(null);

  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const activeStreamMsgRef = useRef<string | null>(null);
  const spokenLengthRef = useRef<number>(0);
  const onTranscriptRef = useRef(onTranscript);
  useEffect(() => {
    onTranscriptRef.current = onTranscript;
  }, [onTranscript]);

  const getRecognitionCtor = (): SpeechRecognitionCtor | null => {
    if (typeof window === "undefined") return null;
    const w = window as unknown as {
      SpeechRecognition?: SpeechRecognitionCtor;
      webkitSpeechRecognition?: SpeechRecognitionCtor;
    };
    return w.SpeechRecognition || w.webkitSpeechRecognition || null;
  };

  const stopSpeaking = useCallback(() => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    activeStreamMsgRef.current = null;
    spokenLengthRef.current = 0;
    setSpeakingId(null);
  }, []);

  const _enqueueUtterance = useCallback(
    (messageId: string, rawText: string, cancelExisting: boolean) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window)) {
        return;
      }
      const clean = stripMarkdownForSpeech(rawText);
      if (!clean) return;

      if (cancelExisting) {
        window.speechSynthesis.cancel();
      }
      const utterance = new SpeechSynthesisUtterance(clean);
      utterance.lang = lang;

      const voices = window.speechSynthesis.getVoices();
      const match =
        voices.find((v) => v.lang.toLowerCase() === lang.toLowerCase()) ||
        voices.find((v) => v.lang.toLowerCase().startsWith(lang.slice(0, 2).toLowerCase()));
      if (match) {
        utterance.voice = match;
      }

      utterance.onstart = () => setSpeakingId(messageId);
      utterance.onend = () => {
        if (typeof window !== "undefined" && !window.speechSynthesis.pending) {
          setSpeakingId((curr) => (curr === messageId ? null : curr));
        }
      };
      utterance.onerror = () => setSpeakingId(null);
      window.speechSynthesis.speak(utterance);
    },
    [lang]
  );

  const speak = useCallback(
    (messageId: string, rawText: string) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window)) {
        setVoiceError("Text-to-speech is not supported in this browser.");
        return;
      }
      _enqueueUtterance(messageId, rawText, true);
    },
    [_enqueueUtterance]
  );

  const feedStreamText = useCallback(
    (messageId: string, fullText: string, isFinal = false) => {
      if (!autoSpeak) return;
      if (activeStreamMsgRef.current !== messageId) {
        if (typeof window !== "undefined" && "speechSynthesis" in window) {
          window.speechSynthesis.cancel();
        }
        activeStreamMsgRef.current = messageId;
        spokenLengthRef.current = 0;
      }

      const unspoken = fullText.slice(spokenLengthRef.current);
      if (!unspoken) return;

      const sentenceEndRe = /[.!?।]+(?:\s+|$)|\n+/g;
      let lastEnd = 0;
      let match: RegExpExecArray | null;
      while ((match = sentenceEndRe.exec(unspoken)) !== null) {
        const endIdx = match.index + match[0].length;
        const sentence = unspoken.slice(lastEnd, endIdx).trim();
        if (sentence) {
          _enqueueUtterance(messageId, sentence, false);
        }
        lastEnd = endIdx;
      }

      if (isFinal && lastEnd < unspoken.length) {
        const remainder = unspoken.slice(lastEnd).trim();
        if (remainder) {
          _enqueueUtterance(messageId, remainder, false);
        }
        lastEnd = unspoken.length;
      }

      spokenLengthRef.current += lastEnd;
    },
    [autoSpeak, _enqueueUtterance]
  );

  const startListening = useCallback(() => {
    setVoiceError(null);
    const Ctor = getRecognitionCtor();
    if (!Ctor) {
      setVoiceError("Voice input is not supported in this browser.");
      return;
    }

    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      return;
    }

    try {
      const rec = new Ctor();
      rec.lang = lang;
      rec.interimResults = false;
      rec.maxAlternatives = 1;

      rec.onstart = () => setListening(true);
      rec.onresult = (ev) => {
        const transcript = ev.results?.[0]?.[0]?.transcript?.trim() || "";
        if (!transcript) {
          setVoiceError("No speech detected. Please try again.");
          return;
        }
        onTranscriptRef.current(transcript);
      };
      rec.onerror = (ev) => {
        if (ev.error === "not-allowed" || ev.error === "service-not-allowed") {
          setVoiceError("Microphone permission denied.");
        } else if (ev.error === "no-speech") {
          setVoiceError("No speech detected.");
        } else {
          setVoiceError(`Voice recognition error: ${ev.error}`);
        }
        setListening(false);
      };
      rec.onend = () => {
        setListening(false);
        recognitionRef.current = null;
      };

      recognitionRef.current = rec;
      rec.start();
    } catch {
      setListening(false);
      setVoiceError("Could not start microphone.");
    }
  }, [lang, listening]);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.abort();
        recognitionRef.current = null;
      }
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  return {
    lang,
    setLang,
    listening,
    speakingId,
    autoSpeak,
    setAutoSpeak,
    voiceError,
    startListening,
    speak,
    stopSpeaking,
    feedStreamText,
  };
}
