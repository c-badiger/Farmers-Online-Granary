import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Languages,
  Leaf,
  LoaderCircle,
  Mic,
  Send,
  Sparkles,
  Square,
  UserRound,
  Volume2,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import API from "../api";
import "./FarmingAssistant.css";

const COPY = {
  en: {
    title: "AI Farming Assistant",
    subtitle:
      "Practical farming guidance for Karnataka, in English or Kannada.",
    local: "Local AI · llama3.2:1b",
    intro:
      "Ask about cultivation, crop health, pests, fertiliser, schemes, FPOs, or using the marketplace.",
    grounding:
      "Answers with references show their sources and review dates. General AI guidance is labelled separately.",
    language: "Answer language",
    suggestions: "Try asking",
    questions: [
      "How do I grow ragi?",
      "What are the common pests in tomato?",
      "How can I find an FPO?",
      "How do I improve soil fertility?",
    ],
    farmer: "You",
    assistant: "Farming Assistant",
    sourceSupported: "Source-supported",
    generalGuidance: "General AI guidance",
    sources: "References",
    reviewed: "Reviewed",
    followUps: "To give a more useful answer, please share:",
    context: "Optional farm details",
    contextHelp:
      "These details are sent with your question to your local assistant.",
    crop: "Crop",
    cropPlaceholder: "e.g. ragi, tomato",
    district: "District",
    districtPlaceholder: "e.g. Mysuru",
    location: "Village / location",
    locationPlaceholder: "Optional",
    symptoms: "Symptoms or crop stage",
    symptomsPlaceholder: "Describe what you see, if relevant",
    inputLabel: "Your question",
    inputPlaceholder: "Type a farming question...",
    send: "Send question",
    listening: "Listening… speak now",
    voiceUnsupported:
      "Voice input is not supported in this browser. You can still type your question.",
    voicePermission:
      "Microphone access was not allowed. Check your browser permissions or type your question.",
    voiceError:
      "Voice input could not be started. Please try again or type your question.",
    microphone: "Microphone",
    mic: "Mic",
    speechUnavailable: "Spoken responses are not supported in this browser.",
    speak: "Speak this answer",
    stopSpeaking: "Stop speaking",
    networkError:
      "Could not connect to the assistant. Check that the backend and local Ollama service are running.",
    timeoutError:
      "The local AI model did not respond within the 120-second limit. The request was not retried. Please try again.",
    loginError: "Your session has expired. Please sign in again.",
    genericError: "The assistant could not answer just now. Please try again.",
    safety: "Safety warning",
    generalDisclaimer:
      "AI guidance can be incomplete. Verify important decisions with a qualified local agricultural professional.",
  },
  kn: {
    title: "AI ಕೃಷಿ ಸಹಾಯಕ",
    subtitle: "ಕರ್ನಾಟಕದ ಕೃಷಿ ಮಾರ್ಗದರ್ಶನವನ್ನು ಕನ್ನಡ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಕೇಳಿ.",
    local: "ಸ್ಥಳೀಯ AI · llama3.2:1b",
    intro:
      "ಬೆಳೆ, ರೋಗ, ಕೀಟ, ಗೊಬ್ಬರ, ಯೋಜನೆಗಳು, FPO ಅಥವಾ ಮಾರುಕಟ್ಟೆ ಬಳಕೆಯ ಬಗ್ಗೆ ಕೇಳಿ.",
    grounding:
      "ಮೂಲಾಧಾರವಿರುವ ಉತ್ತರಗಳಲ್ಲಿ ಮೂಲ ಮತ್ತು ಪರಿಶೀಲಿಸಿದ ದಿನಾಂಕ ಕಾಣಿಸುತ್ತದೆ. ಸಾಮಾನ್ಯ AI ಮಾರ್ಗದರ್ಶನವನ್ನು ಪ್ರತ್ಯೇಕವಾಗಿ ಗುರುತಿಸಲಾಗುತ್ತದೆ.",
    language: "ಉತ್ತರದ ಭಾಷೆ",
    suggestions: "ಇವುಗಳನ್ನು ಕೇಳಿ",
    questions: [
      "ರಾಗಿ ಬೆಳೆ ಹೇಗೆ ಬೆಳೆಯಬೇಕು?",
      "ಟೊಮೇಟೊದಲ್ಲಿ ಸಾಮಾನ್ಯವಾಗಿ ಕಾಣುವ ಕೀಟಗಳು ಯಾವುವು?",
      "FPO ಅನ್ನು ಹೇಗೆ ಹುಡುಕಬಹುದು?",
      "ಮಣ್ಣಿನ ಫಲವತ್ತತೆಯನ್ನು ಹೇಗೆ ಹೆಚ್ಚಿಸಬಹುದು?",
    ],
    farmer: "ನೀವು",
    assistant: "ಕೃಷಿ ಸಹಾಯಕ",
    sourceSupported: "ಮೂಲಾಧಾರಿತ ಮಾಹಿತಿ",
    generalGuidance: "ಸಾಮಾನ್ಯ AI ಮಾರ್ಗದರ್ಶನ",
    sources: "ಮೂಲಗಳು",
    reviewed: "ಪರಿಶೀಲಿಸಿದ ದಿನಾಂಕ",
    followUps: "ಉಪಯುಕ್ತ ಉತ್ತರಕ್ಕಾಗಿ ದಯವಿಟ್ಟು ಈ ವಿವರಗಳನ್ನು ನೀಡಿ:",
    context: "ಐಚ್ಛಿಕ ಕೃಷಿ ವಿವರಗಳು",
    contextHelp: "ಈ ವಿವರಗಳನ್ನು ನಿಮ್ಮ ಪ್ರಶ್ನೆಯೊಂದಿಗೆ ಸ್ಥಳೀಯ AI ಗೆ ಕಳುಹಿಸಲಾಗುತ್ತದೆ.",
    crop: "ಬೆಳೆ",
    cropPlaceholder: "ಉದಾ. ರಾಗಿ, ಟೊಮೇಟೊ",
    district: "ಜಿಲ್ಲೆ",
    districtPlaceholder: "ಉದಾ. ಮೈಸೂರು",
    location: "ಗ್ರಾಮ / ಸ್ಥಳ",
    locationPlaceholder: "ಐಚ್ಛಿಕ",
    symptoms: "ಲಕ್ಷಣಗಳು ಅಥವಾ ಬೆಳೆಯ ಹಂತ",
    symptomsPlaceholder: "ಅಗತ್ಯವಿದ್ದರೆ ಕಾಣುವ ಲಕ್ಷಣಗಳನ್ನು ವಿವರಿಸಿ",
    inputLabel: "ನಿಮ್ಮ ಪ್ರಶ್ನೆ",
    inputPlaceholder: "ಕೃಷಿ ಪ್ರಶ್ನೆಯನ್ನು ಬರೆಯಿರಿ...",
    send: "ಪ್ರಶ್ನೆ ಕಳುಹಿಸಿ",
    listening: "ಕೇಳುತ್ತಿದೆ… ಈಗ ಮಾತನಾಡಿ",
    voiceUnsupported:
      "ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಧ್ವನಿ ಗುರುತಿಸುವಿಕೆ ಲಭ್ಯವಿಲ್ಲ. ಪ್ರಶ್ನೆಯನ್ನು ಬರೆಯಬಹುದು.",
    voicePermission:
      "ಮೈಕ್ರೊಫೋನ್ ಅನುಮತಿ ಸಿಗಲಿಲ್ಲ. ಬ್ರೌಸರ್ ಅನುಮತಿಗಳನ್ನು ಪರಿಶೀಲಿಸಿ ಅಥವಾ ಪ್ರಶ್ನೆಯನ್ನು ಬರೆಯಿರಿ.",
    voiceError:
      "ಧ್ವನಿ ಗುರುತಿಸುವಿಕೆ ಪ್ರಾರಂಭವಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ ಅಥವಾ ಪ್ರಶ್ನೆಯನ್ನು ಬರೆಯಿರಿ.",
    microphone: "ಮೈಕ್ರೊಫೋನ್",
    mic: "ಮೈಕ್",
    speechUnavailable: "ಈ ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಧ್ವನಿ ಉತ್ತರ ಲಭ್ಯವಿಲ್ಲ.",
    speak: "ಈ ಉತ್ತರವನ್ನು ಓದಿ",
    stopSpeaking: "ಓದುವುದನ್ನು ನಿಲ್ಲಿಸಿ",
    networkError:
      "ಸಹಾಯಕನೊಂದಿಗೆ ಸಂಪರ್ಕ ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ಬ್ಯಾಕೆಂಡ್ ಮತ್ತು ಸ್ಥಳೀಯ Ollama ಚಾಲನೆಯಲ್ಲಿವೆಯೇ ಪರಿಶೀಲಿಸಿ.",
    timeoutError:
      "ಸ್ಥಳೀಯ AI ಮಾದರಿಗೆ ಉತ್ತರಿಸಲು 120 ಸೆಕೆಂಡುಗಳಿಗಿಂತ ಹೆಚ್ಚು ಸಮಯ ಬೇಕಾಗಿದೆ. ವಿನಂತಿಯನ್ನು ಮರುಕಳುಹಿಸಲಾಗಿಲ್ಲ. Ollama ಸಿದ್ಧವಾದ ನಂತರ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    loginError: "ನಿಮ್ಮ ಸೆಷನ್ ಮುಗಿದಿದೆ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಲಾಗಿನ್ ಮಾಡಿ.",
    genericError: "ಈಗ ಉತ್ತರಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    safety: "ಸುರಕ್ಷತಾ ಎಚ್ಚರಿಕೆ",
    generalDisclaimer:
      "AI ಮಾರ್ಗದರ್ಶನ ಅಪೂರ್ಣವಾಗಿರಬಹುದು. ಮುಖ್ಯ ನಿರ್ಧಾರಗಳನ್ನು ಸ್ಥಳೀಯ ಕೃಷಿ ತಜ್ಞರೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ.",
  },
};

