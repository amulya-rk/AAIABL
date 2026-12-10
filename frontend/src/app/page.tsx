import Link from "next/link";
import {
  MessageSquare,
  ShieldCheck,
  Zap,
  BookOpen,
  ArrowRight,
  Database,
  Layers,
  Cpu
} from "lucide-react";

export default function HomePage() {
  return (
    <div className="space-y-12 py-6">
      {/* Hero Section */}
      <div className="text-center space-y-4 max-w-3xl mx-auto">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-100 text-blue-800 text-xs font-semibold uppercase tracking-wider">
          <Zap className="w-3.5 h-3.5" />
          Autonomous Multi-Agent Resolution System
        </div>
        <h1 className="text-4xl sm:text-5xl font-extrabold text-slate-900 tracking-tight leading-tight">
          AI Customer Support & Autonomous Ticket Resolution
        </h1>
        <p className="text-lg text-slate-600 leading-relaxed">
          Transforms natural language customer queries into classified tickets, retrieves grounded policies via RAG, autonomously resolves routine issues with verified source citations, and escalates complex cases with complete audit traces.
        </p>

        {/* Action Buttons */}
        <div className="flex flex-wrap items-center justify-center gap-4 pt-4">
          <Link
            href="/chat"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold shadow-lg shadow-blue-500/25 transition"
          >
            <MessageSquare className="w-5 h-5" />
            Launch Customer Chat
            <ArrowRight className="w-4 h-4 ml-1" />
          </Link>
          <Link
            href="/admin"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-white hover:bg-slate-50 text-slate-800 font-semibold border border-slate-300 shadow-sm transition"
          >
            <Layers className="w-5 h-5" />
            Admin Operations Hub
          </Link>
        </div>
      </div>

      {/* Feature Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 pt-4">
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
          <div className="w-12 h-12 rounded-xl bg-blue-100 text-blue-700 flex items-center justify-center">
            <Cpu className="w-6 h-6" />
          </div>
          <h3 className="text-xl font-bold text-slate-900">LangGraph Agent Nodes</h3>
          <p className="text-sm text-slate-600 leading-relaxed">
            Five specialized agent nodes (Interaction, Classification, Retrieval, Resolution, Escalation) coordinated by a Supervisor enforcing strict confidence thresholds and transition guards.
          </p>
        </div>

        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
          <div className="w-12 h-12 rounded-xl bg-emerald-100 text-emerald-700 flex items-center justify-center">
            <Database className="w-6 h-6" />
          </div>
          <h3 className="text-xl font-bold text-slate-900">ChromaDB Vector RAG</h3>
          <p className="text-sm text-slate-600 leading-relaxed">
            Semantic vector embeddings and context-grounded response generation citing official store policies with explicit document citations and similarity scores.
          </p>
        </div>

        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-3">
          <div className="w-12 h-12 rounded-xl bg-amber-100 text-amber-700 flex items-center justify-center">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <h3 className="text-xl font-bold text-slate-900">Human Approval Safeguards</h3>
          <p className="text-sm text-slate-600 leading-relaxed">
            Sensitive actions such as refunds and cancellations create pending approval records for supervisor sign-off. Never executes irreversible business actions without human consent.
          </p>
        </div>
      </div>

      {/* Quick Test Scenarios Card */}
      <div className="bg-gradient-to-r from-blue-900 to-slate-900 text-white rounded-3xl p-8 shadow-xl">
        <div className="max-w-3xl space-y-4">
          <div className="inline-block px-3 py-1 rounded-md bg-blue-500/20 text-blue-300 font-mono text-xs uppercase tracking-wider border border-blue-400/30">
            Interactive Test Scenarios
          </div>
          <h2 className="text-2xl sm:text-3xl font-bold">Try Blueprint Scenarios in the Live Chat</h2>
          <p className="text-slate-300 text-sm leading-relaxed">
            Click into Customer Chat and try queries from Section 10 of the Technical Blueprint to watch the autonomous agent reason, retrieve, resolve, or escalate:
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 text-xs font-mono">
            <div className="bg-slate-800/80 p-3 rounded-xl border border-slate-700/80">
              <span className="text-emerald-400 font-semibold">1. Autonomous Order Status:</span>
              <p className="text-slate-300 mt-1">&quot;I made a payment, but my order has not been confirmed. My order is #4821&quot;</p>
            </div>
            <div className="bg-slate-800/80 p-3 rounded-xl border border-slate-700/80">
              <span className="text-cyan-400 font-semibold">2. Pure RAG Policy:</span>
              <p className="text-slate-300 mt-1">&quot;How long does a refund take to appear in my bank account?&quot;</p>
            </div>
            <div className="bg-slate-800/80 p-3 rounded-xl border border-slate-700/80">
              <span className="text-amber-400 font-semibold">3. Approval Queue Trigger:</span>
              <p className="text-slate-300 mt-1">&quot;I want a refund for order #4821&quot;</p>
            </div>
            <div className="bg-slate-800/80 p-3 rounded-xl border border-slate-700/80">
              <span className="text-rose-400 font-semibold">4. Clarification Loop:</span>
              <p className="text-slate-300 mt-1">&quot;It&apos;s not working!!&quot;</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
