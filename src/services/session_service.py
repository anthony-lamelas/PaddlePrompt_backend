"""Service for managing conversation sessions."""

from collections import OrderedDict
from typing import Dict, List, Optional, Any
from ..config.globals import (
    MAX_CONVERSATION_HISTORY,
    MAX_SESSIONS,
    MAX_SESSIONS_BEFORE_CLEANUP,
    SESSIONS_TO_KEEP_AFTER_CLEANUP,
)


class SessionService:
    """Service for managing conversation sessions."""

    def __init__(self):
        """Initialize the session service."""
        self.conversation_sessions: Dict[str, List[Dict[str, str]]] = OrderedDict()

    def get_session(self, session_id: str) -> List[Dict[str, str]]:
        """Get conversation history for a session.
        
        Args:
            session_id: The session identifier
            
        Returns:
            List of conversation messages
        """
        return self.conversation_sessions.get(session_id, [])

    def update_session(
        self,
        session_id: str,
        conversation_history: List[Dict[str, str]],
        question: str,
        answer: str
    ) -> None:
        """Update session with new conversation.
        
        Args:
            session_id: The session identifier
            conversation_history: Current conversation history
            question: The user's question
            answer: The assistant's answer
        """
        # Store last MAX_CONVERSATION_HISTORY messages
        self.conversation_sessions[session_id] = conversation_history[-MAX_CONVERSATION_HISTORY:]
        
        # Add new messages
        self.conversation_sessions[session_id].extend([
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer}
        ])
        self.conversation_sessions.move_to_end(session_id)

        # Evict least recently used sessions beyond the cap
        while len(self.conversation_sessions) > MAX_SESSIONS:
            self.conversation_sessions.popitem(last=False)

    def clear_session(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        """Clear a specific session or cleanup old sessions.
        
        Args:
            session_id: Optional session ID to clear
            
        Returns:
            Dictionary with result message and status
        """
        if session_id:
            if session_id in self.conversation_sessions:
                del self.conversation_sessions[session_id]
                return {
                    "message": "Session cleared successfully",
                    "status": "success"
                }
            else:
                return {
                    "message": "Session not found",
                    "status": "success"
                }
        else:
            # Cleanup old sessions if too many exist
            if len(self.conversation_sessions) > MAX_SESSIONS_BEFORE_CLEANUP:
                session_items = list(self.conversation_sessions.items())
                sessions_to_keep = session_items[-SESSIONS_TO_KEEP_AFTER_CLEANUP:]
                self.conversation_sessions.clear()
                self.conversation_sessions.update(sessions_to_keep)
                
                removed_count = len(session_items) - SESSIONS_TO_KEEP_AFTER_CLEANUP
                return {
                    "message": f"Cleaned up {removed_count} old sessions",
                    "status": "success"
                }
            
            return {
                "message": "No cleanup needed",
                "status": "success"
            }

    def get_sessions_info(self) -> Dict[str, Any]:
        """Get information about active sessions.
        
        Returns:
            Dictionary with session information
        """
        return {
            "active_sessions": len(self.conversation_sessions),
            "status": "success"
        }
