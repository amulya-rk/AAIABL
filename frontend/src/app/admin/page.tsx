"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { api, Ticket, MetricsSummary } from "@/lib/api";
import { getStoredUser, setAuthSession, User } from "@/lib/auth";
import {
  LayoutDashboard,
  TrendingUp,
  Clock,
  Search,
  Eye,
  ShieldCheck,
  Bot,
  ShieldAlert,
  AlertCircle
} from "lucide-react";

export default function AdminDashboardPage() {
  const [metrics, setMetrics] = useState<MetricsSummary | null>(null);
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [resolvedByFilter, setResolvedByFilter] = useState("all");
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

  const loadData = useCallback(async () => {
    if (!isStaff) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [metricsData, ticketsData] = await Promise.all([
        api.getMetricsSummary(),
        api.listTickets({
          status: statusFilter !== "all" ? statusFilter : undefined,
          priority: priorityFilter !== "all" ? priorityFilter : undefined,
          category: categoryFilter !== "all" ? categoryFilter : undefined,
          resolved_by: resolvedByFilter !== "all" ? resolvedByFilter : undefined,
        }),
      ]);
      setMetrics(metricsData);
      setTickets(ticketsData);
    } catch (err: any) {
      setError(err.message || "Failed to load admin metrics or tickets.");
    } finally {
      setLoading(false);
    }
  }, [isStaff, statusFilter, priorityFilter, categoryFilter, resolvedByFilter]);

  useEffect(() => {
    if (authChecked) {
      loadData();
    }
  }, [authChecked, loadData]);

  const handleStaffDemoLogin = async (role: "agent" | "admin") => {
    try {
      const creds =
        role === "admin"
          ? { email: "admin@support.com", password: "admin123" }
          : { email: "agent@support.com", password: "agent123" };
      const res = await api.login(creds.email, creds.password);
      setAuthSession(res.access_token, res.user);
      setUser(res.user);
    } catch (err: any) {
      setError(err.message || "Staff login failed.");
    }
  };

  const filteredTickets = tickets.filter((t) => {
    if (!search) return true;
    const q = search.toLowerCase();
    return (
      t.id.toLowerCase().includes(q) ||
      t.subject.toLowerCase().includes(q) ||
      (t.customer_name && t.customer_name.toLowerCase().includes(q)) ||
      (t.intent && t.intent.toLowerCase().includes(q))
    );
  });

  const getPriorityBadge = (priority: string) => {
    switch (priority) {
      case "Urgent":
        return "bg-rose-100 text-rose-800 border-rose-300";
      case "High":
        return "bg-orange-100 text-orange-800 border-orange-300";
      case "Medium":
        return "bg-blue-100 text-blue-800 border-blue-300";
      default:
        return "bg-slate-100 text-slate-700 border-slate-300";
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "resolved":
      case "closed":
        return "bg-emerald-100 text-emerald-800 border-emerald-300";
      case "awaiting_customer_confirmation":
        return "bg-amber-100 text-amber-800 border-amber-300";
      case "escalated":
      case "assigned":
      case "in_progress_human":
        return "bg-purple-100 text-purple-800 border-purple-300";
      default:
        return "bg-blue-100 text-blue-800 border-blue-300";
    }
  };

  if (authChecked && !isStaff) {
    return (
      <div className="max-w-lg mx-auto my-12 bg-white p-8 rounded-2xl border border-slate-200 shadow-sm text-center space-y-4">
        <div className="w-12 h-12 rounded-xl bg-amber-100 text-amber-700 flex items-center justify-center mx-auto">
          <ShieldAlert className="w-6 h-6" />
        </div>
        <h2 className="text-xl font-bold text-slate-900">Staff Authorization Required</h2>
        <p className="text-sm text-slate-600">
          {user
            ? `You are currently signed in as "${user.role}". Please sign in with an Agent or Admin account to access the Operations Hub.`
            : "Sign in with a Support Agent or Admin account to manage tickets, approvals, and knowledge base documents."}
        </p>
        <div className="flex flex-wrap justify-center gap-3 pt-2">
          <button
            onClick={() => handleStaffDemoLogin("agent")}
            className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-900 text-white text-xs font-semibold transition"
          >
            Demo Agent (Alex)
          </button>
          <button
            onClick={() => handleStaffDemoLogin("admin")}
            className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold transition"
          >
            Demo Admin (Sarah)
          </button>
          <Link
            href="/login"
            className="px-4 py-2 rounded-xl bg-white hover:bg-slate-50 text-slate-700 border border-slate-300 text-xs font-semibold transition"
          >
            Login Page
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Title & Quick Actions */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Admin & Agent Operations Hub</h1>
          <p className="text-sm text-slate-500">Real-time ticket triage, autonomous resolution statistics, and escalation controls</p>
        </div>

        <div className="flex items-center gap-2">
          <Link
            href="/admin/approvals"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white hover:bg-slate-50 text-slate-700 border border-slate-300 text-xs font-semibold shadow-sm transition"
          >
            <ShieldCheck className="w-4 h-4 text-amber-600" />
            <span>Sensitive Approvals</span>
          </Link>
          <Link
            href="/admin/kb"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white hover:bg-slate-50 text-slate-700 border border-slate-300 text-xs font-semibold shadow-sm transition"
          >
            <span>Manage Knowledge Base</span>
          </Link>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-rose-50 text-rose-700 text-xs font-medium border border-rose-200 flex items-center gap-2">
          <AlertCircle className="w-4 h-4" />
          <span>{error}</span>
        </div>
      )}

      {/* KPI Metrics Cards */}
      {metrics && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-2">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-bold uppercase tracking-wider">Total Tickets</span>
                <LayoutDashboard className="w-4 h-4 text-blue-600" />
              </div>
              <div className="text-3xl font-extrabold text-slate-900">{metrics.total_tickets}</div>
              <div className="text-xs text-slate-500">
                <span className="text-emerald-600 font-semibold">{metrics.open_tickets}</span> currently open
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-2">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-bold uppercase tracking-wider">AI Resolution Rate</span>
                <Bot className="w-4 h-4 text-emerald-600" />
              </div>
              <div className="text-3xl font-extrabold text-emerald-600">{metrics.ai_resolution_rate}%</div>
              <div className="text-xs text-slate-500">
                {metrics.ai_resolved_count} AI / {metrics.human_resolved_count} Human resolved
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-2">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-bold uppercase tracking-wider">Avg AI Confidence</span>
                <TrendingUp className="w-4 h-4 text-indigo-600" />
              </div>
              <div className="text-3xl font-extrabold text-indigo-600">
                {(metrics.avg_confidence * 100).toFixed(0)}%
              </div>
              <div className="text-xs text-slate-500">
                Grounded threshold: <span className="font-semibold text-slate-700">70%</span>
              </div>
            </div>

            <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-2">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-bold uppercase tracking-wider">Avg Node Latency</span>
                <Clock className="w-4 h-4 text-amber-600" />
              </div>
              <div className="text-3xl font-extrabold text-slate-900">
                {metrics.avg_response_time_ms.toFixed(1)}ms
              </div>
              <div className="text-xs text-slate-500">
                <span className="text-rose-600 font-semibold">{metrics.escalated_count}</span> cases escalated
              </div>
            </div>
          </div>

          {/* Category & Priority Analytics Breakdown */}
          {metrics.total_tickets > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Category Distribution
                </h3>
                <div className="space-y-2">
                  {Object.entries(metrics.category_distribution).map(([cat, cnt]) => {
                    const pct = Math.round((cnt / Math.max(metrics.total_tickets, 1)) * 100);
                    return (
                      <div key={cat} className="space-y-1">
                        <div className="flex justify-between text-xs">
                          <span className="font-semibold text-slate-700">{cat}</span>
                          <span className="font-mono text-slate-500">{cnt} ({pct}%)</span>
                        </div>
                        <div className="w-full bg-slate-100 rounded-full h-2">
                          <div className="bg-blue-600 h-2 rounded-full" style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Priority Distribution
                </h3>
                <div className="space-y-2">
                  {Object.entries(metrics.priority_distribution).map(([pri, cnt]) => {
                    const pct = Math.round((cnt / Math.max(metrics.total_tickets, 1)) * 100);
                    const barColor =
                      pri === "Urgent"
                        ? "bg-rose-500"
                        : pri === "High"
                        ? "bg-orange-500"
                        : pri === "Medium"
                        ? "bg-blue-500"
                        : "bg-slate-400";
                    return (
                      <div key={pri} className="space-y-1">
                        <div className="flex justify-between text-xs">
                          <span className="font-semibold text-slate-700">{pri}</span>
                          <span className="font-mono text-slate-500">{cnt} ({pct}%)</span>
                        </div>
                        <div className="w-full bg-slate-100 rounded-full h-2">
                          <div className={`${barColor} h-2 rounded-full`} style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}
        </>
      )}

      {/* Ticket List and Filters */}
      <div className="space-y-4">
        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-3">
          <div className="relative flex-1 min-w-[240px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search tickets by ID, customer, subject, intent..."
              className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white text-slate-700 font-medium"
            >
              <option value="all">Status: All</option>
              <option value="new">New</option>
              <option value="in_progress_ai">In Progress (AI)</option>
              <option value="awaiting_customer_confirmation">Awaiting Confirmation</option>
              <option value="escalated">Escalated</option>
              <option value="assigned">Assigned</option>
              <option value="in_progress_human">In Progress (Human)</option>
              <option value="resolved">Resolved</option>
              <option value="closed">Closed</option>
            </select>

            <select
              value={priorityFilter}
              onChange={(e) => setPriorityFilter(e.target.value)}
              className="px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white text-slate-700 font-medium"
            >
              <option value="all">Priority: All</option>
              <option value="Low">Low</option>
              <option value="Medium">Medium</option>
              <option value="High">High</option>
              <option value="Urgent">Urgent</option>
            </select>

            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white text-slate-700 font-medium"
            >
              <option value="all">Category: All</option>
              <option value="Payment">Payment</option>
              <option value="Order">Order</option>
              <option value="Account">Account</option>
              <option value="Technical">Technical</option>
              <option value="Other">Other</option>
            </select>

            <select
              value={resolvedByFilter}
              onChange={(e) => setResolvedByFilter(e.target.value)}
              className="px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white text-slate-700 font-medium"
            >
              <option value="all">Resolved By: All</option>
              <option value="ai">Resolved By: AI</option>
              <option value="human">Resolved By: Human</option>
            </select>
          </div>
        </div>

        {/* Tickets Table */}
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          {loading ? (
            <div className="text-center py-12 text-slate-500 text-sm animate-pulse">
              Loading support tickets...
            </div>
          ) : filteredTickets.length === 0 ? (
            <div className="text-center py-12 text-slate-500 text-sm">
              No tickets matched the current filters.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-700">
                <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-6 py-3.5 font-bold">Ticket ID</th>
                    <th className="px-6 py-3.5 font-bold">Customer</th>
                    <th className="px-6 py-3.5 font-bold">Subject</th>
                    <th className="px-6 py-3.5 font-bold">Category</th>
                    <th className="px-6 py-3.5 font-bold">Priority</th>
                    <th className="px-6 py-3.5 font-bold">Status</th>
                    <th className="px-6 py-3.5 font-bold">Assignee</th>
                    <th className="px-6 py-3.5 font-bold">AI Conf.</th>
                    <th className="px-6 py-3.5 font-bold">Resolved By</th>
                    <th className="px-6 py-3.5 font-bold text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredTickets.map((t) => (
                    <tr key={t.id} className="hover:bg-slate-50/80 transition">
                      <td className="px-6 py-4 font-mono font-bold text-blue-600">
                        {t.id}
                      </td>
                      <td className="px-6 py-4">
                        <span className="font-semibold text-slate-900 block text-xs">{t.customer_name || "Customer"}</span>
                        <span className="text-[11px] text-slate-400 block">{t.customer_email}</span>
                      </td>
                      <td className="px-6 py-4 font-medium text-slate-800 max-w-xs truncate">
                        {t.subject}
                      </td>
                      <td className="px-6 py-4">
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-xs font-medium">
                          {t.category}
                        </span>
                      </td>
                      <td className="px-6 py-4">
                        <span className={`px-2 py-0.5 rounded-full text-xs font-semibold border ${getPriorityBadge(t.priority)}`}>
                          {t.priority}
                        </span>
                      </td>
                      <td className="px-6 py-4">
                        <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold border ${getStatusBadge(t.status)}`}>
                          {t.status.replace(/_/g, " ")}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-xs text-slate-600">
                        {t.assigned_to_name || <span className="text-slate-400">—</span>}
                      </td>
                      <td className="px-6 py-4 font-mono text-xs font-bold text-slate-700">
                        {(t.ai_confidence * 100).toFixed(0)}%
                      </td>
                      <td className="px-6 py-4 text-xs font-medium uppercase">
                        {t.resolved_by === "ai" ? (
                          <span className="text-emerald-600 font-bold">AI</span>
                        ) : t.resolved_by === "human" ? (
                          <span className="text-purple-600 font-bold">Human</span>
                        ) : (
                          <span className="text-slate-400">—</span>
                        )}
                      </td>
                      <td className="px-6 py-4 text-right">
                        <Link
                          href={`/admin/tickets/${t.id}`}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-blue-50 text-blue-700 hover:bg-blue-100 text-xs font-semibold transition"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          <span>View Trace</span>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
