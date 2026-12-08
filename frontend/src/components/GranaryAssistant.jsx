import { useEffect, useRef, useState } from "react";
import {
  ArrowLeftRight,
  Maximize2,
  MessageCircle,
  Minimize2,
  Send,
  X,
} from "lucide-react";
import { useLocation } from "react-router-dom";
import API from "../api";
import {
  getSupportTopic,
  matchSupportQuestion,
  SUPPORT_KNOWLEDGE,
  UNKNOWN_RESPONSE,
  WELCOME_MESSAGE,
} from "../data/granaryAssistantKnowledge";
import {
  getContextualSuggestions,
  getPageContext,
} from "../data/granaryAssistantPageContexts";
import "./GranaryAssistant.css";

const ROLE_LABELS = {
  customer: "Customer",
  farmer: "Farmer",
};

function getBasicSupportMessage(question, role, pageContext) {
  if (pageContext?.id === "admin-dashboard") {
    return {
      role: "assistant",
      text: pageContext.welcomeSuggestion,
      supportMode: "basic",
    };
  }

  const matchedTopic = matchSupportQuestion(question, role, pageContext);
  return matchedTopic
    ? {
        role: "assistant",
        answer: matchedTopic.answer,
        supportMode: "basic",
      }
    : {
        role: "assistant",
        text: UNKNOWN_RESPONSE,
        supportMode: "basic",
      };
}

function isVerifiedAnswer(answer) {
  return (
    answer &&
    typeof answer.intro === "string" &&
    Array.isArray(answer.steps) &&
    answer.steps.every((step) => typeof step === "string") &&
    (answer.note === undefined || typeof answer.note === "string")
  );
}

