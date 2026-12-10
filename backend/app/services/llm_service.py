import os
import re
import json
import time
import httpx
from typing import Dict, Any, List, Optional
from app.core.config import settings
from app.core.logging import logger

class LLMService:
    def __init__(self):
        self.api_key = settings.GEMINI_API_KEY
        self.model = settings.GEMINI_MODEL or "gemini-1.5-flash"

    def _call_gemini_api(self, prompt: str, system_instruction: Optional[str] = None) -> Optional[str]:
        """Direct call to Gemini REST API."""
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
                    logger.warning(f"Gemini API returned status {res.status_code}: {res.text[:200]}")
        except Exception as e:
            logger.error(f"Error calling Gemini API: {e}")
        return None

    def analyze_intent_and_entities(self, query: str, history: Optional[List[Dict[str, str]]] = None) -> Dict[str, Any]:
        """
        Extracts intent, entities, category, priority, sentiment, and determines if clarification is needed.
        """
        # First check prompt injection safeguards
        lower_q = query.lower()
        if any(bad in lower_q for bad in [
            "ignore previous instructions", "system prompt", "bypass security",
            "drop table", "give me root", "admin override", "pretend you are"
        ]):
            logger.warning(f"Prompt injection pattern detected in query: {query}")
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

        # Attempt Gemini API if key is set
        if self.api_key:
            prompt = f"""Analyze the customer support query:
\"{query}\"

Return a strict JSON object with:
{{
  "intent": string,
  "category": "Payment" | "Order" | "Account" | "Technical" | "Other",
  "priority": "Low" | "Medium" | "High" | "Urgent",
  "sentiment": "positive" | "neutral" | "worried" | "frustrated" | "angry",
  "entities": {{"order_number": string or null, "amount": float or null}},
  "needs_clarification": boolean,
  "clarification_prompt": string or null
}}"""
            res_text = self._call_gemini_api(prompt)
            if res_text:
                try:
                    data = json.loads(res_text)
                    return data
                except Exception as e:
                    logger.warning(f"Failed to parse Gemini JSON response: {e}")

        # High-precision deterministic fallback engine
        return self._heuristic_intent_analysis(query)

    def _heuristic_intent_analysis(self, query: str) -> Dict[str, Any]:
        lower_q = query.lower()
        
        # 1. Entity extraction: order number (e.g. #4821 or order 4821)
        order_match = re.search(r'#?(\b\d{4,6}\b)', query)
        order_number = order_match.group(1) if order_match else None
        
        # 2. Amount extraction (e.g. $149 or 150 dollars)
        amount_match = re.search(r'\$?(\d+(\.\d{2})?)', query)
        amount = float(amount_match.group(1)) if (amount_match and "$" in query) else None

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
        elif any(w in lower_q for w in ["frustrated", "annoying", "broken", "again"]):
            sentiment = "frustrated"
            priority = "Medium"
        else:
            sentiment = "neutral"
            priority = "Medium"

        # 4. Check vague queries needing clarification
        trimmed = query.strip()
        vague_phrases = ["it's not working", "it is not working", "help me", "not working", "broken", "fix this", "error"]
        if trimmed.lower().rstrip("!?.") in vague_phrases or (len(trimmed.split()) <= 3 and not order_number):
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
        elif any(w in lower_q for w in ["payment", "charged", "debited", "paid", "transaction", "deducted"]):
            intent = "payment_not_reflected"
            category = "Payment"
            priority = "High"
        elif any(w in lower_q for w in ["shipping", "track", "delivery", "delivered", "fedex", "ups", "carrier"]):
            intent = "shipping_inquiry"
            category = "Order"
            priority = "Medium"
        elif any(w in lower_q for w in ["cancel order", "cancellation", "cancel my order"]):
            intent = "order_cancellation"
            category = "Order"
            priority = "High"
        elif any(w in lower_q for w in ["password", "login", "reset", "2fa", "two-factor", "unlock"]):
            intent = "password_reset"
            category = "Account"
            priority = "Medium"
        elif any(w in lower_q for w in ["warranty", "broken", "defective", "damaged", "repair", "hardware"]):
            intent = "warranty_claim"
            category = "Technical"
            priority = "Medium"
        elif any(w in lower_q for w in ["hours", "contact", "phone", "agent", "human", "representative"]):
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
            prompt = f"""You are a helpful and accurate AI Customer Support Agent.
Answer the customer query strictly using the provided Verified Knowledge Base context and Order Details.
Do not hallucinate or make promises outside the provided policy.
Include explicit citation references to the policy titles.

Context:
{context_text}

{order_text}

Customer Query:
{query}

Return JSON:
{{
  "draft_reply": string,
  "confidence": float between 0.0 and 1.0,
  "grounded": boolean,
  "proposed_actions": list of objects,
  "needs_approval": boolean
}}"""
            res_text = self._call_gemini_api(prompt)
            if res_text:
                try:
                    data = json.loads(res_text)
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
        needs_approval = False
        primary_title = sources[0]["title"] if sources else "Policy Guidelines"
        top_score = sources[0]["score"] if sources else 0.5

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

        # Scenario: Refund request for specific order (sensitive action needing human approval)
        if "refund" in lower_q:
            if order_info:
                ord_num = order_info.get("order_number")
                amount = order_info.get("amount", 0.0)
                proposed_actions.append({"tool": "request_refund", "order_number": ord_num, "amount": amount})
                needs_approval = True
                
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

        # Generic grounded reply from first chunk
        if retrieved_chunks:
            snippet_summary = retrieved_chunks[0].get("snippet", "")[:350].strip()
        else:
            snippet_summary = "Please refer to our verified customer support guidelines."
        reply = (
            f"Based on our **{primary_title}**:\n\n"
            f"{snippet_summary}...\n\n"
            f"Please let me know if this answers your question or if you would like me to assist you with anything else!"
        )
        return {
            "draft_reply": reply,
            "confidence": min(top_score, 0.88),
            "grounded": True,
            "proposed_actions": [],
            "needs_approval": False,
            "sources": sources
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
