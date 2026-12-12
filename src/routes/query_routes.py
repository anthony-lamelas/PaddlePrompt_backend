"""Query-related routes."""

import logging

from flask import Blueprint, request, jsonify
from pydantic import ValidationError
from werkzeug.exceptions import HTTPException

from ..models.requests import QueryRequest, ClearSessionRequest
from ..models.responses import QueryResponse, ErrorResponse, SessionsInfoResponse
from ..services.query_service import QueryService
from ..services.session_service import SessionService

query_bp = Blueprint('query', __name__)

logger = logging.getLogger(__name__)

# Initialize services (singleton pattern)
query_service = QueryService()
session_service = SessionService()


@query_bp.route('/query', methods=['OPTIONS'])
def query_options():
    """Handle CORS preflight request for query endpoint.
    
    Returns:
        Empty response with 200 status
    """
    return '', 200


@query_bp.route('/query', methods=['GET'])
def query_get_info():
    """Information about the query endpoint.
    
    Returns:
        JSON with endpoint documentation
    """
    return jsonify({
        "message": "Send a POST request with JSON containing a 'question' field",
        "example": {
            "question": "What is the best material for a concrete canoe?",
            "session_id": "optional-session-id",
            "conversation_history": []
        },
        "endpoint": "/query",
        "method": "POST"
    })


@query_bp.route('/query', methods=['POST'])
def query_endpoint():
    """Query the document database.
    
    Request Body:
        QueryRequest: Contains question, session_id, and conversation_history
        
    Returns:
        QueryResponse: Contains the answer and status
        ErrorResponse: Contains error message if request fails
    """
    try:
        if not request.is_json:
            return jsonify(ErrorResponse(
                error="Request must be JSON"
            ).dict()), 400
        
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify(ErrorResponse(
                error="Request body must be a JSON object"
            ).dict()), 400
        
        # Validate request using Pydantic model
        try:
            query_request = QueryRequest(**data)
        except ValidationError as e:
            return jsonify(ErrorResponse(
                error=f"Validation error: {str(e)}"
            ).dict()), 400
        
        # Convert Pydantic models to dicts for service layer
        conversation_history = [
            msg.dict() for msg in (query_request.conversation_history or [])
        ]
        
        # Use default session ID if not provided
        session_id = query_request.session_id or "default"
        
        # Get current session history
        session_history = session_service.get_session(session_id)
        
        # Merge with provided history (use the more recent one)
        if conversation_history:
            session_history = conversation_history
        
        # Query the documents
        answer = query_service.query_documents_with_history(
            query_request.question,
            session_history
        )
        
        # Update session with new conversation
        session_service.update_session(
            session_id,
            session_history,
            query_request.question,
            answer
        )
        
        return jsonify(QueryResponse(
            answer=answer
        ).dict())
        
    except HTTPException:
        raise  # e.g. 413 when the body exceeds MAX_CONTENT_LENGTH
    except Exception:
        logger.exception("Unhandled error in %s", request.path)
        return jsonify(ErrorResponse(
            error="Internal server error"
        ).dict()), 500


@query_bp.route('/clear-session', methods=['POST'])
def clear_session():
    """Clear conversation session.
    
    Request Body:
        ClearSessionRequest: Optional session_id to clear
        
    Returns:
        JSON response with result message
    """
    try:
        data = request.get_json(silent=True) if request.is_json else {}
        if not isinstance(data, dict):
            data = {}
        
        # Validate request
        try:
            clear_request = ClearSessionRequest(**data)
        except ValidationError as e:
            return jsonify(ErrorResponse(
                error=f"Validation error: {str(e)}"
            ).dict()), 400
        
        result = session_service.clear_session(clear_request.session_id)
        return jsonify(result)
            
    except HTTPException:
        raise  # e.g. 413 when the body exceeds MAX_CONTENT_LENGTH
    except Exception:
        logger.exception("Unhandled error in %s", request.path)
        return jsonify(ErrorResponse(
            error="Internal server error"
        ).dict()), 500


@query_bp.route('/sessions-info', methods=['GET'])
def sessions_info():
    """Get information about active sessions.
    
    Returns:
        SessionsInfoResponse: Information about active sessions
    """
    info = session_service.get_sessions_info()
    return jsonify(SessionsInfoResponse(**info).dict())
