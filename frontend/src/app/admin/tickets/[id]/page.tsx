"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { api, TicketDetail, StaffUser } from "@/lib/api";
import { getStoredUser, User } from "@/lib/auth";
import AgentTraceTimeline from "@/components/AgentTraceTimeline";
import {
  ArrowLeft,
  Send,
  RefreshCw,
  PhoneForwarded,
  ShieldCheck,
  ShieldAlert,
  UserPlus,
  AlertCircle,
  X
} from "lucide-react";

export default function TicketDetailPage() {
  const params = useParams();
  const ticketId = params.id as string;

  const [ticket, setTicket] = useState<TicketDetail | null>(null);
  const [staffList, setStaffList] = useState<StaffUser[]>([]);
  const [selectedAssignee, setSelectedAssignee] = useState("");
  const [replyText, setReplyText] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [statusVal, setStatusVal] = useState("");
  const [priorityVal, setPriorityVal] = useState("");
  const [banner, setBanner] = useState<{ type: "error" | "success"; text: string } | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [authChecked, setAuthChecked] = useState(false);

  useEffect(() => {
    const syncAuth = () => {
      setUser(getStoredUser());
      setAuthChecked(true);
    };
    syncAuth();
    window.addEventListener("auth-changed", syncAuth);
    return () => window.removeEventListener("auth-changed", syncAuth);
  }, []);

  const isStaff = user && (user.role === "agent" || user.role === "admin");

  const loadTicket = useCallback(async () => {
    if (!ticketId || !isStaff) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [data, staff] = await Promise.all([
        api.getTicketDetail(ticketId),
        api.listStaff().catch(() => [] as StaffUser[]),
      ]);
      setTicket(data);
      setStatusVal(data.status);
      setPriorityVal(data.priority);
      setStaffList(staff);
      const activeAssign = data.assignments?.find((a) => a.status === "active");
      if (activeAssign) {
        setSelectedAssignee(activeAssign.assigned_to);
      } else if (staff.length > 0 && !selectedAssignee) {
        setSelectedAssignee(staff[0].id);
      }
    } catch (err: any) {
      setBanner({ type: "error", text: err.message || "Failed to load ticket detail." });
    } finally {
      setLoading(false);
    }
  }, [ticketId, isStaff, selectedAssignee]);

  useEffect(() => {
    if (authChecked) {
      loadTicket();
    }
  }, [authChecked, loadTicket]);

  const handleSendReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!replyText.trim() || submitting) return;
    setSubmitting(true);
    setBanner(null);
    try {
      await api.replyToTicket(ticketId, replyText);
      setReplyText("");
      await loadTicket();
    } catch (err: any) {
      setBanner({ type: "error", text: `Failed to send reply: ${err.message}` });
    } finally {
      setSubmitting(false);
    }
  };

  const handleUpdateAttributes = async () => {
    setBanner(null);
    try {
      await api.updateTicket(ticketId, {
        status: statusVal,
        priority: priorityVal as any,
      });
      setBanner({ type: "success", text: "Ticket attributes updated." });
      await loadTicket();
    } catch (err: any) {
      setBanner({ type: "error", text: `Update failed: ${err.message}` });
    }
  };

  const handleAssign = async () => {
    if (!selectedAssignee) return;
    setBanner(null);
    setSubmitting(true);
    try {
      const res = await api.assignTicket(ticketId, selectedAssignee, "Assigned via Admin Ticket Detail");
      setBanner({ type: "success", text: `Ticket assigned to ${res.assignee_name}.` });
      await loadTicket();
    } catch (err: any) {
      setBanner({ type: "error", text: `Assignment failed: ${err.message}` });
    } finally {
      setSubmitting(false);
    }
  };

  const handleEscalate = async () => {
    setBanner(null);
    setSubmitting(true);
    try {
      await api.escalateTicket(ticketId, "Manually escalated by support staff.");
      setBanner({ type: "success", text: "Ticket escalated for specialist review." });
      await loadTicket();
    } catch (err: any) {
      setBanner({ type: "error", text: `Escalation failed: ${err.message}` });
    } finally {
      setSubmitting(false);
    }
  };

  const handleRerunAgent = async () => {
    setBanner(null);
    try {
      setSubmitting(true);
      await api.rerunAgentWorkflow(ticketId);
      setBanner({ type: "success", text: "Autonomous agent workflow re-executed." });
      await loadTicket();
    } catch (err: any) {
      setBanner({ type: "error", text: `Re-run failed: ${err.message}` });
    } finally {
      setSubmitting(false);
    }
  };

  const handleApprovalDecision = async (approvalId: number, decision: "approve" | "reject") => {
    setBanner(null);
    setSubmitting(true);
    try {
      await api.decideApproval(approvalId, decision, `${decision.toUpperCase()} from ticket detail`);
      setBanner({ type: "success", text: `Approval #${approvalId} ${decision}d.` });
      await loadTicket();
    } catch (err: any) {
      setBanner({ type: "error", text: `Approval decision failed: ${err.message}` });
    } finally {
      setSubmitting(false);
    }
  };

  if (authChecked && !isStaff) {
    return (
      <div className="max-w-lg mx-auto my-12 bg-white p-8 rounded-2xl border border-slate-200 shadow-sm text-center space-y-3">
        <ShieldAlert className="w-10 h-10 text-amber-600 mx-auto" />
        <h2 className="text-lg font-bold text-slate-900">Staff Authorization Required</h2>
        <p className="text-xs text-slate-600">Sign in as a support agent or admin to inspect ticket traces.</p>
        <Link href="/login" className="inline-block px-4 py-2 bg-blue-600 text-white rounded-lg text-xs font-semibold">
          Go to Login
        </Link>
      </div>
    );
  }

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
            <div className="flex items-center gap-2 flex-wrap">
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
          {ticket.status !== "escalated" && ticket.status !== "closed" && (
            <button
              onClick={handleEscalate}
              disabled={submitting}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-purple-50 hover:bg-purple-100 text-purple-700 border border-purple-200 text-xs font-semibold transition"
            >
              <PhoneForwarded className="w-3.5 h-3.5" />
              <span>Escalate</span>
            </button>
          )}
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

      {banner && (
        <div
          className={`px-4 py-2.5 rounded-xl text-xs font-medium flex items-center justify-between border ${
            banner.type === "error"
              ? "bg-rose-50 text-rose-700 border-rose-200"
              : "bg-emerald-50 text-emerald-700 border-emerald-200"
          }`}
        >
          <span className="flex items-center gap-1.5">
            <AlertCircle className="w-4 h-4" />
            {banner.text}
          </span>
          <button onClick={() => setBanner(null)}>
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Messages, Staff Reply Box & Approvals */}
        <div className="lg:col-span-2 space-y-6">
          {/* Conversation Stream */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col h-[520px]">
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
                    className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-line shadow-sm ${
                      m.sender_type === "customer"
                        ? "bg-slate-100 text-slate-800 border border-slate-200 rounded-tl-sm"
                        : m.sender_type === "human"
                        ? "bg-purple-600 text-white rounded-tr-sm"
                        : "bg-blue-50 text-blue-900 border border-blue-200 rounded-tr-sm"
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

          {/* Pending & Historical Sensitive Approvals */}
          {ticket.approvals && ticket.approvals.length > 0 && (
            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-3">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-amber-600" />
                <h3 className="font-bold text-slate-800 text-xs uppercase tracking-wider">
                  Sensitive Action Approvals ({ticket.approvals.length})
                </h3>
              </div>
              <div className="space-y-2">
                {ticket.approvals.map((appr) => (
                  <div key={appr.id} className="p-3 rounded-xl border border-slate-200 bg-slate-50 flex flex-wrap items-center justify-between gap-3">
                    <div className="text-xs space-y-0.5">
                      <div className="font-bold text-slate-800 uppercase">
                        #{appr.id} • {appr.action.replace(/_/g, " ")}
                      </div>
                      <div className="font-mono text-[11px] text-slate-600">
                        {appr.details.order_number ? `Order #${appr.details.order_number}` : ""}
                        {appr.details.amount ? ` • $${Number(appr.details.amount).toFixed(2)}` : ""}
                      </div>
                    </div>
                    {appr.status === "pending" ? (
                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => handleApprovalDecision(appr.id, "approve")}
                          disabled={submitting}
                          className="px-3 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                        >
                          Approve
                        </button>
                        <button
                          onClick={() => handleApprovalDecision(appr.id, "reject")}
                          disabled={submitting}
                          className="px-3 py-1 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold"
                        >
                          Reject
                        </button>
                      </div>
                    ) : (
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-xs font-bold uppercase ${
                          appr.status === "approved"
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-rose-100 text-rose-800"
                        }`}
                      >
                        {appr.status}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right Column: AI Metadata, Assignment & Agent Activity Timeline */}
        <div className="space-y-6">
          {/* Metadata & Controls Card */}
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-4">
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
                <span className="text-slate-500">Assigned To:</span>
                <span className="font-semibold text-slate-800">{ticket.assigned_to_name || "Unassigned"}</span>
              </div>
              <div className="flex justify-between items-center py-1 border-b border-slate-100">
                <span className="text-slate-500">Resolved By:</span>
                <span className="font-bold uppercase text-slate-800">{ticket.resolved_by || "Pending"}</span>
              </div>
            </div>

            {/* Assign Staff Control */}
            {staffList.length > 0 && (
              <div className="pt-2 border-t border-slate-100 space-y-2">
                <label className="block text-[11px] font-semibold text-slate-600">Assign Specialist</label>
                <div className="flex gap-2">
                  <select
                    value={selectedAssignee}
                    onChange={(e) => setSelectedAssignee(e.target.value)}
                    className="flex-1 px-2.5 py-1.5 border border-slate-300 rounded-lg text-xs bg-white text-slate-800"
                  >
                    {staffList.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name} ({s.role})
                      </option>
                    ))}
                  </select>
                  <button
                    onClick={handleAssign}
                    disabled={submitting || !selectedAssignee}
                    className="inline-flex items-center gap-1 px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-semibold transition disabled:opacity-50"
                  >
                    <UserPlus className="w-3.5 h-3.5" />
                    <span>Assign</span>
                  </button>
                </div>
              </div>
            )}

            {/* Quick Update Dropdowns */}
            <div className="pt-2 border-t border-slate-100 space-y-3">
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
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
            <AgentTraceTimeline logs={ticket.agent_logs} />
          </div>
        </div>
      </div>
    </div>
  );
}
