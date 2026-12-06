"""Deterministic offline fixture for the local dashboard. No model or tools."""
import os

def enabled():
    return os.environ.get("AGENT_OS_DEMO") == "1"

def respond(system, text):
    if not enabled():
        raise RuntimeError("Demo mode not enabled")
    excerpt = " ".join(text.split())[:180]
    if "technical clarification" in system.lower():
        return ("[DEMO — not an AI response]\nThanks, I received your request. "
                "Could you confirm the expected behavior and affected page? "
                "No messages have been sent.\nInput: "+excerpt)
    return ("[DEMO — deterministic test fixture]\n"
            "1. Record the request in its project.\n"
            "2. Identify requirements and missing evidence.\n"
            "3. Prepare a proposed change and acceptance tests.\n"
            "4. Review the result before executing any action.\n"
            "Input: "+excerpt+"\nNo inference, tools or network calls were made.")
