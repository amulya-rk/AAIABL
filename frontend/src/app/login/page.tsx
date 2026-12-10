"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { setAuthSession } from "@/lib/auth";
import { Lock, Mail, User as UserIcon, Shield, Sparkles, CheckCircle2 } from "lucide-react";

export default function LoginPage() {
  const router = useRouter();
  const [isRegister, setIsRegister] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("customer");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      if (isRegister) {
        const res = await api.register(name, email, password, role);
        setAuthSession(res.access_token, res.user);
        router.push(res.user.role === "customer" ? "/chat" : "/admin");
      } else {
        const res = await api.login(email, password);
        setAuthSession(res.access_token, res.user);
        router.push(res.user.role === "customer" ? "/chat" : "/admin");
      }
    } catch (err: any) {
      setError(err.message || "Authentication failed. Check credentials.");
    } finally {
      setLoading(false);
    }
  };

  const handleFastLogin = async (fastEmail: string, fastPass: string) => {
    setError(null);
    setLoading(true);
    try {
      const res = await api.login(fastEmail, fastPass);
      setAuthSession(res.access_token, res.user);
      router.push(res.user.role === "customer" ? "/chat" : "/admin");
    } catch (err: any) {
      setError(err.message || "Fast login failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-md mx-auto my-10 space-y-6">
      <div className="bg-white p-8 rounded-2xl border border-slate-200 shadow-md">
        <div className="text-center space-y-2 mb-6">
          <div className="w-12 h-12 bg-blue-100 text-blue-600 rounded-xl flex items-center justify-center mx-auto">
            <Lock className="w-6 h-6" />
          </div>
          <h2 className="text-2xl font-bold text-slate-900">
            {isRegister ? "Create Support Account" : "Sign In to ResolveAI"}
          </h2>
          <p className="text-xs text-slate-500">
            {isRegister ? "Register a new customer account" : "Enter credentials or use instant demo accounts"}
          </p>
        </div>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-50 text-red-700 text-xs font-medium border border-red-200">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {isRegister && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
              <div className="relative">
                <UserIcon className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Jane Doe"
                  className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Email Address</label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-700 text-white font-semibold text-sm rounded-lg shadow-sm transition disabled:opacity-50"
          >
            {loading ? "Authenticating..." : isRegister ? "Create Account" : "Sign In"}
          </button>
        </form>

        <div className="mt-4 text-center">
          <button
            type="button"
            onClick={() => setIsRegister(!isRegister)}
            className="text-xs text-blue-600 hover:underline font-medium"
          >
            {isRegister ? "Already have an account? Sign in" : "Don't have an account? Register"}
          </button>
        </div>

        {/* Demo Fast Login Buttons */}
        <div className="mt-8 pt-6 border-t border-slate-200">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 mb-3 uppercase tracking-wider">
            <Sparkles className="w-3.5 h-3.5 text-amber-500" />
            1-Click Demo Profiles
          </div>
          <div className="grid grid-cols-3 gap-2">
            <button
              onClick={() => handleFastLogin("customer@example.com", "customer123")}
              className="p-2.5 rounded-lg border border-slate-200 hover:border-blue-400 bg-slate-50 hover:bg-blue-50 text-left transition group"
            >
              <span className="block text-xs font-bold text-slate-800 group-hover:text-blue-700">Customer</span>
              <span className="block text-[10px] text-slate-500">John</span>
            </button>
            <button
              onClick={() => handleFastLogin("agent@support.com", "agent123")}
              className="p-2.5 rounded-lg border border-slate-200 hover:border-blue-400 bg-slate-50 hover:bg-blue-50 text-left transition group"
            >
              <span className="block text-xs font-bold text-slate-800 group-hover:text-blue-700">Agent</span>
              <span className="block text-[10px] text-slate-500">Alex</span>
            </button>
            <button
              onClick={() => handleFastLogin("admin@support.com", "admin123")}
              className="p-2.5 rounded-lg border border-slate-200 hover:border-blue-400 bg-slate-50 hover:bg-blue-50 text-left transition group"
            >
              <span className="block text-xs font-bold text-slate-800 group-hover:text-blue-700">Admin</span>
              <span className="block text-[10px] text-slate-500">Sarah</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
