"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api, Approval } from "@/lib/api";
import {
  ShieldCheck,
  CheckCircle,
  XCircle,
  Clock,
  ExternalLink,
  DollarSign,
  AlertTriangle
} from "lucide-react";

export default function ApprovalsPage() {
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("pending");

  useEffect(() => {
    loadApprovals();
  }, [filter]);

  const loadApprovals = async () => {
    setLoading(true);
    try {
      const data = await api.listApprovals(filter !== "all" ? filter : undefined);
      setApprovals(data);
    } catch (err) {
      console.error("Failed to load approvals:", err);
    } finally {
      setLoading(false);
    }
  };

  const handleDecision = async (id: number, decision: "approve" | "reject") => {
    const note = prompt(`Enter supervisor note for ${decision.toUpperCase()}:`) || "";
    try {
      await api.decideApproval(id, decision, note);
      alert(`Approval #${id} successfully marked ${decision.toUpperCase()}.`);
      await loadApprovals();
    } catch (err: any) {
      alert(`Decision failed: ${err.message}`);
    }
  };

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

      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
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
                      {appr.details.amount && (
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
                            onClick={() => handleDecision(appr.id, "approve")}
                            className="px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold transition"
                          >
                            Approve
                          </button>
                          <button
                            onClick={() => handleDecision(appr.id, "reject")}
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
    </div>
  );
}