const preferredLanguageCode = (preferredLanguage) => {
  const normalized = (preferredLanguage || "").trim().toLowerCase();
  return normalized === "kn" || normalized.startsWith("kann") ? "kn" : "en";
};

function initialFarmContext(profile) {
  const crop = profile?.crops_grown?.trim() || "";
  return {
    crop: crop.length <= 100 ? crop : "",
    district: profile?.district || "",
    location: profile?.village || "",
    symptoms: "",
  };
}

function getErrorMessage(error, copy) {
  if (error.response?.status === 401) {
    return copy.loginError;
  }

  if (
    error.response?.status === 504 ||
    error.code === "ECONNABORTED" ||
    error.code === "ETIMEDOUT"
  ) {
    return copy.timeoutError;
  }

  const detail = error.response?.data?.detail;
  if (typeof detail === "string") {
    return detail;
  }

  if (error.response?.data && typeof error.response.data === "object") {
    const messages = Object.values(error.response.data)
      .flatMap((value) => (Array.isArray(value) ? value : [value]))
      .filter((value) => typeof value === "string");
    if (messages.length) {
      return messages.join(" ");
    }
  }

  if (!error.response) {
    return copy.networkError;
  }

  return copy.genericError;
}

function FarmingAssistant({ farmProfile }) {
  const navigate = useNavigate();
  const [selectedLanguage, setSelectedLanguage] = useState(null);
  const language =
    selectedLanguage || preferredLanguageCode(farmProfile?.preferred_language);
  const profileContext = initialFarmContext(farmProfile);
  const [farmContextOverrides, setFarmContextOverrides] = useState({});
  const farmContext = {
    ...profileContext,
    ...farmContextOverrides,
    symptoms: farmContextOverrides.symptoms || "",
  };
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [isListening, setIsListening] = useState(false);
  const [voiceMessage, setVoiceMessage] = useState("");
  const [speakingMessageId, setSpeakingMessageId] = useState(null);
  const recognitionRef = useRef(null);
  const chatEndRef = useRef(null);
  const copy = COPY[language];

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, isLoading]);

  useEffect(
    () => () => {
      const recognition = recognitionRef.current;
      if (recognition) {
        recognition.onresult = null;
        recognition.onerror = null;
        recognition.onend = null;
        recognition.stop();
      }
      if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    },
    [],
  );

  const updateFarmContext = (event) => {
    const { name, value } = event.target;
    setFarmContextOverrides((current) => ({ ...current, [name]: value }));
  };

  const handleLanguageChange = (nextLanguage) => {
    if (recognitionRef.current) {
      recognitionRef.current.stop();
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setIsListening(false);
    setSpeakingMessageId(null);
    setVoiceMessage("");
    setSelectedLanguage(nextLanguage);
  };

  const SpeechRecognitionAPI =
    typeof window !== "undefined"
      ? window.SpeechRecognition || window.webkitSpeechRecognition
      : null;
  const speechRecognitionSupported = Boolean(SpeechRecognitionAPI);

  const startListening = () => {
    const Recognition = SpeechRecognitionAPI;
    if (!Recognition) {
      setVoiceMessage(copy.voiceUnsupported);
      return;
    }

    setVoiceMessage("");
    const recognition = new Recognition();
    recognition.lang = language === "kn" ? "kn-IN" : "en-IN";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    recognition.onresult = (event) => {
      const transcript = Array.from(event.results)
        .map((result) => result[0]?.transcript || "")
        .join(" ")
        .trim();
      if (transcript) {
        setQuestion((current) =>
          current.trim() ? `${current.trim()} ${transcript}` : transcript,
        );
      }
    };
    recognition.onerror = (event) => {
      setVoiceMessage(
        event.error === "not-allowed" ? copy.voicePermission : copy.voiceError,
      );
    };
    recognition.onend = () => {
      setIsListening(false);
      recognitionRef.current = null;
    };
    recognitionRef.current = recognition;

    try {
      recognition.start();
      setIsListening(true);
    } catch {
      recognitionRef.current = null;
      setIsListening(false);
      setVoiceMessage(copy.voiceError);
    }
  };

  const stopListening = () => {
    recognitionRef.current?.stop();
    setIsListening(false);
  };

  const speakAnswer = (message) => {
    if (
      !("speechSynthesis" in window) ||
      typeof window.SpeechSynthesisUtterance !== "function"
    ) {
      setVoiceMessage(copy.speechUnavailable);
      return;
    }

    window.speechSynthesis.cancel();
    const utterance = new window.SpeechSynthesisUtterance(message.text);
    utterance.lang = message.language === "kn" ? "kn-IN" : "en-IN";
    utterance.onstart = () => setSpeakingMessageId(message.id);
    utterance.onend = () => setSpeakingMessageId(null);
    utterance.onerror = () => {
      setSpeakingMessageId(null);
      setVoiceMessage(copy.speechUnavailable);
    };
    window.speechSynthesis.speak(utterance);
  };

  const stopSpeaking = () => {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setSpeakingMessageId(null);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const trimmedQuestion = question.trim();
    if (!trimmedQuestion || isLoading) {
      return;
    }

    const token = localStorage.getItem("token");
    if (!token) {
      setErrorMessage(copy.loginError);
      return;
    }

    const userMessage = {
      id: `farmer-${Date.now()}`,
      role: "farmer",
      text: trimmedQuestion,
    };
    setMessages((current) => [...current, userMessage]);
    setQuestion("");
    setErrorMessage("");
    setIsLoading(true);

    try {
      const response = await API.post(
        "farming-assistant/chat/",
        {
          question: trimmedQuestion,
          language,
          crop: farmContext.crop.trim(),
          district: farmContext.district.trim(),
          location: farmContext.location.trim(),
          symptoms: farmContext.symptoms.trim(),
        },
        {
          headers: { Authorization: `Token ${token}` },
          timeout: 130_000,
        },
      );

      const data = response.data;
      const assistantMessage = {
        id: `assistant-${Date.now()}`,
        role: "assistant",
        text: data.answer,
        language: data.language || language,
        informationType: data.information_type,
        sources: Array.isArray(data.sources) ? data.sources : [],
        safetyWarning: data.safety_warning || "",
        followUpQuestions: Array.isArray(data.follow_up_questions)
          ? data.follow_up_questions
          : [],
      };
      setMessages((current) => [...current, assistantMessage]);
    } catch (error) {
      if (error.response?.status === 401) {
        localStorage.removeItem("token");
        localStorage.removeItem("role");
        localStorage.removeItem("username");
        navigate("/login", { replace: true });
      }
      setErrorMessage(getErrorMessage(error, copy));
    } finally {
      setIsLoading(false);
    }
  };

  const suggestions = copy.questions;

  return (
    <section className="fa-assistant" aria-labelledby="fa-assistant-title">
      <header className="fa-assistant-header">
        <div className="fa-assistant-heading">
          <span className="fa-assistant-eyebrow">
            <Sparkles size={15} aria-hidden="true" />
            {copy.local}
          </span>
          <h1 id="fa-assistant-title">{copy.title}</h1>
          <p>{copy.subtitle}</p>
        </div>
        <div className="fa-assistant-header-actions">
          <div className="fa-language-control">
            <span className="fa-language-label">
              <Languages size={15} aria-hidden="true" />
              {copy.language}
            </span>
            <div className="fa-language-switch" role="group" aria-label={copy.language}>
              <button
                type="button"
                aria-pressed={language === "en"}
                className={language === "en" ? "is-selected" : ""}
                onClick={() => handleLanguageChange("en")}
              >
                English
              </button>
              <button
                type="button"
                aria-pressed={language === "kn"}
                className={language === "kn" ? "is-selected" : ""}
                onClick={() => handleLanguageChange("kn")}
              >
                ಕನ್ನಡ
              </button>
            </div>
          </div>
          {speakingMessageId && (
            <button
              type="button"
              className="fa-stop-speaking"
              onClick={stopSpeaking}
            >
              <Square size={15} aria-hidden="true" />
              {copy.stopSpeaking}
            </button>
          )}
        </div>
      </header>

      <div className="fa-assistant-note">
        <Leaf size={17} aria-hidden="true" />
        <p>{copy.grounding}</p>
      </div>

      <div className="fa-chat-panel">
        <div
          className="fa-chat-messages"
          role="log"
          aria-live="polite"
          aria-relevant="additions text"
          aria-label={copy.title}
        >
          {messages.length === 0 && !isLoading && (
            <div className="fa-welcome">
              <span className="fa-welcome-icon">
                <Leaf size={28} aria-hidden="true" />
              </span>
              <h2>{copy.intro}</h2>
              <p>{copy.generalDisclaimer}</p>
              <div className="fa-suggestions">
                <span>{copy.suggestions}</span>
                <div className="fa-suggestion-grid">
                  {suggestions.map((suggestion) => (
                    <button
                      type="button"
                      key={suggestion}
                      onClick={() => setQuestion(suggestion)}
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {messages.map((message) => (
            <article
              className={`fa-message fa-message-${message.role}`}
              key={message.id}
            >
              <span className="fa-message-avatar" aria-hidden="true">
                {message.role === "farmer" ? (
                  <UserRound size={17} />
                ) : (
                  <Leaf size={17} />
                )}
              </span>
              <div className="fa-message-body">
                <div className="fa-message-author">
                  {message.role === "farmer" ? copy.farmer : copy.assistant}
                  {message.role === "assistant" && (
                    <span
                      className={`fa-information-badge ${
                        message.informationType === "source_supported"
                          ? "is-supported"
                          : "is-general"
                      }`}
                    >
                      {message.informationType === "source_supported"
                        ? copy.sourceSupported
                        : copy.generalGuidance}
                    </span>
                  )}
                </div>
                <div className="fa-message-bubble">
                  <p>{message.text}</p>
                </div>

                {message.role === "assistant" && message.safetyWarning && (
                  <div className="fa-safety-warning" role="alert">
                    <AlertTriangle size={18} aria-hidden="true" />
                    <div>
                      <strong>{copy.safety}</strong>
                      <p>{message.safetyWarning}</p>
                    </div>
                  </div>
                )}

                {message.role === "assistant" &&
                  message.sources.length > 0 && (
                    <div className="fa-sources">
                      <h3>
                        <BookOpen size={16} aria-hidden="true" />
                        {copy.sources}
                      </h3>
                      <ul>
                        {message.sources.map((source) => (
                          <li key={source.id || source.url}>
                            <a
                              href={source.url}
                              target="_blank"
                              rel="noreferrer"
                            >
                              {source.title || source.organization}
                            </a>
                            {source.organization && (
                              <span>{source.organization}</span>
                            )}
                            {source.reviewed_on && (
                              <small>
                                {copy.reviewed}: {source.reviewed_on}
                              </small>
                            )}
                            {source.limits && <small>{source.limits}</small>}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                {message.role === "assistant" &&
                  message.followUpQuestions.length > 0 && (
                    <div className="fa-follow-ups">
                      <strong>{copy.followUps}</strong>
                      <ul>
                        {message.followUpQuestions.map((followUp, index) => (
                          <li key={`${message.id}-follow-up-${index}`}>
                            {followUp}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                {message.role === "assistant" && (
                  <button
                    type="button"
                    className="fa-speak-button"
                    aria-label={`${copy.speak}: ${message.text.slice(0, 60)}`}
                    onClick={() =>
                      speakingMessageId === message.id
                        ? stopSpeaking()
                        : speakAnswer(message)
                    }
                  >
                    <Volume2 size={15} aria-hidden="true" />
                    {speakingMessageId === message.id
                      ? copy.stopSpeaking
                      : copy.speak}
                  </button>
                )}
              </div>
            </article>
          ))}

          {isLoading && (
            <div className="fa-loading" role="status">
              <LoaderCircle size={18} aria-hidden="true" />
              <span>{language === "kn" ? "ಉತ್ತರ ಸಿದ್ಧಪಡಿಸಲಾಗುತ್ತಿದೆ…" : "Preparing an answer…"}</span>
            </div>
          )}
          <div ref={chatEndRef} />
        </div>

        <div className="fa-composer-area">
          <details className="fa-context-details">
            <summary>
              <span>{copy.context}</span>
              <span className="fa-context-hint">{copy.contextHelp}</span>
            </summary>
            <div className="fa-context-fields">
              <label>
                {copy.crop}
                <input
                  type="text"
                  name="crop"
                  maxLength={100}
                  value={farmContext.crop}
                  onChange={updateFarmContext}
                  placeholder={copy.cropPlaceholder}
                />
              </label>
              <label>
                {copy.district}
                <input
                  type="text"
                  name="district"
                  maxLength={100}
                  value={farmContext.district}
                  onChange={updateFarmContext}
                  placeholder={copy.districtPlaceholder}
                />
              </label>
              <label>
                {copy.location}
                <input
                  type="text"
                  name="location"
                  maxLength={150}
                  value={farmContext.location}
                  onChange={updateFarmContext}
                  placeholder={copy.locationPlaceholder}
                />
              </label>
              <label className="fa-context-symptoms">
                {copy.symptoms}
                <input
                  type="text"
                  name="symptoms"
                  maxLength={1000}
                  value={farmContext.symptoms}
                  onChange={updateFarmContext}
                  placeholder={copy.symptomsPlaceholder}
                />
              </label>
            </div>
          </details>

          {errorMessage && (
            <div className="fa-error-message" role="alert">
              <AlertTriangle size={18} aria-hidden="true" />
              <p>{errorMessage}</p>
            </div>
          )}

          <form className="fa-composer" onSubmit={handleSubmit}>
            <label className="fa-sr-only" htmlFor="fa-question-input">
              {copy.inputLabel}
            </label>
            <textarea
              id="fa-question-input"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder={copy.inputPlaceholder}
              rows={2}
              maxLength={2000}
              disabled={isLoading}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }}
            />
            <div className="fa-composer-actions">
              {voiceMessage && (
                <p className="fa-voice-message" role="status">
                  {voiceMessage}
                </p>
              )}
              {!speechRecognitionSupported && (
                <p className="fa-voice-message" role="status">
                  {copy.voiceUnsupported}
                </p>
              )}
              <div className="fa-composer-buttons">
                <button
                  type="button"
                  className={`fa-mic-button${isListening ? " is-listening" : ""}`}
                  onClick={isListening ? stopListening : startListening}
                  disabled={!speechRecognitionSupported || isLoading}
                  aria-label={isListening ? copy.listening : copy.microphone}
                  aria-pressed={isListening}
                  title={isListening ? copy.listening : copy.microphone}
                >
                  <Mic size={18} aria-hidden="true" />
                  <span>{isListening ? copy.listening : copy.mic}</span>
                </button>
                <button
                  type="submit"
                  className="fa-send-button"
                  disabled={!question.trim() || isLoading}
                >
                  {isLoading ? (
                    <LoaderCircle size={17} aria-hidden="true" />
                  ) : (
                    <Send size={17} aria-hidden="true" />
                  )}
                  {copy.send}
                </button>
              </div>
            </div>
          </form>
        </div>
      </div>
    </section>
  );
}

export default FarmingAssistant;
