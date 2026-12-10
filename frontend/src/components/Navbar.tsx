"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  MessageSquare,
  Ticket,
  LayoutDashboard,
  ShieldCheck,
  BookOpen,
  LogOut,
  User as UserIcon,
  Bot
} from "lucide-react";
import { getStoredUser, clearAuthSession, User, setAuthSession } from "@/lib/auth";
import { api } from "@/lib/api";

export default function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    setUser(getStoredUser());
  }, [pathname]);

  const handleLogout = () => {
    clearAuthSession();
    setUser(null);
    router.push("/login");
  };

  const handleQuickSwitch = async (role: "customer" | "agent" | "admin") => {
    const creds = {
      customer: { email: "customer@example.com", password: "customer123" },
      agent: { email: "agent@support.com", password: "agent123" },
      admin: { email: "admin@support.com", password: "admin123" },
    }[role];

    try {
      const res = await api.login(creds.email, creds.password);
      setAuthSession(res.access_token, res.user);
      setUser(res.user);
      if (role === "customer") {
        router.push("/chat");
      } else {
        router.push("/admin");
      }
    } catch (err) {
      console.error("Fast login switch failed:", err);
    }
  };

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-50 shadow-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          {/* Logo & Brand */}
          <div className="flex items-center space-x-3">
            <Link href="/" className="flex items-center space-x-2.5 group">
              <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center text-white shadow-md shadow-blue-500/20 group-hover:bg-blue-700 transition">
                <Bot className="w-6 h-6" />
              </div>
              <div>
                <span className="font-bold text-lg tracking-tight text-slate-900 group-hover:text-blue-600 transition">
                  ResolveAI
                </span>
                <span className="hidden sm:inline-block ml-2 px-2 py-0.5 text-xs font-semibold rounded-full bg-blue-50 text-blue-700 border border-blue-200">
                  Agentic Support
                </span>
              </div>
            </Link>
          </div>

          {/* Navigation Links */}
          <nav className="flex items-center space-x-1 sm:space-x-2">
            <Link
              href="/chat"
              className={`flex items-center space-x-1.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
                pathname === "/chat"
                  ? "bg-blue-50 text-blue-700"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              }`}
            >
              <MessageSquare className="w-4 h-4" />
              <span>Customer Chat</span>
            </Link>

            <Link
              href="/tickets"
              className={`flex items-center space-x-1.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
                pathname === "/tickets"
                  ? "bg-blue-50 text-blue-700"
                  : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
              }`}
            >
              <Ticket className="w-4 h-4" />
              <span>My Tickets</span>
            </Link>

            {/* Staff / Admin Only Links */}
            {user && (user.role === "agent" || user.role === "admin") && (
              <>
                <Link
                  href="/admin"
                  className={`flex items-center space-x-1.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
                    pathname === "/admin"
                      ? "bg-blue-50 text-blue-700"
                      : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
                  }`}
                >
                  <LayoutDashboard className="w-4 h-4" />
                  <span>Admin Hub</span>
                </Link>

                <Link
                  href="/admin/approvals"
                  className={`flex items-center space-x-1.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
                    pathname === "/admin/approvals"
                      ? "bg-blue-50 text-blue-700"
                      : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
                  }`}
                >
                  <ShieldCheck className="w-4 h-4" />
                  <span>Approvals</span>
                </Link>

                <Link
                  href="/admin/kb"
                  className={`flex items-center space-x-1.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
                    pathname === "/admin/kb"
                      ? "bg-blue-50 text-blue-700"
                      : "text-slate-600 hover:text-slate-900 hover:bg-slate-100"
                  }`}
                >
                  <BookOpen className="w-4 h-4" />
                  <span>Knowledge Base</span>
                </Link>
              </>
            )}
          </nav>

          {/* User Profile / Quick Switcher */}
          <div className="flex items-center space-x-3">
            {user ? (
              <div className="flex items-center space-x-2">
                <div className="hidden md:flex flex-col text-right">
                  <span className="text-sm font-semibold text-slate-800 leading-tight">
                    {user.name}
                  </span>
                  <span className="text-xs uppercase font-bold tracking-wider text-blue-600">
                    {user.role}
                  </span>
                </div>
                <button
                  onClick={handleLogout}
                  title="Sign Out"
                  className="p-2 text-slate-500 hover:text-red-600 hover:bg-red-50 rounded-lg transition"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            ) : (
              <div className="flex items-center space-x-2">
                <span className="text-xs text-slate-500 hidden lg:inline">Quick Demo:</span>
                <button
                  onClick={() => handleQuickSwitch("customer")}
                  className="px-2.5 py-1 text-xs font-medium rounded-md bg-slate-100 hover:bg-slate-200 text-slate-700 transition"
                >
                  Customer
                </button>
                <button
                  onClick={() => handleQuickSwitch("agent")}
                  className="px-2.5 py-1 text-xs font-medium rounded-md bg-slate-100 hover:bg-slate-200 text-slate-700 transition"
                >
                  Agent
                </button>
                <button
                  onClick={() => handleQuickSwitch("admin")}
                  className="px-2.5 py-1 text-xs font-medium rounded-md bg-blue-50 hover:bg-blue-100 text-blue-700 font-semibold transition"
                >
                  Admin
                </button>
                <Link
                  href="/login"
                  className="ml-2 px-3 py-1.5 text-xs font-semibold rounded-lg bg-blue-600 text-white hover:bg-blue-700 shadow-sm transition"
                >
                  Sign In
                </Link>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
