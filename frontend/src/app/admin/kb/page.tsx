"use client";

import { useEffect, useState } from "react";
import { api, KnowledgeDocument, KBSearchResult } from "@/lib/api";
import {
  BookOpen,
  PlusCircle,
  Search,
  Trash2,
  FileText,
  Sparkles,
  CheckCircle2,
  Layers
} from "lucide-react";

export default function KnowledgeBaseManagerPage() {
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([]);
  const [loading, setLoading] = useState(true);

  // New doc form
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("Payment");
  const [content, setContent] = useState("");
  const [uploading, setUploading] = useState(false);
  const [showAddModal, setShowAddModal] = useState(false);

  // Search tester
  const [searchQuery, setSearchQuery] = useState("");
  const [searchCategory, setSearchCategory] = useState("all");
  const [searchResults, setSearchResults] = useState<KBSearchResult[]>([]);
  const [searching, setSearching] = useState(false);

  useEffect(() => {
    loadDocuments();
  }, []);

  const loadDocuments = async () => {
    setLoading(true);
    try {
      const docs = await api.listKBDocuments();
      setDocuments(docs);
    } catch (err) {
      console.error("Failed to load KB documents:", err);
    } finally {
      setLoading(false);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !content.trim() || uploading) return;
    setUploading(true);
    try {
      await api.uploadKBDocument(title, category, content);
      setTitle("");
      setContent("");
      setShowAddModal(false);
      alert("Policy document chunked and indexed into ChromaDB successfully.");
      await loadDocuments();
    } catch (err: any) {
      alert(`Upload failed: ${err.message}`);
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: string, docTitle: string) => {
    if (!confirm(`Delete document "${docTitle}" and remove its vector embeddings?`)) return;
    try {
      await api.deleteKBDocument(id);
      await loadDocuments();
    } catch (err: any) {
      alert(`Delete failed: ${err.message}`);
    }
  };

  const handleTestSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim() || searching) return;
    setSearching(true);
    try {
      const results = await api.searchKB(
        searchQuery,
        4,
        searchCategory !== "all" ? searchCategory : undefined
      );
      setSearchResults(results);
    } catch (err: any) {
      alert(`Search test failed: ${err.message}`);
    } finally {
      setSearching(false);
    }
  };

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

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Indexed Documents List */}
        <div className="lg:col-span-2 space-y-4">
          <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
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
                    <div className="flex items-center gap-3">
                      <div className="w-9 h-9 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
                        <FileText className="w-5 h-5" />
                      </div>
                      <div>
                        <h4 className="font-bold text-sm text-slate-900">{doc.title}</h4>
                        <div className="flex items-center gap-2 text-xs text-slate-500 mt-0.5">
                          <span className="font-mono text-[11px] px-1.5 py-0.2 rounded bg-slate-100">{doc.category}</span>
                          <span>•</span>
                          <span>{doc.chunk_count} vector chunks</span>
                          <span>•</span>
                          <span className="text-slate-400">{doc.source_file}</span>
                        </div>
                      </div>
                    </div>

                    <button
                      onClick={() => handleDelete(doc.id, doc.title)}
                      title="Delete document and remove vectors"
                      className="p-2 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition"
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
          <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4">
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
                  className="px-3 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-semibold shadow-2xs transition"
                >
                  Test
                </button>
              </div>
            </form>

            {searchResults.length > 0 && (
              <div className="space-y-3 pt-2">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400 block">
                  Top Retrieved Chunks:
                </span>
                <div className="space-y-2 max-h-96 overflow-y-auto">
                  {searchResults.map((r, i) => (
                    <div key={i} className="p-3 rounded-lg border border-indigo-100 bg-indigo-50/40 text-xs space-y-1">
                      <div className="flex justify-between items-center">
                        <span className="font-bold text-indigo-900">{r.title}</span>
                        <span className="font-mono text-[10px] font-bold px-1.5 py-0.2 rounded bg-indigo-100 text-indigo-800">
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
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-xl border border-slate-200 space-y-4">
            <h3 className="text-lg font-bold text-slate-900">Upload & Ingest Policy Document</h3>
            <p className="text-xs text-slate-500">
              The document will be chunked into 500-800 token passages and embedded into ChromaDB with category metadata.
            </p>

            <form onSubmit={handleUpload} className="space-y-3">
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
    </div>
  );
}
