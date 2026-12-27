"use client";

import { useEffect, useState } from "react";
import LiveCartPanel from "../../components/LiveCartPanel";
import Navbar from "../../components/Navbar";
import { getCart, streamChat } from "../../lib/api";
import { useRequireAuth } from "../../lib/useRequireAuth";
import { useVoiceChat, type VoiceLang } from "../../lib/useVoiceChat";
import type {
  Cart,
  ChatMessage,
  Order,
  ToolEvent,
} from "../../lib/types";

const SUGGESTIONS = [
  "Find top-rated South Indian restaurants in my city",
  "Show me veg dishes under ₹350",
  "Add 1 Mysore Masala Dosa and preview my order",
];

export default function ChatPage() {
  const { profile, loading: authLoading, error: authError } = useRequireAuth();
  const [cart, setCart] = useState<Cart | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [placedOrder, setPlacedOrder] = useState<Order | null>(null);

  const {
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
  } = useVoiceChat((transcript) => {
    setInput((prev) => (prev.trim() ? `${prev.trim()} ${transcript}` : transcript));
  });

  useEffect(() => {
    if (!profile) return;
    getCart()
      .then(setCart)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load cart"));
  }, [profile]);

  if (authLoading) {
    return (
      <div className="min-h-screen bg-stone-50 text-stone-900">
        <Navbar />
        <main className="mx-auto max-w-6xl px-4 py-12 text-sm text-stone-500">
          Verifying session...
        </main>
      </div>
    );
  }

  if (authError) {
    return (
      <div className="min-h-screen bg-stone-50 text-stone-900">
        <Navbar />
        <main className="mx-auto max-w-6xl px-4 py-12 text-sm text-red-700">
          {authError}
        </main>
      </div>
    );
  }

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || streaming) return;
    stopSpeaking();
    setInput("");
    setError(null);
    setStreaming(true);

    const userMsg: ChatMessage = {
      id: `u-${crypto.randomUUID()}`,
      role: "user",
      content: trimmed,
    };
    const assistantId = `a-${crypto.randomUUID()}`;
    const tools: ToolEvent[] = [];

    setMessages((prev) => [
      ...prev,
      userMsg,
      { id: assistantId, role: "assistant", content: "", tools: [] },
    ]);

    try {
      await streamChat(trimmed, sessionId, (ev) => {
        if (ev.type === "session" && typeof ev.session_id === "string") {
          setSessionId(ev.session_id);
        } else if (ev.type === "tool_call" || ev.type === "tool_result") {
          tools.push(ev as unknown as ToolEvent);
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, tools: [...tools] } : m))
          );
        } else if (ev.type === "assistant_message") {
          const replyText = String(ev.content || "");
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, content: replyText } : m
            )
          );
          if (autoSpeak && replyText) {
            feedStreamText(assistantId, replyText, true);
          }
        } else if (ev.type === "error") {
          setError(String(ev.message || "Agent error"));
        }
      });
      const latestCart = await getCart();
      setCart(latestCart);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Chat request failed");
    } finally {
      setStreaming(false);
    }
  };

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      <Navbar />
      <main className="mx-auto grid max-w-6xl gap-6 px-4 py-6 lg:grid-cols-3">
        <section className="flex h-[78vh] flex-col rounded-2xl border border-stone-200 bg-white shadow-sm lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-100 px-5 py-3.5">
            <div>
              <h1 className="text-base font-semibold">Ask Twiggy Genie</h1>
              <p className="text-xs text-stone-500">
                Powered by Gemini + Streamable HTTP MCP
              </p>
            </div>
            <div className="flex items-center gap-3 text-xs">
              <select
                aria-label="Voice language"
                value={lang}
                onChange={(e) => setLang(e.target.value as VoiceLang)}
                className="rounded-lg border border-stone-200 bg-white px-2 py-1 text-xs text-stone-700"
              >
                <option value="en-IN">English (IN)</option>
                <option value="hi-IN">Hindi (IN)</option>
              </select>
              <label className="flex cursor-pointer items-center gap-1.5 text-stone-600">
                <input
                  type="checkbox"
                  checked={autoSpeak}
                  onChange={(e) => {
                    setAutoSpeak(e.target.checked);
                    if (!e.target.checked) stopSpeaking();
                  }}
                />
                <span>Auto-speak</span>
              </label>
            </div>
          </div>

          {placedOrder && (
            <div className="mx-4 mt-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
              Order placed! ID: <span className="font-mono font-semibold">{placedOrder.id}</span> (Status: {placedOrder.status})
            </div>
          )}

          {(error || voiceError) && (
            <div className="mx-4 mt-3 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              {error || voiceError}
            </div>
          )}

          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {messages.length === 0 && (
              <div className="space-y-3 py-8 text-center">
                <p className="text-sm text-stone-600">
                  Try a request to search menus, build your cart, and preview your order:
                </p>
                <div className="flex flex-wrap justify-center gap-2">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s}
                      onClick={() => sendMessage(s)}
                      className="rounded-full border border-stone-200 bg-stone-50 px-3.5 py-1.5 text-xs font-medium text-stone-700 hover:border-orange-300 hover:bg-orange-50"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((m) => (
              <div
                key={m.id}
                className={`flex flex-col ${
                  m.role === "user" ? "items-end" : "items-start"
                }`}
              >
                {m.tools && m.tools.length > 0 && (
                  <div className="mb-1.5 w-full max-w-xl space-y-1">
                    {m.tools.map((t, idx) => (
                      <div
                        key={idx}
                        className="rounded-lg border border-stone-200 bg-stone-50 px-3 py-1.5 text-xs text-stone-600"
                      >
                        <span className="font-mono font-semibold text-stone-800">
                          {t.tool}
                        </span>{" "}
                        <span
                          className={`ml-1 rounded px-1.5 py-0.5 text-[10px] font-medium ${
                            t.status === "ok"
                              ? "bg-emerald-100 text-emerald-800"
                              : t.status === "error"
                              ? "bg-red-100 text-red-800"
                              : "bg-amber-100 text-amber-800"
                          }`}
                        >
                          {t.status}
                        </span>
                        {t.summary && (
                          <p className="mt-0.5 truncate text-[11px] text-stone-500">
                            {t.summary}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                <div
                  className={`max-w-xl rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap ${
                    m.role === "user"
                      ? "bg-orange-600 text-white"
                      : "bg-stone-100 text-stone-900"
                  }`}
                >
                  {m.content || (streaming && m.role === "assistant" ? "Thinking..." : "")}
                </div>
                {m.role === "assistant" && m.content && (
                  <div className="mt-1 flex items-center gap-2">
                    {speakingId === m.id ? (
                      <button
                        type="button"
                        onClick={stopSpeaking}
                        className="rounded-md border border-stone-200 bg-white px-2 py-0.5 text-[11px] font-medium text-red-600 hover:bg-stone-50"
                      >
                        Stop
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => speak(m.id, m.content)}
                        className="rounded-md border border-stone-200 bg-white px-2 py-0.5 text-[11px] font-medium text-stone-600 hover:bg-stone-50"
                      >
                        Speak
                      </button>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void sendMessage(input);
            }}
            className="flex gap-2 border-t border-stone-100 p-3"
          >
            <button
              type="button"
              onClick={startListening}
              disabled={streaming}
              title={listening ? "Stop listening" : "Speak message"}
              className={`rounded-xl border px-3.5 py-2 text-xs font-semibold transition-colors ${
                listening
                  ? "border-red-300 bg-red-50 text-red-700"
                  : "border-stone-200 bg-stone-50 text-stone-700 hover:bg-stone-100"
              } disabled:opacity-50`}
            >
              {listening ? "Listening..." : "Mic"}
            </button>
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask Genie for food, edit your cart, or confirm..."
              disabled={streaming}
              className="flex-1 rounded-xl border border-stone-200 px-3.5 py-2 text-sm focus:border-orange-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={streaming || !input.trim()}
              className="rounded-xl bg-orange-600 px-5 py-2 text-sm font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
            >
              {streaming ? "..." : "Send"}
            </button>
          </form>
        </section>

        <LiveCartPanel
          cart={cart}
          profile={profile}
          onCartChange={setCart}
          onOrderPlaced={setPlacedOrder}
        />
      </main>
    </div>
  );
}
