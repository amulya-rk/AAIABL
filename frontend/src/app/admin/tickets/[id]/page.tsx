"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { api, TicketDetail } from "@/lib/api";
import AgentTraceTimeline from "@/components/AgentTraceTimeline";
import {
  ArrowLeft,
  Bot,
  User as UserIcon,
  Send,
  RefreshCw,
  PhoneForwarded,
  CheckCircle2,
  FileText,
  ShieldAlert,
  Clock
} from "lucide-react";

export default function TicketDetailPage() {
  const params = useParams();
  const router = useRouter();
  const ticketId = params.id as string;

  const [ticket, setTicket] = useState<TicketDetail | null>(null);
  const [replyText, setReplyText] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [statusVal, setStatusVal] = useState("");
  const [priorityVal, setPriorityVal] = useState("");

  useEffect(() => {
    if (ticketId) {
      loadTicket();
    }
  }, [ticketId]);

  const loadTicket = async () => {
    setLoading(true);
    try {
      const data = await api.getTicketDetail(ticketId);
      setTicket(data);
      setStatusVal(data.status);
      setPriorityVal(data.priority);
    } catch (err) {
      console.error("Failed to load ticket detail:", err);
    } finally {
      setLoading(false);
    }
  };

  const handleSendReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!replyText.trim() || submitting) return;
    setSubmitting(true);
    try {
      await api.replyToTicket(ticketId, replyText);
      setReplyText("");
      await loadTicket();
    } catch (err: any) {
      alert(`Failed to send reply: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  const handleUpdateAttributes = async () => {
    try {
      await api.updateTicket(ticketId, {
        status: statusVal,
        priority: priorityVal as any,
      });
      alert("Ticket attributes updated successfully.");
      await loadTicket();
    } catch (err: any) {
      alert(`Update failed: ${err.message}`);
    }
  };

  const handleRerunAgent = async () => {
    try {
      setSubmitting(true);
      await api.rerunAgentWorkflow(ticketId);
      alert("Autonomous agent workflow re-executed for ticket.");
      await loadTicket();
    } catch (err: any) {
      alert(`Re-run failed: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="text-center py-20 text-slate-500 text-sm animate-pulse">
        Loading ticket detail and agent execution trace...
      </div>
    );
  }

  if (!ticket) {
    return (
      <div className="text-center py-20 space-y-3">
        <p className="text-slate-700 font-bold">Ticket not found.</p>
        <Link href="/admin" className="text-blue-600 hover:underline text-xs">
          Return to Admin Dashboard
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center space-x-3">
          <Link
            href="/admin"
            className="p-2 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-slate-600 transition"
          >
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-sm font-bold text-blue-600">{ticket.id}</span>
              <h1 className="text-xl font-bold text-slate-900">{ticket.subject}</h1>
            </div>
            <p className="text-xs text-slate-500">
              Customer: {ticket.customer_name} ({ticket.customer_email}) • Opened:{" "}
              {new Date(ticket.created_at).toLocaleString()}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleRerunAgent}
            disabled={submitting}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${submitting ? "animate-spin" : ""}`} />
            <span>Re-Run Agent</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Messages & Staff Reply Box */}
        <div className="lg:col-span-2 space-y-6">
          {/* Conversation Stream */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xs overflow-hidden flex flex-col h-[520px]">
            <div className="px-6 py-3.5 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
              <h3 className="font-bold text-slate-800 text-xs uppercase tracking-wider">
                Conversation History ({ticket.messages.length} messages)
              </h3>
              <span className="text-xs text-slate-500">
                AI Confidence: <strong className="text-slate-800">{(ticket.ai_confidence * 100).toFixed(0)}%</strong>
              </span>
            </div>

            <div className="flex-1 p-6 overflow-y-auto space-y-4">
              {ticket.messages.map((m) => (
                <div
                  key={m.id}
                  className={`flex flex-col ${m.sender_type === "customer" ? "items-start" : "items-end"}`}
                >
                  <div className="flex items-center gap-1.5 mb-1 px-1">
                    <span className="text-[11px] font-semibold text-slate-500">
                      {m.sender_type === "customer"
                        ? (ticket.customer_name || "Customer")
                        : m.sender_type === "human"
                        ? (m.sender_name || "Human Support Specialist")
                        : "ResolveAI Autonomous Agent"}
                    </span>
                    <span className="text-[10px] text-slate-400">
                      {new Date(m.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                    </span>
                  </div>

                  <div
                    className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-line shadow-2xs ${
                      m.sender_type === "customer"
                        ? "bg-slate-100 text-slate-800 border border-slate-200 rounded-tl-xs"
                        : m.sender_type === "human"
                        ? "bg-purple-600 text-white rounded-tr-xs"
                        : "bg-blue-50 text-blue-900 border border-blue-200 rounded-tr-xs"
                    }`}
                  >
                    {m.content}

                    {m.sources && m.sources.length > 0 && (
                      <div className="mt-2.5 pt-2.5 border-t border-blue-200/50">
                        <span className="text-[10px] font-bold text-blue-700 block mb-1">
                          Cited Documents:
                        </span>
                        <div className="flex flex-wrap gap-1">
                          {m.sources.map((s, idx) => (
                            <span
                              key={idx}
                              className="px-2 py-0.5 rounded bg-white text-[11px] text-slate-700 font-medium border border-blue-200"
                            >
                              {s.title} ({(s.score * 100).toFixed(0)}%)
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>

            {/* Human Reply Box */}
            <div className="p-4 border-t border-slate-200 bg-slate-50/50">
              <form onSubmit={handleSendReply} className="flex gap-2">
                <input
                  type="text"
                  value={replyText}
                  onChange={(e) => setReplyText(e.target.value)}
                  disabled={submitting}
                  placeholder="Send reply to customer as support specialist..."
                  className="flex-1 px-4 py-2 border border-slate-300 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                />
                <button
                  type="submit"
                  disabled={submitting || !replyText.trim()}
                  className="px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-xl font-semibold text-sm shadow-sm transition disabled:opacity-50 flex items-center gap-1.5"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>Reply</span>
                </button>
              </form>
            </div>
          </div>
        </div>

        {/* Right Column: AI Metadata & Agent Activity Timeline */}
        <div className="space-y-6">
          {/* Metadata & Controls Card */}
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs space-y-4">
            <h3 className="font-bold text-slate-800 text-xs uppercase tracking-wider">
              Ticket Metadata & Triage
            </h3>

            <div className="space-y-3 text-xs">
              <div className="flex justify-between items-center py-1 border-b border-slate-100">
                <span className="text-slate-500">Category:</span>
                <span className="font-semibold text-slate-900 px-2 py-0.5 rounded bg-slate-100">{ticket.category}</span>
              </div>
              <div className="flex justify-between items-center py-1 border-b border-slate-100">
                <span className="text-slate-500">Extracted Intent:</span>
                <span className="font-mono text-slate-800">{ticket.intent || "general_inquiry"}</span>
              </div>
              <div className="flex justify-between items-center py-1 border-b border-slate-100">
                <span className="text-slate-500">Customer Sentiment:</span>
                <span className="font-semibold capitalize text-slate-800">{ticket.sentiment || "neutral"}</span>
              </div>
              <div className="flex justify-between items-center py-1 border-b border-slate-100">
                <span className="text-slate-500">Resolved By:</span>
                <span className="font-bold uppercase text-slate-800">{ticket.resolved_by || "Pending"}</span>
              </div>
            </div>

            {/* Quick Update Dropdowns */}
            <div className="pt-2 space-y-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">Status</label>
                <select
                  value={statusVal}
                  onChange={(e) => setStatusVal(e.target.value)}
                  className="w-full px-3 py-1.5 border border-slate-300 rounded-lg text-xs bg-white text-slate-800"
                >
                  <option value="new">New</option>
                  <option value="in_progress_ai">In Progress (AI)</option>
                  <option value="awaiting_customer_confirmation">Awaiting Confirmation</option>
                  <option value="escalated">Escalated</option>
                  <option value="assigned">Assigned</option>
                  <option value="in_progress_human">In Progress (Human)</option>
                  <option value="resolved">Resolved</option>
                  <option value="closed">Closed</option>
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">Priority</label>
                <select
                  value={priorityVal}
                  onChange={(e) => setPriorityVal(e.target.value)}
                  className="w-full px-3 py-1.5 border border-slate-300 rounded-lg text-xs bg-white text-slate-800"
                >
                  <option value="Low">Low</option>
                  <option value="Medium">Medium</option>
                  <option value="High">High</option>
                  <option value="Urgent">Urgent</option>
                </select>
              </div>

              <button
                onClick={handleUpdateAttributes}
                className="w-full py-2 bg-slate-800 hover:bg-slate-900 text-white rounded-lg text-xs font-semibold transition"
              >
                Save Attributes
              </button>
            </div>
          </div>

          {/* Agent Activity Trace Timeline */}
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs">
            <AgentTraceTimeline logs={ticket.agent_logs} />
          </div>
        </div>
      </div>
    </div>
  );
}
