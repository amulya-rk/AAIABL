"use client";

import { Suspense, useState, useEffect, useRef, useCallback } from "react";
import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import { api, ChatMessage } from "@/lib/api";
import { getStoredUser, setAuthSession, User } from "@/lib/auth";
import {
  Send,
  Bot,
  CheckCircle2,
  FileText,
  PhoneForwarded,
  RefreshCw,
  PlusCircle,
  Lock,
  AlertCircle,
  X
} from "lucide-react";

function CustomerChatInner() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const queryTicketId = searchParams.get("ticket_id");

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [ticketId, setTicketId] = useState<string | null>(null);
  const [ticketStatus, setTicketStatus] = useState<string>("new");
  const [ticketCategory, setTicketCategory] = useState<string>("");
  const [ticketPriority, setTicketPriority] = useState<string>("");
  const [confidence, setConfidence] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [banner, setBanner] = useState<{ type: "error" | "success" | "info"; text: string } | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const syncAuth = () => {
      setUser(getStoredUser());
      setAuthChecked(true);
    };
    syncAuth();
    window.addEventListener("auth-changed", syncAuth);
    return () => window.removeEventListener("auth-changed", syncAuth);
  }, []);

  const loadExistingTicket = useCallback(async (id: string) => {
    setLoadingHistory(true);
    setBanner(null);
    try {
      const detail = await api.getTicketDetail(id);
      setTicketId(detail.id);
      setTicketStatus(detail.status);
      setTicketCategory(detail.category);
      setTicketPriority(detail.priority);
      setConfidence(detail.ai_confidence);
      setMessages(detail.messages || []);
    } catch (err: any) {
      setBanner({ type: "error", text: err.message || `Could not load ticket ${id}` });
    } finally {
      setLoadingHistory(false);
    }
  }, []);

  useEffect(() => {
    if (user && queryTicketId) {
      loadExistingTicket(queryTicketId);
    }
  }, [user, queryTicketId, loadExistingTicket]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const handleDemoCustomerLogin = async () => {
    try {
      const res = await api.login("customer@example.com", "customer123");
      setAuthSession(res.access_token, res.user);
      setUser(res.user);
      setBanner(null);
    } catch (err: any) {
      setBanner({ type: "error", text: err.message || "Demo login failed." });
    }
  };

  const handleNewChat = () => {
    setTicketId(null);
    setTicketStatus("new");
    setTicketCategory("");
    setTicketPriority("");
    setConfidence(null);
    setMessages([]);
    setBanner(null);
    if (queryTicketId) {
      router.replace("/chat");
    }
  };

  const handleSend = async (messageText?: string) => {
    const textToSend = messageText || input;
    if (!textToSend.trim() || loading) return;
    setBanner(null);

    const userMsg: ChatMessage = {
      id: Date.now(),
      ticket_id: ticketId || "Pending",
      sender_type: "customer",
      content: textToSend,
      sources: [],
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMsg]);
    if (!messageText) setInput("");
    setLoading(true);

    try {
      const res = await api.sendChatMessage(textToSend, ticketId || undefined);

      setTicketId(res.ticket_id);
      setTicketStatus(res.status);
      setTicketCategory(res.category);
      setTicketPriority(res.priority);
      setConfidence(res.confidence);

      const aiMsg: ChatMessage = {
        id: Date.now() + 1,
        ticket_id: res.ticket_id,
        sender_type: "ai",
        content: res.reply,
        sources: res.sources || [],
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, aiMsg]);
    } catch (err: any) {
      const errorMsg: ChatMessage = {
        id: Date.now() + 1,
        ticket_id: ticketId || "Error",
        sender_type: "ai",
        content: `Error: ${err.message || "Unable to reach support service."}`,
        sources: [],
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  };

  const handleEscalate = async () => {
    if (!ticketId || loading) return;
    setBanner(null);
    try {
      setLoading(true);
      await api.escalateTicket(ticketId, "Customer requested live specialist intervention.");
      setTicketStatus("escalated");
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now(),
          ticket_id: ticketId,
          sender_type: "ai",
          content: "You have been routed to our human support queue. A support specialist has been assigned to your ticket and will reply shortly.",
          sources: [],
          created_at: new Date().toISOString(),
        },
      ]);
      setBanner({ type: "info", text: "Ticket escalated to human support specialist." });
    } catch (err: any) {
      setBanner({ type: "error", text: `Escalation failed: ${err.message}` });
    } finally {
      setLoading(false);
    }
  };

  const handleConfirmResolution = async () => {
    if (!ticketId || loading) return;
    setBanner(null);
    try {
      await api.updateTicket(ticketId, { status: "closed" });
      setTicketStatus("closed");
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now(),
          ticket_id: ticketId,
          sender_type: "customer",
          content: "Thank you, this issue has been resolved!",
          sources: [],
          created_at: new Date().toISOString(),
        },
        {
          id: Date.now() + 1,
          ticket_id: ticketId,
          sender_type: "ai",
          content: "Ticket closed. Glad we could resolve your problem quickly! Have a great day.",
          sources: [],
          created_at: new Date().toISOString(),
        },
      ]);
      setBanner({ type: "success", text: `Ticket ${ticketId} marked closed.` });
    } catch (err: any) {
      setBanner({ type: "error", text: `Resolution update failed: ${err.message}` });
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case "awaiting_customer_confirmation":
        return "bg-amber-100 text-amber-800 border-amber-300";
      case "resolved":
      case "closed":
        return "bg-emerald-100 text-emerald-800 border-emerald-300";
      case "escalated":
      case "assigned":
      case "in_progress_human":
        return "bg-purple-100 text-purple-800 border-purple-300";
      default:
        return "bg-blue-100 text-blue-800 border-blue-300";
    }
  };

  if (authChecked && !user) {
    return (
      <div className="max-w-lg mx-auto my-12 bg-white p-8 rounded-2xl border border-slate-200 shadow-sm text-center space-y-4">
        <div className="w-12 h-12 rounded-xl bg-blue-100 text-blue-600 flex items-center justify-center mx-auto">
          <Lock className="w-6 h-6" />
        </div>
        <h2 className="text-xl font-bold text-slate-900">Sign in to Start Support Chat</h2>
        <p className="text-sm text-slate-600">
          Authentication ensures your support tickets and order lookups stay private to your account.
        </p>
        {banner && (
          <div className="p-3 rounded-lg bg-rose-50 text-rose-700 text-xs border border-rose-200">
            {banner.text}
          </div>
        )}
        <div className="flex flex-wrap justify-center gap-3 pt-2">
          <button
            onClick={handleDemoCustomerLogin}
            className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold shadow-sm transition"
          >
            Continue as Demo Customer (John)
          </button>
          <Link
            href="/login"
            className="px-4 py-2.5 rounded-xl bg-white hover:bg-slate-50 text-slate-700 border border-slate-300 text-sm font-semibold transition"
          >
            Sign In / Register
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto h-[calc(100vh-10rem)] flex flex-col bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      {/* Ticket Header & Status Bar */}
      <div className="px-4 sm:px-6 py-4 border-b border-slate-200 bg-slate-50/70 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded-xl bg-blue-600 text-white flex items-center justify-center shadow-sm">
            <Bot className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h2 className="font-bold text-slate-900 text-base">Support Assistant</h2>
              {ticketId && (
                <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded bg-slate-200 text-slate-700">
                  {ticketId}
                </span>
              )}
              {ticketCategory && (
                <span className="text-[11px] font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
                  {ticketCategory}
                </span>
              )}
              {ticketPriority && (
                <span className="text-[11px] font-semibold px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200">
                  {ticketPriority}
                </span>
              )}
              {confidence !== null && ticketId && (
                <span className="text-[11px] font-mono font-semibold px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                  {(confidence * 100).toFixed(0)}% conf
                </span>
              )}
            </div>
            <p className="text-xs text-slate-500">Autonomous customer issue resolution & verification</p>
          </div>
        </div>

        {/* Status and Action Buttons */}
        <div className="flex items-center gap-2 flex-wrap">
          {ticketId && (
            <span className={`px-2.5 py-1 text-xs font-semibold rounded-full border ${getStatusColor(ticketStatus)}`}>
              {ticketStatus.replace(/_/g, " ").toUpperCase()}
            </span>
          )}

          {ticketStatus === "awaiting_customer_confirmation" && (
            <button
              onClick={handleConfirmResolution}
              className="inline-flex items-center gap-1.5 px-3 py-1 text-xs font-semibold rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white transition shadow-sm"
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              Confirm Resolution
            </button>
          )}

          {ticketId && !["escalated", "assigned", "in_progress_human", "closed", "resolved"].includes(ticketStatus) && (
            <button
              onClick={handleEscalate}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-3 py-1 text-xs font-medium rounded-lg bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 transition disabled:opacity-50"
            >
              <PhoneForwarded className="w-3.5 h-3.5 text-purple-600" />
              Talk to Human
            </button>
          )}

          {ticketId && (
            <>
              <button
                onClick={() => loadExistingTicket(ticketId)}
                disabled={loadingHistory}
                title="Refresh conversation"
                className="p-1.5 rounded-lg bg-white hover:bg-slate-100 text-slate-600 border border-slate-300 transition"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loadingHistory ? "animate-spin" : ""}`} />
              </button>
              <button
                onClick={handleNewChat}
                className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium rounded-lg bg-white hover:bg-slate-100 text-slate-700 border border-slate-300 transition"
              >
                <PlusCircle className="w-3.5 h-3.5 text-blue-600" />
                <span>New Chat</span>
              </button>
            </>
          )}
        </div>
      </div>

      {/* Inline Banner */}
      {banner && (
        <div
          className={`px-4 py-2 text-xs font-medium flex items-center justify-between border-b ${
            banner.type === "error"
              ? "bg-rose-50 text-rose-700 border-rose-200"
              : banner.type === "success"
              ? "bg-emerald-50 text-emerald-700 border-emerald-200"
              : "bg-blue-50 text-blue-700 border-blue-200"
          }`}
        >
          <span className="flex items-center gap-1.5">
            <AlertCircle className="w-3.5 h-3.5" />
            {banner.text}
          </span>
          <button onClick={() => setBanner(null)} className="p-0.5 hover:opacity-70">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Message Feed */}
      <div className="flex-1 p-6 overflow-y-auto space-y-4">
        {loadingHistory ? (
          <div className="text-center py-12 text-slate-500 text-sm animate-pulse">
            Loading ticket conversation history...
          </div>
        ) : messages.length === 0 ? (
          <div className="text-center py-8 space-y-4">
            <div className="w-16 h-16 bg-blue-50 text-blue-600 rounded-2xl flex items-center justify-center mx-auto shadow-inner">
              <Bot className="w-8 h-8" />
            </div>
            <div className="max-w-md mx-auto space-y-1">
              <h3 className="text-lg font-bold text-slate-800">How can we assist you today?</h3>
              <p className="text-xs text-slate-500">
                Describe your inquiry, order problem, or policy question. The AI agent will check system records, retrieve policies, and resolve it autonomously.
              </p>
            </div>

            {/* Quick Prompts */}
            <div className="max-w-xl mx-auto pt-4 space-y-2 text-left">
              <span className="text-xs font-bold text-slate-400 uppercase tracking-wider block px-1">
                Suggested Scenarios (Section 10 Blueprint):
              </span>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <button
                  onClick={() => handleSend("I made a payment, but my order has not been confirmed. My order is #4821")}
                  className="p-2.5 rounded-xl border border-slate-200 hover:border-blue-400 bg-white hover:bg-blue-50 text-left transition group shadow-sm"
                >
                  <span className="text-xs font-semibold text-slate-800 group-hover:text-blue-700 block">
                    Order #4821 Payment Delay
                  </span>
                  <span className="text-[11px] text-slate-500 block truncate">
                    &quot;Payment made, order unconfirmed...&quot;
                  </span>
                </button>

                <button
                  onClick={() => handleSend("How long does a refund take to appear in my bank account?")}
                  className="p-2.5 rounded-xl border border-slate-200 hover:border-blue-400 bg-white hover:bg-blue-50 text-left transition group shadow-sm"
                >
                  <span className="text-xs font-semibold text-slate-800 group-hover:text-blue-700 block">
                    Refund Processing Timelines
                  </span>
                  <span className="text-[11px] text-slate-500 block truncate">
                    &quot;How long does a refund take?&quot;
                  </span>
                </button>

                <button
                  onClick={() => handleSend("I want a refund for order #4821, the product arrived defective.")}
                  className="p-2.5 rounded-xl border border-slate-200 hover:border-blue-400 bg-white hover:bg-blue-50 text-left transition group shadow-sm"
                >
                  <span className="text-xs font-semibold text-slate-800 group-hover:text-blue-700 block">
                    Request Sensitive Refund
                  </span>
                  <span className="text-[11px] text-slate-500 block truncate">
                    &quot;Trigger supervisor approval queue...&quot;
                  </span>
                </button>

                <button
                  onClick={() => handleSend("It's not working!!")}
                  className="p-2.5 rounded-xl border border-slate-200 hover:border-blue-400 bg-white hover:bg-blue-50 text-left transition group shadow-sm"
                >
                  <span className="text-xs font-semibold text-slate-800 group-hover:text-blue-700 block">
                    Vague Query Clarification
                  </span>
                  <span className="text-[11px] text-slate-500 block truncate">
                    &quot;It&apos;s not working!!&quot;
                  </span>
                </button>
              </div>
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex flex-col ${msg.sender_type === "customer" ? "items-end" : "items-start"}`}
            >
              <div className="flex items-center gap-1.5 mb-1 px-1">
                <span className="text-[11px] font-semibold text-slate-500">
                  {msg.sender_type === "customer"
                    ? (user?.name || "Customer")
                    : msg.sender_type === "human"
                    ? (msg.sender_name || "Support Specialist")
                    : "ResolveAI Agent"}
                </span>
                <span className="text-[10px] text-slate-400">
                  {new Date(msg.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                </span>
              </div>

              <div
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-line shadow-sm ${
                  msg.sender_type === "customer"
                    ? "bg-blue-600 text-white rounded-tr-sm"
                    : msg.sender_type === "human"
                    ? "bg-purple-50 text-purple-900 border border-purple-200 rounded-tl-sm"
                    : "bg-slate-100 text-slate-800 border border-slate-200 rounded-tl-sm"
                }`}
              >
                {msg.content}

                {/* Grounded KB Citations */}
                {msg.sources && msg.sources.length > 0 && (
                  <div className="mt-3 pt-3 border-t border-slate-200/60">
                    <div className="flex items-center gap-1 text-[11px] font-bold text-slate-500 mb-2 uppercase tracking-wider">
                      <FileText className="w-3.5 h-3.5 text-blue-600" />
                      Verified Grounded Sources
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {msg.sources.map((src, i) => (
                        <div
                          key={i}
                          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-white border border-slate-300 text-xs text-slate-700 shadow-sm font-medium"
                        >
                          <span>{src.title}</span>
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-blue-50 text-blue-700 font-bold">
                            {(src.score * 100).toFixed(0)}% match
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))
        )}

        {/* Loading / Thinking Indicator */}
        {loading && (
          <div className="flex items-center space-x-2 text-slate-500 text-xs py-2 px-3 bg-slate-50 rounded-lg max-w-xs animate-pulse">
            <Bot className="w-4 h-4 text-blue-600 animate-spin" />
            <span>Agent planning, retrieving knowledge & deciding actions...</span>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Form */}
      <div className="p-4 border-t border-slate-200 bg-white">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={loading || ticketStatus === "closed"}
            placeholder={
              ticketStatus === "closed"
                ? "This ticket is closed. Click 'New Chat' to start a new request."
                : "Type your question or issue description..."
            }
            className="flex-1 px-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:opacity-50"
          />
          <button
            type="submit"
            disabled={loading || !input.trim() || ticketStatus === "closed"}
            className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl font-semibold text-sm shadow-sm transition disabled:opacity-40 flex items-center gap-1.5"
          >
            <span>Send</span>
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  );
}

export default function CustomerChatPage() {
  return (
    <Suspense
      fallback={
        <div className="text-center py-12 text-slate-500 text-sm animate-pulse">
          Loading Support Chat...
        </div>
      }
    >
      <CustomerChatInner />
    </Suspense>
  );
}
