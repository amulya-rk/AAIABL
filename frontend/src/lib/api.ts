import { getStoredToken } from "./auth";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

export interface MessageSource {
  title: string;
  category: string;
  score: number;
}

export interface ChatMessage {
  id: number;
  ticket_id: string;
  sender_type: "customer" | "ai" | "human";
  sender_name?: string;
  content: string;
  sources: MessageSource[];
  created_at: string;
}

export interface AgentLog {
  id: number;
  ticket_id: string;
  agent_name: string;
  input_summary?: string;
  output_summary?: string;
  tool_called?: string;
  decision?: string;
  confidence?: number;
  latency_ms: number;
  tokens_used: number;
  error?: string;
  created_at: string;
}

export interface Approval {
  id: number;
  ticket_id: string;
  action: string;
  details: Record<string, any>;
  requested_by: string;
  approved_by?: string;
  status: "pending" | "approved" | "rejected";
  created_at: string;
  resolved_at?: string;
}

export interface Assignment {
  id: number;
  ticket_id: string;
  assigned_to: string;
  assignee_name?: string;
  assigned_by: string;
  reason?: string;
  status: string;
  assigned_at: string;
}

export interface StaffUser {
  id: string;
  name: string;
  email: string;
  role: "agent" | "admin";
}

export interface Ticket {
  id: string;
  customer_id: string;
  customer_name?: string;
  customer_email?: string;
  subject: string;
  category: string;
  priority: "Low" | "Medium" | "High" | "Urgent";
  status: string;
  intent?: string;
  sentiment?: string;
  ai_confidence: number;
  resolved_by?: "ai" | "human" | null;
  assigned_to_name?: string | null;
  created_at: string;
  updated_at: string;
  resolved_at?: string;
  message_count: number;
}

export interface TicketDetail extends Ticket {
  messages: ChatMessage[];
  agent_logs: AgentLog[];
  approvals: Approval[];
  assignments?: Assignment[];
}

export interface MetricsSummary {
  total_tickets: number;
  open_tickets: number;
  ai_resolved_count: number;
  human_resolved_count: number;
  escalated_count: number;
  ai_resolution_rate: number;
  avg_confidence: number;
  avg_response_time_ms: number;
  category_distribution: Record<string, number>;
  priority_distribution: Record<string, number>;
  status_distribution: Record<string, number>;
}

export interface KnowledgeDocument {
  id: string;
  title: string;
  source_file: string;
  category: string;
  chunk_count: number;
  created_at: string;
}

export interface KBSearchResult {
  document_id: string;
  title: string;
  category: string;
  snippet: string;
  score: number;
}

class ApiClient {
  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const token = getStoredToken();
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...(options.headers as Record<string, string>),
    };

    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...options,
      headers,
    });

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || `HTTP Error ${response.status}: ${response.statusText}`);
    }

    return response.json();
  }

  // Auth
  async login(email: string, password: string) {
    return this.request<{ access_token: string; user: any }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  }

  async register(name: string, email: string, password: string, role = "customer") {
    return this.request<{ access_token: string; user: any }>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ name, email, password, role }),
    });
  }

  async getMe() {
    return this.request<any>("/auth/me");
  }

  async listStaff() {
    return this.request<StaffUser[]>("/auth/staff");
  }

  // Chat
  async sendChatMessage(content: string, ticket_id?: string) {
    return this.request<{
      reply: string;
      ticket_id: string;
      status: string;
      category: string;
      priority: string;
      sentiment?: string;
      intent?: string;
      confidence: number;
      sources: MessageSource[];
      needs_human: boolean;
      needs_clarification: boolean;
      escalation_reason?: string;
    }>("/chat/message", {
      method: "POST",
      body: JSON.stringify({ content, ticket_id }),
    });
  }

  async getTicketMessages(ticket_id: string) {
    return this.request<ChatMessage[]>(`/chat/${ticket_id}/messages`);
  }

  // Tickets
  async listTickets(filters: { status?: string; priority?: string; category?: string; resolved_by?: string; search?: string } = {}) {
    const params = new URLSearchParams();
    if (filters.status && filters.status !== "all") params.append("status", filters.status);
    if (filters.priority && filters.priority !== "all") params.append("priority", filters.priority);
    if (filters.category && filters.category !== "all") params.append("category", filters.category);
    if (filters.resolved_by && filters.resolved_by !== "all") params.append("resolved_by", filters.resolved_by);
    if (filters.search) params.append("search", filters.search);

    const qs = params.toString() ? `?${params.toString()}` : "";
    return this.request<Ticket[]>(`/tickets${qs}`);
  }

  async getTicketDetail(id: string) {
    return this.request<TicketDetail>(`/tickets/${id}`);
  }

  async createTicket(subject: string, category = "Other", priority = "Medium", initial_message?: string) {
    return this.request<Ticket>("/tickets", {
      method: "POST",
      body: JSON.stringify({ subject, category, priority, initial_message }),
    });
  }

  async updateTicket(id: string, updates: Partial<Ticket>) {
    return this.request<Ticket>(`/tickets/${id}`, {
      method: "PATCH",
      body: JSON.stringify(updates),
    });
  }

  async replyToTicket(id: string, content: string) {
    return this.request<ChatMessage>(`/tickets/${id}/reply`, {
      method: "POST",
      body: JSON.stringify({ content }),
    });
  }

  async escalateTicket(id: string, reason: string) {
    return this.request<{ message: string; ticket_id: string; status?: string; assigned_to?: string }>(`/tickets/${id}/escalate`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  }

  async assignTicket(id: string, assigned_to: string, reason?: string) {
    return this.request<{ message: string; assignment_id: number; assignee_name: string }>(`/tickets/${id}/assign`, {
      method: "POST",
      body: JSON.stringify({ assigned_to, reason }),
    });
  }

  async getAgentLogs(ticketId: string) {
    return this.request<AgentLog[]>(`/tickets/${ticketId}/agent-logs`);
  }

  async rerunAgentWorkflow(ticketId: string) {
    return this.request<any>(`/agent/run/${ticketId}`, {
      method: "POST",
    });
  }

  // Approvals
  async listApprovals(status?: string) {
    const qs = status ? `?status=${status}` : "";
    return this.request<Approval[]>(`/approvals${qs}`);
  }

  async decideApproval(id: number, decision: "approve" | "reject", note?: string) {
    return this.request<Approval>(`/approvals/${id}/decision`, {
      method: "POST",
      body: JSON.stringify({ decision, note }),
    });
  }

  // KB
  async listKBDocuments() {
    return this.request<KnowledgeDocument[]>("/kb/documents");
  }

  async uploadKBDocument(title: string, category: string, content: string) {
    return this.request<KnowledgeDocument>("/kb/documents", {
      method: "POST",
      body: JSON.stringify({ title, category, content }),
    });
  }

  async deleteKBDocument(id: string) {
    return this.request<{ message: string }>(`/kb/documents/${id}`, {
      method: "DELETE",
    });
  }

  async searchKB(query: string, top_k = 4, category?: string) {
    return this.request<KBSearchResult[]>("/kb/search", {
      method: "POST",
      body: JSON.stringify({ query, top_k, category }),
    });
  }

  // Metrics
  async getMetricsSummary() {
    return this.request<MetricsSummary>("/metrics/summary");
  }
}

export const api = new ApiClient();
