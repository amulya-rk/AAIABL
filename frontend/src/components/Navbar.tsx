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
  Bot,
  Menu,
  X
} from "lucide-react";
import { getStoredUser, clearAuthSession, User, setAuthSession } from "@/lib/auth";
import { api } from "@/lib/api";

export default function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [switching, setSwitching] = useState(false);

  useEffect(() => {
    setUser(getStoredUser());
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    const syncAuth = () => setUser(getStoredUser());
    window.addEventListener("auth-changed", syncAuth);
    window.addEventListener("storage", syncAuth);
    return () => {
      window.removeEventListener("auth-changed", syncAuth);
      window.removeEventListener("storage", syncAuth);
    };
  }, []);

  const handleLogout = () => {
    clearAuthSession();
    setUser(null);
    setMobileOpen(false);
    router.push("/login");
  };

  const handleQuickSwitch = async (role: "customer" | "agent" | "admin") => {
    if (switching) return;
    setSwitching(true);
    const creds = {
      customer: { email: "customer@example.com", password: "customer123" },
      agent: { email: "agent@support.com", password: "agent123" },
      admin: { email: "admin@support.com", password: "admin123" },
    }[role];

    try {
      const res = await api.login(creds.email, creds.password);
      setAuthSession(res.access_token, res.user);
      setUser(res.user);
      setMobileOpen(false);
      if (role === "customer") {
        router.push("/chat");
      } else {
        router.push("/admin");
      }
    } catch (err) {
      console.error("Fast login switch failed:", err);
    } finally {
      setSwitching(false);
    }
  };

  const isStaff = user && (user.role === "agent" || user.role === "admin");

  const navLinks = (
    <>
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

      {isStaff && (
        <>
          <Link
            href="/admin"
            className={`flex items-center space-x-1.5 px-3 py-2 rounded-lg text-sm font-medium transition ${
              pathname === "/admin" || pathname?.startsWith("/admin/tickets")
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
    </>
  );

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

          {/* Desktop Navigation Links */}
          <nav className="hidden md:flex items-center space-x-1 lg:space-x-2">
            {navLinks}
          </nav>

          {/* User Profile / Quick Switcher & Mobile Toggle */}
          <div className="flex items-center space-x-2 sm:space-x-3">
            {user ? (
              <div className="flex items-center space-x-2">
                <div className="hidden sm:flex flex-col text-right">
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
              <div className="flex items-center space-x-1.5 sm:space-x-2">
                <span className="text-xs text-slate-500 hidden lg:inline">Quick Demo:</span>
                <button
                  onClick={() => handleQuickSwitch("customer")}
                  disabled={switching}
                  className="hidden sm:inline-block px-2.5 py-1 text-xs font-medium rounded-md bg-slate-100 hover:bg-slate-200 text-slate-700 transition disabled:opacity-50"
                >
                  Customer
                </button>
                <button
                  onClick={() => handleQuickSwitch("agent")}
                  disabled={switching}
                  className="hidden sm:inline-block px-2.5 py-1 text-xs font-medium rounded-md bg-slate-100 hover:bg-slate-200 text-slate-700 transition disabled:opacity-50"
                >
                  Agent
                </button>
                <button
                  onClick={() => handleQuickSwitch("admin")}
                  disabled={switching}
                  className="hidden sm:inline-block px-2.5 py-1 text-xs font-medium rounded-md bg-blue-50 hover:bg-blue-100 text-blue-700 font-semibold transition disabled:opacity-50"
                >
                  Admin
                </button>
                <Link
                  href="/login"
                  className="px-3 py-1.5 text-xs font-semibold rounded-lg bg-blue-600 text-white hover:bg-blue-700 shadow-sm transition"
                >
                  Sign In
                </Link>
              </div>
            )}

            {/* Mobile menu button */}
            <button
              type="button"
              onClick={() => setMobileOpen(!mobileOpen)}
              aria-label="Toggle navigation menu"
              className="md:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100 transition"
            >
              {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>
      </div>

      {/* Mobile Navigation Drawer */}
      {mobileOpen && (
        <div className="md:hidden border-t border-slate-200 bg-white px-4 py-3 space-y-2">
          <div className="flex flex-col space-y-1">{navLinks}</div>
          {!user && (
            <div className="pt-2 border-t border-slate-100 flex flex-wrap gap-2">
              <button
                onClick={() => handleQuickSwitch("customer")}
                className="px-3 py-1.5 text-xs font-medium rounded-md bg-slate-100 text-slate-700"
              >
                Demo Customer
              </button>
              <button
                onClick={() => handleQuickSwitch("agent")}
                className="px-3 py-1.5 text-xs font-medium rounded-md bg-slate-100 text-slate-700"
              >
                Demo Agent
              </button>
              <button
                onClick={() => handleQuickSwitch("admin")}
                className="px-3 py-1.5 text-xs font-medium rounded-md bg-blue-50 text-blue-700 font-semibold"
              >
                Demo Admin
              </button>
            </div>
          )}
        </div>
      )}
    </header>
  );
}
