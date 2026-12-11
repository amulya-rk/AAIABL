"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { api, Approval } from "@/lib/api";
import { getStoredUser, User } from "@/lib/auth";
import {
  ShieldCheck,
  CheckCircle,
  ShieldAlert,
  AlertCircle,
  X
} from "lucide-react";

export default function ApprovalsPage() {
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("pending");
  const [banner, setBanner] = useState<{ type: "error" | "success"; text: string } | null>(null);
  const [modalTarget, setModalTarget] = useState<{ id: number; decision: "approve" | "reject" } | null>(null);
  const [noteInput, setNoteInput] = useState("");
  const [submitting, setSubmitting] = useState(false);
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

  const loadApprovals = useCallback(async () => {
    if (!isStaff) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const data = await api.listApprovals(filter !== "all" ? filter : undefined);
      setApprovals(data);
    } catch (err: any) {
      setBanner({ type: "error", text: err.message || "Failed to load approvals." });
    } finally {
      setLoading(false);
    }
  }, [isStaff, filter]);

  useEffect(() => {
    if (authChecked) {
      loadApprovals();
    }
  }, [authChecked, loadApprovals]);

  const handleConfirmDecision = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!modalTarget || submitting) return;
    setSubmitting(true);
    setBanner(null);
    try {
      await api.decideApproval(modalTarget.id, modalTarget.decision, noteInput.trim() || undefined);
      setBanner({
        type: "success",
        text: `Approval #${modalTarget.id} successfully marked ${modalTarget.decision.toUpperCase()}.`,
      });
      setModalTarget(null);
      setNoteInput("");
      await loadApprovals();
    } catch (err: any) {
      setBanner({ type: "error", text: `Decision failed: ${err.message}` });
    } finally {
      setSubmitting(false);
    }
  };

  if (authChecked && !isStaff) {
    return (
      <div className="max-w-lg mx-auto my-12 bg-white p-8 rounded-2xl border border-slate-200 shadow-sm text-center space-y-3">
        <ShieldAlert className="w-10 h-10 text-amber-600 mx-auto" />
        <h2 className="text-lg font-bold text-slate-900">Staff Authorization Required</h2>
        <p className="text-xs text-slate-600">Sign in as a support agent or admin to review sensitive approvals.</p>
        <Link href="/login" className="inline-block px-4 py-2 bg-blue-600 text-white rounded-lg text-xs font-semibold">
          Go to Login
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-6 h-6 text-amber-600" />
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              Sensitive Actions Approval Queue
            </h1>
          </div>
          <p className="text-sm text-slate-500">
            Human-in-the-loop governance: Review and authorize AI-requested financial refunds and order cancellations
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="px-3 py-2 border border-slate-300 rounded-lg text-xs bg-white text-slate-800 font-semibold"
          >
            <option value="pending">Filter: Pending Review</option>
            <option value="approved">Filter: Approved</option>
            <option value="rejected">Filter: Rejected</option>
            <option value="all">Filter: All Approvals</option>
          </select>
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

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="text-center py-12 text-slate-500 text-sm animate-pulse">
            Loading approval queue...
          </div>
        ) : approvals.length === 0 ? (
          <div className="text-center py-12 space-y-2">
            <CheckCircle className="w-10 h-10 text-emerald-500 mx-auto" />
            <p className="text-slate-700 font-medium text-sm">No {filter} actions requiring approval</p>
            <p className="text-slate-400 text-xs">All sensitive agent requests have been audited.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-700">
              <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-6 py-3.5 font-bold">ID</th>
                  <th className="px-6 py-3.5 font-bold">Ticket ID</th>
                  <th className="px-6 py-3.5 font-bold">Action Type</th>
                  <th className="px-6 py-3.5 font-bold">Details</th>
                  <th className="px-6 py-3.5 font-bold">Requested By</th>
                  <th className="px-6 py-3.5 font-bold">Status</th>
                  <th className="px-6 py-3.5 font-bold">Requested At</th>
                  <th className="px-6 py-3.5 font-bold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {approvals.map((appr) => (
                  <tr key={appr.id} className="hover:bg-slate-50/80 transition">
                    <td className="px-6 py-4 font-mono font-bold text-slate-800">
                      #{appr.id}
                    </td>
                    <td className="px-6 py-4 font-mono font-bold text-blue-600">
                      <Link href={`/admin/tickets/${appr.ticket_id}`} className="hover:underline">
                        {appr.ticket_id}
                      </Link>
                    </td>
                    <td className="px-6 py-4">
                      <span className="px-2.5 py-1 rounded-full bg-amber-50 text-amber-800 border border-amber-200 text-xs font-bold uppercase">
                        {appr.action.replace(/_/g, " ")}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-xs font-mono text-slate-700 max-w-xs">
                      {appr.details.order_number && (
                        <div>Order: <strong>#{appr.details.order_number}</strong></div>
                      )}
                      {appr.details.amount !== undefined && (
                        <div>Amount: <strong>${Number(appr.details.amount).toFixed(2)}</strong></div>
                      )}
                      {appr.details.reason && (
                        <div className="truncate text-slate-500">Reason: {appr.details.reason}</div>
                      )}
                    </td>
                    <td className="px-6 py-4 uppercase font-bold text-xs text-slate-600">
                      {appr.requested_by}
                    </td>
                    <td className="px-6 py-4">
                      <span
                        className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                          appr.status === "approved"
                            ? "bg-emerald-100 text-emerald-800"
                            : appr.status === "rejected"
                            ? "bg-rose-100 text-rose-800"
                            : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {appr.status.toUpperCase()}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-xs text-slate-500">
                      {new Date(appr.created_at).toLocaleString()}
                    </td>
                    <td className="px-6 py-4 text-right">
                      {appr.status === "pending" ? (
                        <div className="flex items-center justify-end gap-2">
                          <button
                            onClick={() => {
                              setNoteInput("");
                              setModalTarget({ id: appr.id, decision: "approve" });
                            }}
                            className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold transition"
                          >
                            Approve
                          </button>
                          <button
                            onClick={() => {
                              setNoteInput("");
                              setModalTarget({ id: appr.id, decision: "reject" });
                            }}
                            className="px-2.5 py-1 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold transition"
                          >
                            Reject
                          </button>
                        </div>
                      ) : (
                        <span className="text-xs text-slate-400 font-medium">Audited</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Supervisor Decision Note Modal */}
      {modalTarget && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-200 space-y-4">
            <h3 className="text-base font-bold text-slate-900">
              Confirm {modalTarget.decision === "approve" ? "Approval" : "Rejection"} for Request #{modalTarget.id}
            </h3>
            <form onSubmit={handleConfirmDecision} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Supervisor Audit Note (Optional)
                </label>
                <textarea
                  rows={3}
                  value={noteInput}
                  onChange={(e) => setNoteInput(e.target.value)}
                  placeholder="Enter justification or transaction note..."
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setModalTarget(null)}
                  className="px-4 py-2 border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className={`px-4 py-2 text-white rounded-lg text-xs font-semibold ${
                    modalTarget.decision === "approve"
                      ? "bg-emerald-600 hover:bg-emerald-700"
                      : "bg-rose-600 hover:bg-rose-700"
                  }`}
                >
                  {submitting ? "Submitting..." : modalTarget.decision === "approve" ? "Confirm Approve" : "Confirm Reject"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
