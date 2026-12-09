import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { seedChats, suggestions } from "../data/seedData.js";
import { createAiResponse } from "../services/aiProvider.js";
import { exportChatAsMarkdown } from "../utils/exportChat.js";
import {
  createChat as createStoredChat,
  deleteChat as deleteStoredChat,
  listChats,
  updateChat
} from "../services/chatApi.js";

const ChatContext = createContext(null);
const LOCAL_CHATS_KEY = "helperai-local-chats";

function createId(prefix) {
  return `${prefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function createMessage(role, content, extra = {}) {
  return {
    id: createId(role),
    role,
    content,
    createdAt: new Date().toISOString(),
    ...extra
  };
}

function createChat(title = "Untitled chat") {
  return {
    id: createId("chat"),
    title,
    messages: [],
    updatedAt: new Date().toISOString()
  };
}

export function ChatProvider({ children }) {
  const [chats, setChats] = useState(seedChats);
  const [activeChatId, setActiveChatId] = useState(seedChats[0]?.id);
  const [isTyping, setIsTyping] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [toast, setToast] = useState(null);
  const [error, setError] = useState(null);
  const abortControllerRef = useRef(null);

  const activeChat = chats.find((chat) => chat.id === activeChatId) ?? chats[0];

  useEffect(() => {
    let mounted = true;

    listChats()
      .then((storedChats) => {
        if (!mounted) {
          return;
        }
        if (storedChats.length) {
          setChats(storedChats);
          setActiveChatId(storedChats[0].id);
        }
      })
      .catch(() => {
        if (mounted) {
          try {
            const storedChats = JSON.parse(localStorage.getItem(LOCAL_CHATS_KEY) || "null");
            if (Array.isArray(storedChats) && storedChats.length) {
              setChats(storedChats);
              setActiveChatId(storedChats[0].id);
            }
          } catch {
            // Keep seed chats if local storage is unavailable or malformed.
          }
          setError("MongoDB is unavailable. Changes are saved locally.");
        }
      })
      .finally(() => {
        if (mounted) {
          setIsLoading(false);
        }
      });

    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    if (!isLoading) {
      try {
        localStorage.setItem(LOCAL_CHATS_KEY, JSON.stringify(chats));
      } catch {
        // The app remains usable when storage is unavailable.
      }
    }
  }, [chats, isLoading]);

  useEffect(() => () => {
    abortControllerRef.current?.abort();
  }, []);

  const showToast = useCallback((message, type = "success") => {
    setToast({ id: Date.now(), message, type });
    window.setTimeout(() => setToast(null), 2600);
  }, []);

  const updateActiveChat = useCallback((updater) => {
    setChats((currentChats) =>
      currentChats.map((chat) => (chat.id === activeChatId ? updater(chat) : chat))
    );
  }, [activeChatId]);

  const streamAssistantMessage = useCallback((fullText) => {
    const assistantId = createId("assistant");
    updateActiveChat((chat) => ({
      ...chat,
      messages: [...chat.messages, createMessage("assistant", "", { id: assistantId, isStreaming: true })],
      updatedAt: new Date().toISOString()
    }));

    let index = 0;
    const interval = window.setInterval(() => {
      index += Math.max(2, Math.floor(fullText.length / 34));
      const nextText = fullText.slice(0, index);

      updateActiveChat((chat) => ({
        ...chat,
        messages: chat.messages.map((message) =>
          message.id === assistantId
            ? { ...message, content: nextText, isStreaming: index < fullText.length }
            : message
        ),
        updatedAt: new Date().toISOString()
      }));

      if (index >= fullText.length) {
        window.clearInterval(interval);
        setIsTyping(false);
      }
    }, 42);
  }, [updateActiveChat]);

  const createStreamingAssistant = useCallback(() => {
    const assistantId = createId("assistant");

    updateActiveChat((chat) => ({
      ...chat,
      messages: [...chat.messages, createMessage("assistant", "", { id: assistantId, isStreaming: true })],
      updatedAt: new Date().toISOString()
    }));

    return {
      append(fullText) {
        updateActiveChat((chat) => ({
          ...chat,
          messages: chat.messages.map((message) =>
            message.id === assistantId ? { ...message, content: fullText, isStreaming: true } : message
          ),
          updatedAt: new Date().toISOString()
        }));
      },
      finish(fullText) {
        updateActiveChat((chat) => ({
          ...chat,
          messages: chat.messages.map((message) =>
            message.id === assistantId ? { ...message, content: fullText, isStreaming: false } : message
          ),
          updatedAt: new Date().toISOString()
        }));
      },
      setSources(sources, retrievedAt) {
        updateActiveChat((chat) => ({
          ...chat,
          messages: chat.messages.map((message) =>
            message.id === assistantId
              ? { ...message, webSearchUsed: true, sources, retrievedAt }
              : message
          ),
          updatedAt: new Date().toISOString()
        }));
      }
    };
  }, [updateActiveChat]);

  const sendMessage = useCallback(async (content) => {
    const trimmed = content.trim();

    if (!trimmed || isTyping) {
      return;
    }

    setError(null);
    const userMessage = createMessage("user", trimmed);
    const title = activeChat?.messages.length === 0 ? trimmed.slice(0, 42) : activeChat?.title;
    updateActiveChat((chat) => ({
      ...chat,
      title: chat.messages.length === 0 ? trimmed.slice(0, 42) : chat.title,
      messages: [...chat.messages, userMessage],
      updatedAt: new Date().toISOString()
    }));
    updateChat(activeChatId, {
      title,
      messages: [...(activeChat?.messages ?? []), userMessage]
    }).catch(() => {});

    setIsTyping(true);
    abortControllerRef.current?.abort();
    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      let assistantStream = null;
      let streamedText = "";
      let sources = [];
      let retrievedAt = null;
      const history = [...(activeChat?.messages ?? [])];
      const response = await createAiResponse(trimmed, false, (token, fullText) => {
        if (!assistantStream) {
          assistantStream = createStreamingAssistant();
          if (sources.length) {
            assistantStream.setSources(sources, retrievedAt);
          }
        }

        streamedText = fullText || `${streamedText}${token}`;
        assistantStream.append(streamedText);
      }, history, controller.signal, (searchSources, searchRetrievedAt) => {
        sources = searchSources;
        retrievedAt = searchRetrievedAt || null;
        assistantStream?.setSources(sources, retrievedAt);
      });

      if (assistantStream) {
        assistantStream.finish(response || streamedText);
        setIsTyping(false);
      } else {
        streamAssistantMessage(response);
      }
      const assistantMessage = createMessage(
        "assistant",
        response || streamedText,
        sources.length ? { webSearchUsed: true, sources, retrievedAt } : {}
      );
      updateChat(activeChatId, {
        title,
        messages: [...(activeChat?.messages ?? []), userMessage, assistantMessage]
      }).catch(() => {});
    } catch (err) {
      setIsTyping(false);
      if (err.name === "AbortError") {
        return;
      }
      setError(err.message || "The assistant could not answer. Please try again.");
      showToast("Something went wrong", "error");
    } finally {
      if (abortControllerRef.current === controller) {
        abortControllerRef.current = null;
      }
    }
  }, [activeChat, activeChatId, createStreamingAssistant, isTyping, showToast, streamAssistantMessage, updateActiveChat]);

  const startNewChat = useCallback(async () => {
    try {
      const newChat = await createStoredChat("New conversation");
      setChats((currentChats) => [newChat, ...currentChats]);
      setActiveChatId(newChat.id);
      showToast("New chat created");
    } catch (err) {
      const newChat = createChat("New conversation");
      setChats((currentChats) => [newChat, ...currentChats]);
      setActiveChatId(newChat.id);
      setError(err.message);
      showToast("Created locally; MongoDB is unavailable", "error");
    }
  }, [showToast]);

  const clearActiveChat = useCallback(() => {
    updateActiveChat((chat) => ({ ...chat, messages: [], title: "New conversation" }));
    updateChat(activeChatId, { messages: [], title: "New conversation" }).catch(() => {});
    showToast("Chat cleared");
  }, [activeChatId, showToast, updateActiveChat]);

  const deleteChat = useCallback((chatId) => {
    setChats((currentChats) => {
      const nextChats = currentChats.filter((chat) => chat.id !== chatId);
      if (chatId === activeChatId) {
        setActiveChatId(nextChats[0]?.id);
      }
      return nextChats.length ? nextChats : [createChat("New conversation")];
    });
    deleteStoredChat(chatId).catch(() => {});
    showToast("Chat deleted");
  }, [activeChatId, showToast]);

  const copyMessage = useCallback(async (content) => {
    await navigator.clipboard.writeText(content);
    showToast("Copied to clipboard");
  }, [showToast]);

  const saveAnswerFeedback = useCallback(async (messageId, feedback) => {
    if (!activeChat) {
      return false;
    }

    const submittedAt = new Date().toISOString();
    const messages = activeChat.messages.map((message) =>
      message.id === messageId
        ? { ...message, feedback: { ...feedback, submittedAt } }
        : message
    );
    updateActiveChat((chat) => ({ ...chat, messages, updatedAt: submittedAt }));

    try {
      await updateChat(activeChatId, { title: activeChat.title, messages });
      showToast("Feedback saved with this conversation");
      return true;
    } catch {
      showToast("Feedback saved on this device", "error");
      return true;
    }
  }, [activeChat, activeChatId, showToast, updateActiveChat]);

  const exportActiveChat = useCallback(() => {
    if (!activeChat) {
      return;
    }

    exportChatAsMarkdown(activeChat);
    showToast("Chat exported");
  }, [activeChat, showToast]);

  const regenerateLastResponse = useCallback(async () => {
    const lastUserMessage = [...(activeChat?.messages ?? [])].reverse().find((message) => message.role === "user");

    if (!lastUserMessage || isTyping) {
      showToast("No user message to regenerate", "error");
      return;
    }

    const baseMessages = (activeChat?.messages ?? []).filter((message, index, messages) => {
      const isLastAssistant = message.role === "assistant" && index === messages.length - 1;
      return !isLastAssistant;
    });

    updateActiveChat((chat) => ({
      ...chat,
      messages: baseMessages
    }));

    setIsTyping(true);
    abortControllerRef.current?.abort();
    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      let assistantStream = null;
      let streamedText = "";
      let sources = [];
      let retrievedAt = null;
      const history = baseMessages.filter((message) => message.role !== "assistant");
      const response = await createAiResponse(lastUserMessage.content, true, (token, fullText) => {
        if (!assistantStream) {
          assistantStream = createStreamingAssistant();
          if (sources.length) {
            assistantStream.setSources(sources, retrievedAt);
          }
        }

        streamedText = fullText || `${streamedText}${token}`;
        assistantStream.append(streamedText);
      }, history, controller.signal, (searchSources, searchRetrievedAt) => {
        sources = searchSources;
        retrievedAt = searchRetrievedAt || null;
        assistantStream?.setSources(sources, retrievedAt);
      });

      if (assistantStream) {
        assistantStream.finish(response || streamedText);
        setIsTyping(false);
      } else {
        streamAssistantMessage(response);
      }
      const assistantMessage = createMessage(
        "assistant",
        response || streamedText,
        sources.length ? { webSearchUsed: true, sources, retrievedAt } : {}
      );
      updateChat(activeChatId, {
        title: activeChat.title,
        messages: [...baseMessages, assistantMessage]
      }).catch(() => {});
    } catch (err) {
      setIsTyping(false);
      if (err.name === "AbortError") {
        return;
      }
      setError(err.message || "The assistant could not regenerate. Please try again.");
      showToast("Something went wrong", "error");
    } finally {
      if (abortControllerRef.current === controller) {
        abortControllerRef.current = null;
      }
    }
  }, [activeChat, activeChatId, createStreamingAssistant, isTyping, showToast, streamAssistantMessage, updateActiveChat]);

  const stopGeneration = useCallback(() => {
    if (!abortControllerRef.current) {
      return;
    }
    abortControllerRef.current.abort();
    setIsTyping(false);
    updateActiveChat((chat) => ({
      ...chat,
      messages: chat.messages.map((message) =>
        message.isStreaming ? { ...message, isStreaming: false } : message
      )
    }));
    showToast("Generation stopped", "success");
  }, [showToast, updateActiveChat]);

  const selectChat = useCallback((chatId) => {
    abortControllerRef.current?.abort();
    abortControllerRef.current = null;
    setIsTyping(false);
    setActiveChatId(chatId);
  }, []);

  const value = useMemo(() => ({
    activeChat,
    activeChatId,
    chats,
    clearActiveChat,
    copyMessage,
    deleteChat,
    error,
    exportActiveChat,
    isLoading,
    isTyping,
    regenerateLastResponse,
    saveAnswerFeedback,
    sendMessage,
    setActiveChatId: selectChat,
    showToast,
    startNewChat,
    stopGeneration,
    suggestions,
    toast
  }), [
    activeChat,
    activeChatId,
    chats,
    clearActiveChat,
    copyMessage,
    deleteChat,
    error,
    exportActiveChat,
    isLoading,
    isTyping,
    regenerateLastResponse,
    saveAnswerFeedback,
    sendMessage,
    showToast,
    startNewChat,
    stopGeneration,
    selectChat,
    toast
  ]);

  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

export function useChat() {
  const context = useContext(ChatContext);

  if (!context) {
    throw new Error("useChat must be used within ChatProvider");
  }

  return context;
}