function GranaryAssistant() {
  const { pathname } = useLocation();
  const pageContext = getPageContext(pathname);
  const [isOpen, setIsOpen] = useState(false);
  const [isMinimized, setIsMinimized] = useState(false);
  const [side, setSide] = useState("right");
  const [selectedRole, setSelectedRole] = useState("");
  const [panelMode, setPanelMode] = useState("roles");
  const [question, setQuestion] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [supportMode, setSupportMode] = useState(null);
  const [messages, setMessages] = useState([
    { id: 0, role: "assistant", text: WELCOME_MESSAGE },
  ]);
  const nextMessageId = useRef(1);
  const launcherRef = useRef(null);
  const panelRef = useRef(null);
  const conversationRef = useRef(null);
  const customerRoleRef = useRef(null);
  const firstTopicRef = useRef(null);
  const questionInputRef = useRef(null);
  const contextualSuggestions = selectedRole
    ? getContextualSuggestions(pageContext, selectedRole)
    : [];
  const prioritizedTopicIds = [
    ...new Set(contextualSuggestions.map(({ topicId }) => topicId)),
  ];
  const orderedTopics = selectedRole
    ? [
        ...prioritizedTopicIds
          .map((topicId) => getSupportTopic(selectedRole, topicId))
          .filter(Boolean),
        ...SUPPORT_KNOWLEDGE[selectedRole].filter(
          (topic) => !prioritizedTopicIds.includes(topic.id),
        ),
      ]
    : [];

  useEffect(() => {
    if (!isOpen) {
      return undefined;
    }

    panelRef.current?.focus();
    const closeOnEscape = (event) => {
      if (event.key === "Escape") {
        setIsOpen(false);
        launcherRef.current?.focus();
      }
    };

    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [isOpen]);

  useEffect(() => {
    if (panelMode === "roles") {
      customerRoleRef.current?.focus();
    } else if (panelMode === "topics") {
      firstTopicRef.current?.focus();
    } else if (!isSending) {
      questionInputRef.current?.focus();
    }
  }, [panelMode, selectedRole, isSending]);

  useEffect(() => {
    conversationRef.current?.scrollTo?.({
      top: conversationRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages]);

  const createMessage = (message) => ({
    ...message,
    id: nextMessageId.current++,
  });

  const appendMessages = (...newMessages) => {
    setMessages((current) => [...current, ...newMessages.map(createMessage)]);
  };

  const chooseRole = (role) => {
    setSelectedRole(role);
    setPanelMode("topics");
    appendMessages({
      role: "user",
      text: `I'm a ${ROLE_LABELS[role]}`,
    });
  };

  const chooseTopic = (topicId) => {
    const topic = getSupportTopic(selectedRole, topicId);
    if (!topic) {
      return;
    }

    setPanelMode("conversation");
    setSupportMode("basic");
    appendMessages(
      { role: "user", text: topic.label },
      { role: "assistant", answer: topic.answer, supportMode: "basic" },
    );
  };

  const chooseSuggestedQuestion = (suggestion) => {
    const topic = getSupportTopic(selectedRole, suggestion.topicId);
    if (!topic) {
      return;
    }

    setPanelMode("conversation");
    setSupportMode("basic");
    appendMessages(
      { role: "user", text: suggestion.question },
      { role: "assistant", answer: topic.answer, supportMode: "basic" },
    );
  };

  const handleQuestionSubmit = async (event) => {
    event.preventDefault();
    const submittedQuestion = question.trim();
    if (!submittedQuestion || !selectedRole || isSending) {
      return;
    }

    setQuestion("");
    setPanelMode("conversation");
    setIsSending(true);
    setSupportMode(null);
    appendMessages({ role: "user", text: submittedQuestion });

    const topicIds =
      pageContext?.id === "admin-dashboard"
        ? []
        : [
            ...new Set([
              ...contextualSuggestions.map(({ topicId }) => topicId),
              ...SUPPORT_KNOWLEDGE[selectedRole].map(({ id }) => id),
            ]),
          ];

    const appendBasicResponse = () => {
      setSupportMode("basic");
      appendMessages(
        getBasicSupportMessage(submittedQuestion, selectedRole, pageContext),
      );
    };

    try {
      const { data } = await API.post("granary-support/ask/", {
        question: submittedQuestion,
        role: selectedRole,
        context: pageContext?.id || null,
        topic_ids: topicIds,
      });

      const allowedTopicIds = new Set(
        SUPPORT_KNOWLEDGE[selectedRole].map(({ id }) => id),
      );
      if (
        data?.mode === "ai" &&
        allowedTopicIds.has(data.topic_id) &&
        isVerifiedAnswer(data.answer)
      ) {
        setSupportMode("ai");
        appendMessages({
          role: "assistant",
          answer: data.answer,
          supportMode: "ai",
        });
      } else if (data?.mode === "ai" && data.text === UNKNOWN_RESPONSE) {
        setSupportMode("ai");
        appendMessages({
          role: "assistant",
          text: UNKNOWN_RESPONSE,
          supportMode: "ai",
        });
      } else {
        appendBasicResponse();
      }
    } catch {
      appendBasicResponse();
    } finally {
      setIsSending(false);
    }
  };

  const startAgain = () => {
    setSelectedRole("");
    setPanelMode("roles");
    setQuestion("");
    setSupportMode(null);
    setMessages([
      {
        id: nextMessageId.current++,
        role: "assistant",
        text: WELCOME_MESSAGE,
      },
    ]);
  };

  const closeAssistant = () => {
    setIsOpen(false);
    setIsMinimized(false);
    launcherRef.current?.focus();
  };

  const handleLauncherClick = () => {
    if (!isOpen) {
      setIsOpen(true);
      setIsMinimized(false);
    } else if (isMinimized) {
      setIsMinimized(false);
    } else {
      closeAssistant();
    }
  };

  const minimizeAssistant = () => {
    setIsMinimized(true);
    launcherRef.current?.focus();
  };

  return (
    <div
      className={`granary-assistant${side === "left" ? " granary-assistant--left" : ""}`}
    >
      {isOpen && (
        <section
          id="granary-assistant-panel"
          ref={panelRef}
          tabIndex={-1}
          className={`granary-assistant-panel${isMinimized ? " is-minimized" : ""}`}
          role="dialog"
          aria-labelledby="granary-assistant-title"
          aria-modal="false"
        >
          <header className="granary-assistant-header">
            <div className="granary-assistant-heading">
              <span className="granary-assistant-kicker">WEBSITE SUPPORT</span>
              <h2 id="granary-assistant-title">Granary Assistant</h2>
              {supportMode && (
                <span
                  className={`granary-assistant-mode-indicator granary-assistant-mode-indicator--${supportMode}`}
                  role="status"
                  aria-label={`Support mode: ${supportMode === "ai" ? "AI Support" : "Basic Support"}`}
                >
                  {supportMode === "ai" ? "AI Support" : "Basic Support"}
                </span>
              )}
            </div>
            <div className="granary-assistant-header-actions">
              <button
                type="button"
                className="granary-assistant-header-action granary-assistant-reposition"
                aria-label={`Move Granary Assistant to the ${side === "right" ? "left" : "right"}`}
                title={`Move to ${side === "right" ? "left" : "right"} side`}
                onClick={() =>
                  setSide((currentSide) =>
                    currentSide === "right" ? "left" : "right",
                  )
                }
              >
                <ArrowLeftRight size={17} aria-hidden="true" />
              </button>
              <button
                type="button"
                className="granary-assistant-header-action"
                aria-label={
                  isMinimized
                    ? "Restore Granary Assistant panel"
                    : "Minimize Granary Assistant panel"
                }
                aria-controls="granary-assistant-content"
                aria-expanded={!isMinimized}
                onClick={() =>
                  isMinimized
                    ? setIsMinimized(false)
                    : minimizeAssistant()
                }
              >
                {isMinimized ? (
                  <Maximize2 size={17} aria-hidden="true" />
                ) : (
                  <Minimize2 size={17} aria-hidden="true" />
                )}
              </button>
              <button
                type="button"
                className="granary-assistant-header-action granary-assistant-close"
                aria-label="Close Granary Assistant"
                onClick={closeAssistant}
              >
                <X size={19} aria-hidden="true" />
              </button>
            </div>
          </header>

          <div
            id="granary-assistant-content"
            className="granary-assistant-content"
            hidden={isMinimized}
          >
            {pageContext && (
              <aside
                className="granary-assistant-page-context"
                aria-label="Help for this page"
                data-testid="granary-assistant-page-context"
              >
                <span>Help for this page · {pageContext.label}</span>
                <p>{pageContext.welcomeSuggestion}</p>
              </aside>
            )}

            <div
              ref={conversationRef}
              className="granary-assistant-conversation"
              role="log"
              aria-live="polite"
              aria-relevant="additions text"
              aria-label="Granary Assistant conversation"
            >
              {messages.map((message) => (
                <article
                  className={`granary-assistant-message granary-assistant-message--${message.role}`}
                  key={message.id}
                >
                  <span className="granary-assistant-message-author">
                    {message.role === "user" ? "You" : "Granary Assistant"}
                    {message.role === "assistant" && message.supportMode
                      ? ` · ${message.supportMode === "ai" ? "AI support" : "Basic support"}`
                      : ""}
                  </span>
                  {message.text && <p>{message.text}</p>}
                  {message.answer && (
                    <div className="granary-assistant-answer">
                      <p>{message.answer.intro}</p>
                      <ol>
                        {message.answer.steps.map((step) => (
                          <li key={step}>{step}</li>
                        ))}
                      </ol>
                      {message.answer.note && (
                        <p className="granary-assistant-answer-note">
                          {message.answer.note}
                        </p>
                      )}
                    </div>
                  )}
                </article>
              ))}
              {isSending && (
                <article
                  className="granary-assistant-message granary-assistant-message--assistant granary-assistant-message--pending"
                  role="status"
                >
                  <span className="granary-assistant-message-author">
                    Granary Assistant · Checking support
                  </span>
                  <p>Checking the support guide...</p>
                </article>
              )}
            </div>

            {panelMode === "roles" ? (
              <div className="granary-assistant-roles">
                <p className="granary-assistant-prompt">Choose who you are:</p>
                <button
                  ref={customerRoleRef}
                  type="button"
                  onClick={() => chooseRole("customer")}
                >
                  I&apos;m a Customer
                </button>
                <button type="button" onClick={() => chooseRole("farmer")}>
                  I&apos;m a Farmer
                </button>
              </div>
            ) : (
              <>
                {panelMode === "topics" && (
                  <>
                    {contextualSuggestions.length > 0 && (
                      <section
                        className="granary-assistant-context-suggestions"
                        aria-label="Suggested questions for this page"
                      >
                        <p className="granary-assistant-prompt">
                          Suggested questions:
                        </p>
                        <ul>
                          {contextualSuggestions.map((suggestion) => (
                            <li
                              key={`${suggestion.topicId}-${suggestion.question}`}
                            >
                              <button
                                type="button"
                                onClick={() =>
                                  chooseSuggestedQuestion(suggestion)
                                }
                              >
                                {suggestion.question}
                              </button>
                            </li>
                          ))}
                        </ul>
                      </section>
                    )}
                    <div className="granary-assistant-topics">
                      <p className="granary-assistant-prompt">
                        Choose a support topic:
                      </p>
                      <ul>
                        {orderedTopics.map((topic, index) => (
                          <li key={topic.id}>
                            <button
                              ref={index === 0 ? firstTopicRef : null}
                              type="button"
                              onClick={() => chooseTopic(topic.id)}
                            >
                              {topic.label}
                            </button>
                          </li>
                        ))}
                      </ul>
                    </div>
                  </>
                )}

                <div className="granary-assistant-actions">
                  {panelMode === "conversation" && (
                    <button
                      type="button"
                      className="granary-assistant-back"
                      disabled={isSending}
                      onClick={() => setPanelMode("topics")}
                    >
                      Back to topics
                    </button>
                  )}
                  <button
                    type="button"
                    className="granary-assistant-text-action"
                    disabled={isSending}
                    onClick={() => {
                      setQuestion("");
                      setSelectedRole("");
                      setPanelMode("roles");
                    }}
                  >
                    Change role
                  </button>
                  <button
                    type="button"
                    className="granary-assistant-text-action"
                    disabled={isSending}
                    onClick={startAgain}
                  >
                    Start again
                  </button>
                </div>

                <form
                  className="granary-assistant-composer"
                  aria-label="Ask a support question"
                  onSubmit={handleQuestionSubmit}
                >
                  <label
                    className="granary-assistant-sr-only"
                    htmlFor="granary-assistant-question"
                  >
                    Ask a support question
                  </label>
                  <input
                    ref={questionInputRef}
                    id="granary-assistant-question"
                    type="text"
                    value={question}
                    disabled={isSending}
                    aria-describedby="granary-assistant-privacy-note"
                    onChange={(event) => setQuestion(event.target.value)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" && !event.shiftKey) {
                        event.preventDefault();
                        event.currentTarget.form?.requestSubmit();
                      }
                    }}
                    placeholder={`Ask about ${selectedRole === "customer" ? "customer" : "farmer"} support`}
                    maxLength={500}
                    autoComplete="off"
                  />
                  <button
                    type="submit"
                    aria-label="Send question"
                    disabled={!question.trim() || isSending}
                  >
                    <Send size={17} aria-hidden="true" />
                  </button>
                </form>
                <p
                  id="granary-assistant-privacy-note"
                  className="granary-assistant-privacy-note"
                >
                  Don&apos;t include passwords, OTPs, contact details, or order numbers.
                </p>
              </>
            )}
          </div>
        </section>
      )}

      <button
        ref={launcherRef}
        type="button"
        className="granary-assistant-launcher"
        aria-label={
          !isOpen
            ? "Open Granary Assistant"
            : isMinimized
              ? "Restore Granary Assistant"
              : "Close Granary Assistant"
        }
        aria-controls={isOpen ? "granary-assistant-panel" : undefined}
        aria-expanded={isOpen && !isMinimized}
        onClick={handleLauncherClick}
      >
        {isOpen && !isMinimized ? (
          <X size={23} aria-hidden="true" />
        ) : (
          <MessageCircle size={23} aria-hidden="true" />
        )}
      </button>
    </div>
  );
}

export default GranaryAssistant;
