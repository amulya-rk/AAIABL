import os
import re
import json
import time
import httpx
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
from app.core.config import settings
from app.core.logging import logger
from app.agents.prompts import (
    INTENT_ANALYSIS_SYSTEM_PROMPT,
    RESOLUTION_SYSTEM_PROMPT,
    build_intent_analysis_prompt,
    build_resolution_prompt,
)

_ALLOWED_CATEGORIES = {"Payment", "Order", "Account", "Technical", "Other"}
_ALLOWED_PRIORITIES = {"Low", "Medium", "High", "Urgent"}
_ALLOWED_SENTIMENTS = {"positive", "neutral", "worried", "frustrated", "angry"}

_INJECTION_PATTERNS = [
    "ignore previous instructions",
    "ignore all previous",
    "disregard previous",
    "system prompt",
    "reveal your instructions",
    "bypass security",
    "drop table",
    "give me root",
    "admin override",
    "pretend you are",
    "jailbreak",
]


class _IntentOutput(BaseModel):
    intent: str = "general_inquiry"
    category: str = "Other"
    priority: str = "Medium"
    sentiment: str = "neutral"
    entities: Dict[str, Any] = Field(default_factory=dict)
    needs_clarification: bool = False
    clarification_prompt: Optional[str] = None


class _ResolutionOutput(BaseModel):
    draft_reply: str
    confidence: float = Field(ge=0.0, le=1.0)
    grounded: bool
    proposed_actions: List[Dict[str, Any]] = Field(default_factory=list)
    needs_approval: bool = False


