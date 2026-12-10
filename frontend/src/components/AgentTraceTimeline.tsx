"use client";

import { AgentLog } from "@/lib/api";
import {
  Cpu,
  Layers,
  Search,
  CheckCircle,
  AlertTriangle,
  Clock,
  Sparkles,
  ArrowRight
} from "lucide-react";

interface AgentTraceTimelineProps {
  logs: AgentLog[];
}

export default function AgentTraceTimeline({ logs }: AgentTraceTimelineProps) {
  if (!logs || logs.length === 0) {
    return (
      <div className="text-center py-8 text-slate-400 text-xs">
        No agent execution traces recorded for this ticket yet.
      </div>
    );
  }

  const getNodeIcon = (name: string) => {
    switch (name.toLowerCase()) {
      case "interaction":
        return <Sparkles className="w-4 h-4 text-cyan-600" />;
      case "classification":
        return <Layers className="w-4 h-4 text-blue-600" />;
      case "retrieval":
        return <Search className="w-4 h-4 text-indigo-600" />;
      case "resolution":
        return <CheckCircle className="w-4 h-4 text-emerald-600" />;
      case "escalation":
        return <AlertTriangle className="w-4 h-4 text-amber-600" />;
      default:
        return <Cpu className="w-4 h-4 text-slate-600" />;
    }
  };

  const getNodeColor = (name: string) => {
    switch (name.toLowerCase()) {
      case "interaction":
        return "border-cyan-200 bg-cyan-50/50";
      case "classification":
        return "border-blue-200 bg-blue-50/50";
      case "retrieval":
        return "border-indigo-200 bg-indigo-50/50";
      case "resolution":
        return "border-emerald-200 bg-emerald-50/50";
      case "escalation":
        return "border-amber-200 bg-amber-50/50";
      default:
        return "border-slate-200 bg-slate-50";
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
          Agent Execution Trace ({logs.length} transitions)
        </h4>
        <span className="text-[11px] font-mono text-slate-400">
          Total Latency: {logs.reduce((acc, l) => acc + l.latency_ms, 0).toFixed(0)} ms
        </span>
      </div>

      <div className="relative border-l-2 border-slate-200 ml-3 space-y-6 py-2">
        {logs.map((log, idx) => (
          <div key={log.id || idx} className="relative pl-6">
            {/* Timeline Node Bubble */}
            <div className="absolute -left-2.5 top-1.5 w-5 h-5 rounded-full bg-white border-2 border-blue-500 flex items-center justify-center">
              <div className="w-2 h-2 rounded-full bg-blue-600" />
            </div>

            <div className={`p-3.5 rounded-xl border ${getNodeColor(log.agent_name)} space-y-2 shadow-2xs`}>
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div className="flex items-center gap-2">
                  <div className="p-1 rounded bg-white shadow-2xs">
                    {getNodeIcon(log.agent_name)}
                  </div>
                  <span className="font-bold text-xs uppercase text-slate-900 tracking-wide">
                    {log.agent_name} Node
                  </span>
                  {log.tool_called && (
                    <span className="font-mono text-[10px] px-2 py-0.5 rounded bg-slate-200 text-slate-700">
                      tool: {log.tool_called}
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-2 text-[11px] font-mono text-slate-500">
                  <Clock className="w-3 h-3 text-slate-400" />
                  <span>{log.latency_ms.toFixed(1)} ms</span>
                  {log.confidence !== undefined && log.confidence !== null && (
                    <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 font-bold">
                      Conf: {(log.confidence * 100).toFixed(0)}%
                    </span>
                  )}
                </div>
              </div>

              {log.decision && (
                <div className="text-xs font-semibold text-slate-800">
                  Decision: <span className="font-normal text-slate-700">{log.decision}</span>
                </div>
              )}

              {log.output_summary && (
                <p className="text-xs text-slate-600 leading-relaxed font-sans bg-white/70 p-2 rounded-lg border border-slate-200/50">
                  {log.output_summary}
                </p>
              )}

              {log.error && (
                <div className="text-xs text-rose-700 font-medium bg-rose-50 p-2 rounded-lg border border-rose-200">
                  Error: {log.error}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
