"""Refactored Flask API server for the document query system."""

from flask import Flask
from flask_cors import CORS
import os
from dotenv import load_dotenv

from src.routes import register_blueprints

load_dotenv()

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 256 * 1024  # Reject request bodies over 256KB

# ==================== CORS Configuration ====================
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
    """Add CORS headers to response."""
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


# Register all blueprints
register_blueprints(app)


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    # Debug mode (Werkzeug debugger) is opt-in and only ever bound to localhost
    debug = os.environ.get('FLASK_DEBUG') == '1'
    
    app.run(
        host='127.0.0.1' if debug else '0.0.0.0',
        port=port,
        debug=debug
    )