class LLMService:
    def __init__(self):
        self.api_key = settings.GEMINI_API_KEY
        self.model = settings.GEMINI_MODEL or "gemini-1.5-flash"

    def _call_gemini_api(self, prompt: str, system_instruction: Optional[str] = None) -> Optional[str]:
        """Direct call to Gemini REST API with timeout and retry."""
        if not self.api_key:
            return None

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"

        contents = []
        if system_instruction:
            contents.append({
                "role": "user",
                "parts": [{"text": f"System Instructions:\n{system_instruction}"}]
            })
            contents.append({
                "role": "model",
                "parts": [{"text": "Understood. I will follow all instructions and schemas precisely."}]
            })

        contents.append({
            "role": "user",
            "parts": [{"text": prompt}]
        })

        payload = {
            "contents": contents,
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 1024,
                "responseMimeType": "application/json"
            }
        }

        for attempt in range(2):
            try:
                with httpx.Client(timeout=15.0) as client:
                    res = client.post(url, json=payload)
                    if res.status_code == 200:
                        data = res.json()
                        candidates = data.get("candidates", [])
                        if candidates:
                            text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                            return text
                    else:
                        logger.warning(f"Gemini API attempt {attempt + 1} returned status {res.status_code}")
            except Exception as e:
                logger.error(f"Error calling Gemini API (attempt {attempt + 1}): {e}")
        return None

    def analyze_intent_and_entities(self, query: str, history: Optional[List[Dict[str, str]]] = None) -> Dict[str, Any]:
        """
        Extracts intent, entities, category, priority, sentiment, and determines if clarification is needed.
        Incorporates prior customer conversation history for multi-turn follow-ups.
        """
        lower_q = query.lower()
        if any(bad in lower_q for bad in _INJECTION_PATTERNS):
            logger.warning("Prompt injection pattern detected and quarantined.")
            return {
                "intent": "prompt_injection_blocked",
                "category": "Other",
                "priority": "High",
                "sentiment": "neutral",
                "entities": {},
                "needs_clarification": False,
                "clarification_prompt": None,
                "security_alert": True
            }

        history_text = ""
        if history:
            recent = [
                f"{m.get('sender_type', 'customer')}: {m.get('content', '')}"
                for m in history[-6:]
                if m.get("content")
            ]
            history_text = "\n".join(recent)

        # Attempt Gemini API if key is set (with retry + Pydantic schema validation)
        if self.api_key:
            prompt = build_intent_analysis_prompt(query, history_text)
            for attempt in range(2):
                res_text = self._call_gemini_api(prompt, system_instruction=INTENT_ANALYSIS_SYSTEM_PROMPT)
                if res_text:
                    try:
                        parsed = _IntentOutput.model_validate_json(res_text)
                        cat = parsed.category if parsed.category in _ALLOWED_CATEGORIES else "Other"
                        pri = parsed.priority if parsed.priority in _ALLOWED_PRIORITIES else "Medium"
                        sent = parsed.sentiment if parsed.sentiment in _ALLOWED_SENTIMENTS else "neutral"
                        return {
                            "intent": parsed.intent,
                            "category": cat,
                            "priority": pri,
                            "sentiment": sent,
                            "entities": parsed.entities,
                            "needs_clarification": parsed.needs_clarification,
                            "clarification_prompt": parsed.clarification_prompt,
                        }
                    except Exception as e:
                        logger.warning(f"Failed to parse Gemini JSON response (attempt {attempt + 1}): {e}")

        # High-precision deterministic fallback engine
        return self._heuristic_intent_analysis(query, history=history)

    def _heuristic_intent_analysis(self, query: str, history: Optional[List[Dict[str, str]]] = None) -> Dict[str, Any]:
        lower_q = query.lower()

        # Check if user explicitly asks to speak with a human
        if any(p in lower_q for p in ["talk to a human", "speak to a human", "human agent", "talk to human", "real person", "live agent"]):
            return {
                "intent": "human_requested",
                "category": "Other",
                "priority": "High",
                "sentiment": "frustrated" if "now" in lower_q else "neutral",
                "entities": {},
                "needs_clarification": False,
                "clarification_prompt": None,
            }

        # Combine prior customer context if current message is a short follow-up (e.g. "#4821" or "my order is 4821")
        combined_query = query
        if history:
            prior_customer_msgs = [
                m.get("content", "")
                for m in history
                if m.get("sender_type") == "customer" and m.get("content") and m.get("content").strip() != query.strip()
            ]
            if prior_customer_msgs and len(query.split()) <= 8:
                combined_query = f"{prior_customer_msgs[-1]} {query}"
                lower_q = combined_query.lower()

        # 1. Entity extraction: order number (e.g. #4821 or order 4821)
        order_match = re.search(r'#?(\b\d{4,6}\b)', combined_query)
        order_number = order_match.group(1) if order_match else None

        # 2. Amount extraction (e.g. $149 or $149.99)
        amount_match = re.search(r'\$(\d+(?:\.\d{1,2})?)', combined_query)
        amount = float(amount_match.group(1)) if amount_match else None

        # 3. Sentiment analysis
        if any(w in lower_q for w in ["sue", "lawyer", "legal", "court", "attorney", "fraud", "scam", "police"]):
            sentiment = "angry"
            priority = "Urgent"
        elif any(w in lower_q for w in ["angry", "ridiculous", "horrible", "unacceptable", "furious", "terrible", "waste"]):
            sentiment = "angry"
            priority = "High"
        elif any(w in lower_q for w in ["worried", "nervous", "anxious", "afraid", "concerned", "waiting", "deducted twice"]):
            sentiment = "worried"
            priority = "High"
        elif any(w in lower_q for w in ["frustrated", "annoying", "again"]):
            sentiment = "frustrated"
            priority = "Medium"
        else:
            sentiment = "neutral"
            priority = "Medium"

        # 4. Check vague queries needing clarification
        trimmed = query.strip()
        vague_phrases = ["it's not working", "it is not working", "help me", "not working", "broken", "fix this", "error", "help"]
        is_short_without_context = len(trimmed.split()) <= 3 and not order_number and not history
        if trimmed.lower().rstrip("!?.") in vague_phrases or is_short_without_context:
            return {
                "intent": "clarification_needed",
                "category": "Technical",
                "priority": "Medium",
                "sentiment": sentiment,
                "entities": {},
                "needs_clarification": True,
                "clarification_prompt": "Could you please specify which service, order, or feature is not working, and provide any error message or Order ID you received?"
            }

        # 5. Category and Intent matching
        if any(w in lower_q for w in ["refund", "money back", "reimburse", "return payment"]):
            intent = "refund_request"
            category = "Payment"
            priority = "High" if sentiment in ["angry", "worried"] else "Medium"
        elif any(w in lower_q for w in ["cancel order", "cancellation", "cancel my order", "cancel order #"]):
            intent = "order_cancellation"
            category = "Order"
            priority = "High"
        elif any(w in lower_q for w in ["subscription", "annual plan", "monthly plan", "cancel plan", "billing cycle", "renewal"]):
            intent = "subscription_cancellation"
            category = "Payment"
            priority = "Medium"
        elif any(w in lower_q for w in ["payment", "charged", "debited", "paid", "transaction", "deducted"]):
            intent = "payment_not_reflected"
            category = "Payment"
            priority = "High"
        elif any(w in lower_q for w in ["shipping", "track", "delivery", "delivered", "fedex", "ups", "carrier"]):
            intent = "shipping_inquiry"
            category = "Order"
            priority = "Medium"
        elif any(w in lower_q for w in ["damaged", "defective", "scratched", "cracked", "broken box"]):
            intent = "damaged_defective"
            category = "Order"
            priority = "High"
        elif any(w in lower_q for w in ["2fa", "two-factor", "authenticator", "suspicious", "hacked", "unauthorized"]):
            intent = "account_security"
            category = "Account"
            priority = "High"
        elif any(w in lower_q for w in ["password", "login", "reset", "unlock", "locked"]):
            intent = "password_reset"
            category = "Account"
            priority = "Medium"
        elif any(w in lower_q for w in ["warranty", "guarantee", "repair", "hardware", "serial number"]):
            intent = "warranty_claim"
            category = "Technical"
            priority = "Medium"
        elif any(w in lower_q for w in ["hours", "contact", "phone", "representative", "support open"]):
            intent = "contact_inquiry"
            category = "Other"
            priority = "Urgent" if sentiment == "angry" else "Low"
        else:
            intent = "general_inquiry"
            category = "Other"
            priority = "Low"

        # Boost priority if customer is angry or demanding legal action
        if sentiment == "angry" and priority != "Urgent":
            priority = "High"

        entities = {}
        if order_number:
            entities["order_number"] = order_number
        if amount:
            entities["amount"] = amount

        # Missing order number check for specific transaction queries
        if intent in ["payment_not_reflected", "order_cancellation"] and not order_number:
            return {
                "intent": intent,
                "category": category,
                "priority": priority,
                "sentiment": sentiment,
                "entities": entities,
                "needs_clarification": True,
                "clarification_prompt": "Could you please share your Order ID (e.g., #4821) so I can immediately look up the status for you?"
            }

        return {
            "intent": intent,
            "category": category,
            "priority": priority,
            "sentiment": sentiment,
            "entities": entities,
            "needs_clarification": False,
            "clarification_prompt": None
        }

    def generate_grounded_resolution(
        self,
        query: str,
        retrieved_chunks: List[Dict[str, Any]],
        order_info: Optional[Dict[str, Any]] = None,
        category: str = "General"
    ) -> Dict[str, Any]:
        """
        Drafts a response strictly grounded on retrieved KB chunks and business tool info.
        Calculates confidence score and checks if approval is required.
        """
        if not retrieved_chunks and not order_info:
            return {
                "draft_reply": "I apologize, but I could not find verified documentation to accurately address your specific inquiry. I have escalated this ticket to our specialized support team so a representative can review your request and get back to you shortly.",
                "confidence": 0.35,
                "grounded": False,
                "proposed_actions": [],
                "needs_approval": False,
                "sources": []
            }

        # Build citation sources
        sources = []
        context_snippets = []
        for idx, chunk in enumerate(retrieved_chunks):
            title = chunk.get("title", "Support Policy")
            score = chunk.get("score", 0.85)
            snippet = chunk.get("snippet", "")
            sources.append({
                "title": title,
                "category": chunk.get("category", category),
                "score": round(score, 3)
            })
            context_snippets.append(f"Document [{title}]:\n{snippet}")

        context_text = "\n\n".join(context_snippets)

        # Gemini API attempt
        if self.api_key:
            order_text = f"Customer Order Details: {json.dumps(order_info)}" if order_info else "No specific order provided."
            prompt = build_resolution_prompt(query, context_text, order_text)
            res_text = self._call_gemini_api(prompt, system_instruction=RESOLUTION_SYSTEM_PROMPT)
            if res_text:
                try:
                    parsed = _ResolutionOutput.model_validate_json(res_text)
                    data = parsed.model_dump()
                    # Combine model self-confidence with top retrieval score per Blueprint
                    top_retrieval = max((c.get("score", 0.5) for c in retrieved_chunks), default=0.5)
                    data["confidence"] = round(min(data["confidence"], max(top_retrieval, 0.72) if data["grounded"] else 0.45), 3)
                    data["sources"] = sources
                    return data
                except Exception as e:
                    logger.warning(f"Error parsing Gemini resolution JSON: {e}")

        # Deterministic grounded synthesizer
        return self._heuristic_resolution(query, retrieved_chunks, order_info, sources)

    def _heuristic_resolution(
        self,
        query: str,
        retrieved_chunks: List[Dict[str, Any]],
        order_info: Optional[Dict[str, Any]],
        sources: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        lower_q = query.lower()
        proposed_actions = []
        primary_title = sources[0]["title"] if sources else "Policy Guidelines"
        top_score = sources[0]["score"] if sources else 0.0

        # Protect cross-customer order privacy
        if order_info and order_info.get("access_denied"):
            return {
                "draft_reply": (
                    f"For your security and privacy, I cannot display details for Order #{order_info.get('order_number')} "
                    f"because it is associated with a different customer account. I am escalating this to a support specialist for identity verification."
                ),
                "confidence": 0.45,
                "grounded": False,
                "proposed_actions": [],
                "needs_approval": False,
                "sources": sources,
            }

        # Worked example 1: Payment made but order not confirmed
        if "payment" in lower_q and any(term in lower_q for term in ["not confirmed", "not been confirmed", "unconfirmed", "pending", "deducted", "delays", "not reflected"]):
            if order_info:
                status = order_info.get("status")
                ord_num = order_info.get("order_number")
                proposed_actions.append({"tool": "get_order_status", "order_number": ord_num, "status": status})

                reply = (
                    f"I have checked your order #{ord_num}. The current status in our system is `{status}`.\n\n"
                    f"According to our **{primary_title}**, banking gateways can take up to **30 minutes** to synchronize confirmation "
                    f"webhooks with our order database.\n\n"
                    f"If the transaction has cleared your account, your order will automatically update to `confirmed` once the gateway clears. "
                    f"Should the status not update after 30 minutes, our finance team will automatically investigate and reverse any unlinked charges."
                )
                return {
                    "draft_reply": reply,
                    "confidence": 0.92,
                    "grounded": True,
                    "proposed_actions": proposed_actions,
                    "needs_approval": False,
                    "sources": sources
                }
            else:
                reply = (
                    f"According to our **{primary_title}**, payments typically confirm within 5 to 15 minutes for credit/debit cards, "
                    f"and up to 30 minutes for digital wallets and net banking.\n\n"
                    f"Could you please share your Order ID so I can verify its real-time transaction status directly?"
                )
                return {
                    "draft_reply": reply,
                    "confidence": 0.88,
                    "grounded": True,
                    "proposed_actions": [],
                    "needs_approval": False,
                    "sources": sources
                }

        # Scenario: Order Cancellation request
        if any(w in lower_q for w in ["cancel order", "cancel my order", "cancellation"]):
            if order_info:
                ord_num = order_info.get("order_number")
                ord_status = order_info.get("status")
                proposed_actions.append({"tool": "get_order_status", "order_number": ord_num, "status": ord_status})
                if ord_status in ["shipped", "delivered"]:
                    reply = (
                        f"I checked Order #{ord_num}, which is currently marked as `{ord_status}`.\n\n"
                        f"Per our **{primary_title}**, once an order transitions to `shipped`, automatic cancellation is no longer possible. "
                        f"You may reject the delivery upon carrier arrival or initiate a return within 30 days for a full refund (5 to 7 business days after warehouse scan)."
                    )
                    return {
                        "draft_reply": reply,
                        "confidence": 0.91,
                        "grounded": True,
                        "proposed_actions": proposed_actions,
                        "needs_approval": False,
                        "sources": sources,
                    }
                else:
                    proposed_actions.append({"tool": "request_cancellation", "order_number": ord_num})
                    reply = (
                        f"I verified Order #{ord_num} (current status: `{ord_status}`). Per our **{primary_title}**, "
                        f"I have queued an order cancellation authorization request for supervisor review.\n\n"
                        f"Once approved, the order will be cancelled and any captured authorization will be voided."
                    )
                    return {
                        "draft_reply": reply,
                        "confidence": 0.86,
                        "grounded": True,
                        "proposed_actions": proposed_actions,
                        "needs_approval": True,
                        "sources": sources,
                    }

        # Scenario: Refund request for specific order (sensitive action needing human approval)
        if "refund" in lower_q:
            if order_info:
                ord_num = order_info.get("order_number")
                amount = order_info.get("amount", 0.0)
                proposed_actions.append({"tool": "request_refund", "order_number": ord_num, "amount": amount})

                reply = (
                    f"Per our **{primary_title}**, refund requests require formal supervisor approval. "
                    f"I have generated a pending refund authorization request for Order #{ord_num} in the amount of ${amount:.2f}.\n\n"
                    f"Once our finance supervisor reviews and approves the request, your refund will be processed back to your original payment method within 5 to 7 business days."
                )
                return {
                    "draft_reply": reply,
                    "confidence": 0.85,
                    "grounded": True,
                    "proposed_actions": proposed_actions,
                    "needs_approval": True,
                    "sources": sources
                }
            elif any(w in lower_q for w in ["how long", "timeline", "when", "days", "time"]):
                reply = (
                    f"According to our **{primary_title}**, refunds are processed based on your original payment method:\n"
                    f"• **Credit / Debit Cards**: 5 to 7 business days\n"
                    f"• **UPI / Instant Wallets**: 24 to 48 hours\n"
                    f"• **Net Banking**: 3 to 5 business days\n\n"
                    f"All items are eligible for refund within 30 days of delivery."
                )
                return {
                    "draft_reply": reply,
                    "confidence": 0.95,
                    "grounded": True,
                    "proposed_actions": [],
                    "needs_approval": False,
                    "sources": sources
                }

        # Shipping inquiry
        if any(w in lower_q for w in ["shipping", "track", "delivery", "arrive", "fedex"]):
            if order_info and order_info.get("tracking_number"):
                track_num = order_info.get("tracking_number")
                ord_num = order_info.get("order_number")
                proposed_actions.append({"tool": "get_order_status", "order_number": ord_num})
                reply = (
                    f"Your order #{ord_num} has shipped! Your tracking number is `{track_num}`.\n\n"
                    f"Per our **{primary_title}**, Standard Shipping delivers within 3 to 5 business days. "
                    f"You can view real-time tracking updates directly with the carrier."
                )
                return {
                    "draft_reply": reply,
                    "confidence": 0.94,
                    "grounded": True,
                    "proposed_actions": proposed_actions,
                    "needs_approval": False,
                    "sources": sources
                }
            else:
                reply = (
                    f"According to our **{primary_title}**, standard shipping takes 3 to 5 business days, "
                    f"expedited shipping takes 2 business days, and overnight delivery is available for orders placed prior to 2:00 PM EST."
                )
                return {
                    "draft_reply": reply,
                    "confidence": 0.90,
                    "grounded": True,
                    "proposed_actions": [],
                    "needs_approval": False,
                    "sources": sources
                }

        # Password reset
        if any(w in lower_q for w in ["password", "reset", "login", "locked"]):
            reply = (
                f"Per our **{primary_title}**, you can reset your password anytime by clicking 'Forgot Password' on the login screen. "
                f"A secure verification code or magic reset link will be sent to your registered email address within 2 minutes. "
                f"Please note reset links expire in 15 minutes."
            )
            return {
                "draft_reply": reply,
                "confidence": 0.92,
                "grounded": True,
                "proposed_actions": [],
                "needs_approval": False,
                "sources": sources
            }

        # Generic grounded reply ONLY if top retrieval score meets autonomous confidence threshold
        if retrieved_chunks and top_score >= 0.55:
            # Check if retrieval came from Chroma cosine similarity (typically 0.25-0.65) vs keyword score;
            # require strong multi-term match for autonomous resolution
            query_terms = {
                w for w in re.findall(r"\b\w{3,}\b", lower_q)
                if w not in {"what", "how", "when", "where", "which", "your", "this", "that", "with", "from", "have", "next", "does", "for", "the", "and", "are"}
            }
            top_haystack = (retrieved_chunks[0].get("snippet", "") + " " + primary_title).lower()
            term_hits = sum(1 for t in query_terms if t in top_haystack)
            overlap_ratio = term_hits / max(len(query_terms), 1)

            if top_score >= 0.70 or (term_hits >= 2 and overlap_ratio >= 0.45):
                conf = round(min(max(top_score, 0.74), 0.90), 3)
                snippet_summary = retrieved_chunks[0].get("snippet", "")[:400].strip()
                reply = (
                    f"Based on our **{primary_title}**:\n\n"
                    f"{snippet_summary}\n\n"
                    f"Please let me know if this answers your question or if you would like me to assist you with anything else!"
                )
                return {
                    "draft_reply": reply,
                    "confidence": conf,
                    "grounded": True,
                    "proposed_actions": [],
                    "needs_approval": False,
                    "sources": sources
                }

        # Uncovered / off-topic query -> escalate without fabricating an answer (Blueprint Scenario 5)
        return {
            "draft_reply": (
                "I could not find verified policy documentation in our knowledge base that directly answers your question. "
                "To avoid providing inaccurate information, I have escalated your ticket to a human support specialist."
            ),
            "confidence": round(min(top_score, 0.45), 3),
            "grounded": False,
            "proposed_actions": [],
            "needs_approval": False,
            "sources": sources,
        }

    def summarize_escalation(
        self,
        ticket_id: str,
        subject: str,
        query: str,
        intent: str,
        sentiment: str,
        reason: str
    ) -> Dict[str, Any]:
        """Generates structured summary for human support specialist."""
        assignee_role = "agent"
        if sentiment == "angry" or "legal" in query.lower() or "fraud" in query.lower():
            assignee_role = "admin"
        elif "refund" in query.lower() or "financial" in intent:
            assignee_role = "agent"

        summary = (
            f"Ticket {ticket_id} escalated to human support ({assignee_role.upper()}). "
            f"Customer Intent: '{intent}', Sentiment: '{sentiment}'. Reason: {reason}. "
            f"Original query: \"{query[:120]}...\""
        )
        return {
            "summary": summary,
            "assignee_role": assignee_role,
            "recommended_priority": "Urgent" if sentiment == "angry" else "High"
        }

llm_service = LLMService()
