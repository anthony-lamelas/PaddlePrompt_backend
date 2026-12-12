"""Flask API server for the document query system."""

from collections import OrderedDict
from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.exceptions import HTTPException
import logging
import os
from dotenv import load_dotenv
from src.query import query_documents_with_history

load_dotenv()

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 256 * 1024  # Reject request bodies over 256KB

logger = logging.getLogger(__name__)

MAX_SESSIONS = 1000
MAX_SESSION_ID_LENGTH = 128
MAX_HISTORY_MESSAGES = 10
MAX_MESSAGE_CHARS = 8000

conversation_sessions = OrderedDict()


def validate_conversation_history(history):
    """Return an error message if the client-supplied history is malformed, else None."""
    if not isinstance(history, list):
        return "'conversation_history' must be a list"
    for msg in history[-MAX_HISTORY_MESSAGES:]:
        if not isinstance(msg, dict):
            return "Each conversation message must be an object"
        if msg.get('role') not in ('user', 'assistant'):
            return "Message role must be either 'user' or 'assistant'"
        content = msg.get('content')
        if not isinstance(content, str):
            return "Message content must be a string"
        if len(content) > MAX_MESSAGE_CHARS:
            return f"Message content too long. Maximum length is {MAX_MESSAGE_CHARS} characters"
    return None

if os.environ.get('FLASK_ENV') == 'production':
    CORS(app, origins=[
        "https://paddleprompt.onrender.com",  
    ], 
    methods=['GET', 'POST', 'OPTIONS'],
    allow_headers=['Content-Type', 'Authorization'],
    supports_credentials=True)
else:
    CORS(app, 
         origins="*", 
         methods=['GET', 'POST', 'OPTIONS'],  
         allow_headers=['Content-Type', 'Authorization'], 
         supports_credentials=False) 

@app.after_request
def after_request(response):
    if os.environ.get('FLASK_ENV') == 'production':
        response.headers.add('Access-Control-Allow-Origin', 'https://paddleprompt.onrender.com')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
        response.headers.add('Access-Control-Allow-Methods', 'GET,POST,OPTIONS')
        response.headers.add('Access-Control-Allow-Credentials', 'true')
    else:
        response.headers.add('Access-Control-Allow-Origin', '*')
        response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
        response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({"status": "healthy", "message": "API is running"})

@app.route('/query', methods=['OPTIONS'])
def query_options():
    """Handle CORS preflight request for query endpoint."""
    return '', 200

@app.route('/query', methods=['POST'])
def query_endpoint():
    try:
        if not request.is_json:
            return jsonify({
                "error": "Request must be JSON",
                "status": "error"
            }), 400
        
        data = request.get_json(silent=True)
        
        if not isinstance(data, dict):
            return jsonify({
                "error": "Request body must be a JSON object",
                "status": "error"
            }), 400
        
        if 'question' not in data:
            return jsonify({
                "error": "Missing 'question' field in request",
                "status": "error"
            }), 400
        
        if not isinstance(data['question'], str):
            return jsonify({
                "error": "'question' must be a string",
                "status": "error"
            }), 400
        
        question = data['question'].strip()
        session_id = data.get('session_id', 'default')
        conversation_history = data.get('conversation_history', [])
        
        if not isinstance(session_id, str) or len(session_id) > MAX_SESSION_ID_LENGTH:
            return jsonify({
                "error": f"'session_id' must be a string of at most {MAX_SESSION_ID_LENGTH} characters",
                "status": "error"
            }), 400
        
        history_error = validate_conversation_history(conversation_history)
        if history_error:
            return jsonify({
                "error": history_error,
                "status": "error"
            }), 400
        
        if not question:
            return jsonify({
                "error": "Question cannot be empty",
                "status": "error"
            }), 400
        
        MAX_WORDS = 500
        word_count = len(question.split())
        if word_count > MAX_WORDS:
            return jsonify({
                "error": f"Question too long. Maximum length is {MAX_WORDS} words. Current word count: {word_count}",
                "status": "error"
            }), 400
        
        conversation_sessions[session_id] = conversation_history[-MAX_HISTORY_MESSAGES:]  # Last 10 messages (5 exchanges)
        conversation_sessions.move_to_end(session_id)
        while len(conversation_sessions) > MAX_SESSIONS:
            conversation_sessions.popitem(last=False)  # Evict least recently used session
        
        answer = query_documents_with_history(question, conversation_sessions[session_id])
        
        conversation_sessions[session_id].extend([
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer}
        ])
        
        return jsonify({
            "answer": answer,
            "status": "success"
        })
        
    except HTTPException:
        raise  # e.g. 413 when the body exceeds MAX_CONTENT_LENGTH
    except Exception:
        logger.exception("Unhandled error in %s", request.path)
        return jsonify({
            "error": "Internal server error",
            "status": "error"
        }), 500

@app.route('/query', methods=['GET'])
def query_get_info():
    """Information about the query endpoint."""
    return jsonify({
        "message": "Send a POST request with JSON containing a 'question' field",
        "example": {
            "question": "What is the best basketball player in the world?"
        },
        "endpoint": "/query",
        "method": "POST"
    })

@app.route('/clear-session', methods=['POST'])
def clear_session():

    try:
        data = request.get_json(silent=True) if request.is_json else {}
        if not isinstance(data, dict):
            data = {}
        session_id = data.get('session_id')
        
        if session_id:
            if isinstance(session_id, str) and session_id in conversation_sessions:
                del conversation_sessions[session_id]
                return jsonify({
                    "message": "Session cleared successfully",
                    "status": "success"
                })
            else:
                return jsonify({
                    "message": "Session not found",
                    "status": "success"  
                })
        else:
           
            import time
            current_time = time.time()
            sessions_to_remove = []

            if len(conversation_sessions) > 100:  
                session_items = list(conversation_sessions.items())
                sessions_to_keep = session_items[-50:]
                conversation_sessions.clear()
                conversation_sessions.update(sessions_to_keep)
                
                removed_count = len(session_items) - 50
                return jsonify({
                    "message": f"Cleaned up {removed_count} old sessions",
                    "status": "success"
                })
            
            return jsonify({
                "message": "No cleanup needed",
                "status": "success"
            })
            
    except HTTPException:
        raise  # e.g. 413 when the body exceeds MAX_CONTENT_LENGTH
    except Exception:
        logger.exception("Unhandled error in %s", request.path)
        return jsonify({
            "error": "Internal server error",
            "status": "error"
        }), 500

@app.route('/sessions-info', methods=['GET'])
def sessions_info():
    """Get information about active sessions."""
    return jsonify({
        "active_sessions": len(conversation_sessions),
        "status": "success"
    })

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    
    app.run(
        host='0.0.0.0',
        port=port,
        debug=False  
    ) 