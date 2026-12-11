"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { api, KnowledgeDocument, KBSearchResult } from "@/lib/api";
import { getStoredUser, User } from "@/lib/auth";
import {
  BookOpen,
  PlusCircle,
  Trash2,
  FileText,
  Sparkles,
  ShieldAlert,
  AlertCircle,
  X,
  Upload
} from "lucide-react";

export default function KnowledgeBaseManagerPage() {
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState<{ type: "error" | "success"; text: string } | null>(null);

  // New doc form
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("Payment");
  const [content, setContent] = useState("");
  const [uploading, setUploading] = useState(false);
  const [showAddModal, setShowAddModal] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<{ id: string; title: string } | null>(null);

  // Search tester
  const [searchQuery, setSearchQuery] = useState("");
  const [searchCategory, setSearchCategory] = useState("all");
  const [searchResults, setSearchResults] = useState<KBSearchResult[]>([]);
  const [hasSearched, setHasSearched] = useState(false);
  const [searching, setSearching] = useState(false);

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

  const loadDocuments = useCallback(async () => {
    if (!isStaff) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const docs = await api.listKBDocuments();
      setDocuments(docs);
    } catch (err: any) {
      setBanner({ type: "error", text: err.message || "Failed to load KB documents." });
    } finally {
      setLoading(false);
    }
  }, [isStaff]);

  useEffect(() => {
    if (authChecked) {
      loadDocuments();
    }
  }, [authChecked, loadDocuments]);

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    setContent(text);
    if (!title.trim()) {
      const firstLine = text.trim().split("\n")[0].replace(/^#+\s*/, "").trim();
      setTitle(firstLine || file.name.replace(/\.(md|txt)$/i, ""));
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !content.trim() || uploading) return;
    setUploading(true);
    setBanner(null);
    try {
      await api.uploadKBDocument(title, category, content);
      setTitle("");
      setContent("");
      setShowAddModal(false);
      setBanner({ type: "success", text: "Policy document chunked and indexed into ChromaDB successfully." });
      await loadDocuments();
    } catch (err: any) {
      setBanner({ type: "error", text: `Upload failed: ${err.message}` });
    } finally {
      setUploading(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setBanner(null);
    try {
      await api.deleteKBDocument(deleteTarget.id);
      setBanner({ type: "success", text: `Deleted "${deleteTarget.title}".` });
      setDeleteTarget(null);
      await loadDocuments();
    } catch (err: any) {
      setBanner({ type: "error", text: `Delete failed: ${err.message}` });
    }
  };

  const handleTestSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim() || searching) return;
    setSearching(true);
    setHasSearched(true);
    setBanner(null);
    try {
      const results = await api.searchKB(
        searchQuery,
        4,
        searchCategory !== "all" ? searchCategory : undefined
      );
      setSearchResults(results);
    } catch (err: any) {
      setBanner({ type: "error", text: `Search test failed: ${err.message}` });
    } finally {
      setSearching(false);
    }
  };

  if (authChecked && !isStaff) {
    return (
      <div className="max-w-lg mx-auto my-12 bg-white p-8 rounded-2xl border border-slate-200 shadow-sm text-center space-y-3">
        <ShieldAlert className="w-10 h-10 text-amber-600 mx-auto" />
        <h2 className="text-lg font-bold text-slate-900">Staff Authorization Required</h2>
        <p className="text-xs text-slate-600">Sign in as a support agent or admin to manage the knowledge base.</p>
        <Link href="/login" className="inline-block px-4 py-2 bg-blue-600 text-white rounded-lg text-xs font-semibold">
          Go to Login
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Title */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <BookOpen className="w-6 h-6 text-blue-600" />
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              Knowledge Base & RAG Management
            </h1>
          </div>
          <p className="text-sm text-slate-500">
            Vector embeddings, policy documents, chunking parameters, and semantic search tester
          </p>
        </div>

        <button
          onClick={() => setShowAddModal(true)}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold text-sm shadow-sm transition"
        >
          <PlusCircle className="w-4 h-4" />
          <span>Upload Document</span>
        </button>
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
        {/* Left Column: Indexed Documents List */}
        <div className="lg:col-span-2 space-y-4">
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
              <h3 className="font-bold text-slate-800 text-xs uppercase tracking-wider">
                Indexed Policy Documents ({documents.length})
              </h3>
              <span className="text-xs text-slate-500 font-mono">
                Total Chunks: {documents.reduce((acc, d) => acc + d.chunk_count, 0)}
              </span>
            </div>

            {loading ? (
              <div className="text-center py-12 text-slate-500 text-sm animate-pulse">
                Loading knowledge documents...
              </div>
            ) : documents.length === 0 ? (
              <div className="text-center py-12 text-slate-500 text-sm">
                No policy documents uploaded yet.
              </div>
            ) : (
              <div className="divide-y divide-slate-100">
                {documents.map((doc) => (
                  <div key={doc.id} className="p-4 hover:bg-slate-50/80 transition flex items-center justify-between gap-4">
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="w-9 h-9 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center shrink-0">
                        <FileText className="w-5 h-5" />
                      </div>
                      <div className="min-w-0">
                        <h4 className="font-bold text-sm text-slate-900 truncate">{doc.title}</h4>
                        <div className="flex items-center gap-2 text-xs text-slate-500 mt-0.5 flex-wrap">
                          <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-slate-100">{doc.category}</span>
                          <span>•</span>
                          <span>{doc.chunk_count} vector chunks</span>
                          <span>•</span>
                          <span className="text-slate-400 truncate">{doc.source_file}</span>
                        </div>
                      </div>
                    </div>

                    <button
                      onClick={() => setDeleteTarget({ id: doc.id, title: doc.title })}
                      title="Delete document and remove vectors"
                      className="p-2 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition shrink-0"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Interactive Vector Semantic Search Tester */}
        <div className="space-y-4">
          <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-indigo-600" />
              <h3 className="font-bold text-slate-800 text-xs uppercase tracking-wider">
                Vector Search Inspector
              </h3>
            </div>
            <p className="text-xs text-slate-500">
              Query the persistent ChromaDB collection in real time to inspect semantic similarity distances and chunk scores.
            </p>

            <form onSubmit={handleTestSearch} className="space-y-2">
              <select
                value={searchCategory}
                onChange={(e) => setSearchCategory(e.target.value)}
                className="w-full px-3 py-1.5 border border-slate-300 rounded-lg text-xs bg-white text-slate-700"
              >
                <option value="all">Category Filter: All</option>
                <option value="Payment">Payment</option>
                <option value="Order">Order</option>
                <option value="Account">Account</option>
                <option value="Technical">Technical</option>
                <option value="General">General</option>
              </select>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="e.g. payment delay, refund rules..."
                  className="flex-1 px-3 py-2 border border-slate-300 rounded-lg text-xs focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
                <button
                  type="submit"
                  disabled={searching || !searchQuery.trim()}
                  className="px-3 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-semibold shadow-sm transition disabled:opacity-50"
                >
                  {searching ? "..." : "Test"}
                </button>
              </div>
            </form>

            {hasSearched && searchResults.length === 0 && !searching && (
              <p className="text-xs text-slate-500 italic">
                No chunks met the similarity threshold for this query.
              </p>
            )}

            {searchResults.length > 0 && (
              <div className="space-y-3 pt-2">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400 block">
                  Top Retrieved Chunks:
                </span>
                <div className="space-y-2 max-h-96 overflow-y-auto">
                  {searchResults.map((r, i) => (
                    <div key={i} className="p-3 rounded-lg border border-indigo-100 bg-indigo-50/40 text-xs space-y-1">
                      <div className="flex justify-between items-center gap-2">
                        <span className="font-bold text-indigo-900 truncate">{r.title}</span>
                        <span className="font-mono text-[10px] font-bold px-1.5 py-0.5 rounded bg-indigo-100 text-indigo-800 shrink-0">
                          {(r.score * 100).toFixed(0)}% sim
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-600 line-clamp-3 leading-relaxed">
                        {r.snippet}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Upload Document Modal */}
      {showAddModal && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-xl border border-slate-200 space-y-4">
            <h3 className="text-lg font-bold text-slate-900">Upload & Ingest Policy Document</h3>
            <p className="text-xs text-slate-500">
              The document will be chunked into passages and embedded into ChromaDB with category metadata.
            </p>

            <form onSubmit={handleUpload} className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Optional: Load from .md / .txt file
                </label>
                <label className="flex items-center gap-2 px-3 py-2 border border-dashed border-slate-300 rounded-lg text-xs text-slate-600 hover:bg-slate-50 cursor-pointer">
                  <Upload className="w-4 h-4 text-blue-600" />
                  <span>Choose Markdown or Text file...</span>
                  <input
                    type="file"
                    accept=".md,.txt,text/markdown,text/plain"
                    onChange={handleFileSelect}
                    className="hidden"
                  />
                </label>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Document Title</label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. International Shipping & Customs Policy"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Category</label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                >
                  <option value="Payment">Payment</option>
                  <option value="Order">Order</option>
                  <option value="Account">Account</option>
                  <option value="Technical">Technical</option>
                  <option value="General">General</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Document Content (Markdown / Plain Text)</label>
                <textarea
                  required
                  rows={6}
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  placeholder="Enter policy details, clauses, conditions..."
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-xs font-mono"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={uploading}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-semibold"
                >
                  {uploading ? "Ingesting..." : "Ingest Document"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-sm w-full p-6 shadow-xl border border-slate-200 space-y-4">
            <h3 className="text-base font-bold text-slate-900">Delete Document</h3>
            <p className="text-xs text-slate-600">
              Are you sure you want to delete <strong>&quot;{deleteTarget.title}&quot;</strong> and remove its vector embeddings?
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="px-4 py-2 border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                className="px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white rounded-lg text-xs font-semibold"
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
