import os
import ssl
import nltk
from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import base64
import threading
import schedule
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import smtplib
from collections import Counter
import re
import json
import sqlite3
from contextlib import closing
try:
    from google.cloud import texttospeech
    GOOGLE_TTS_AVAILABLE = True
except ImportError:
    GOOGLE_TTS_AVAILABLE = False
    print("Warning: google-cloud-texttospeech not installed. Using fallback TTS.")

# --- macOS SSL & NLTK FIX ---
try:
    _create_unverified_https_context = ssl._create_unverified_context
except AttributeError:
    pass
else:
    ssl._create_default_https_context = _create_unverified_https_context

nltk.download('punkt', quiet=True)
# ----------------------------

from agent import agent_executor, create_new_agent

app = Flask(__name__)
# Configure CORS to allow requests from frontend
# Allow all origins for development (use specific origins in production)
CORS(app, 
     resources={r"/api/*": {"origins": "*"}}, 
     supports_credentials=True,
     allow_headers=["Content-Type", "Authorization"],
     methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"])

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf'}
DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'study_buddy.db')

# Ensure upload folder exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Chat history storage (in-memory fallback)
chat_history = {}
scheduled_reports = {}  
current_pdf_path = "aitext.pdf"  # Updated to match your current file
current_agent = agent_executor

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

# Database setup
def init_db():
    """Initialize the database with required tables"""
    with closing(sqlite3.connect(DATABASE)) as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS chat_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                session_name TEXT,
                pdf_filename TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                user_message TEXT NOT NULL,
                assistant_message TEXT NOT NULL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
            )
        ''')
        conn.execute('''
            CREATE INDEX IF NOT EXISTS idx_session_user ON chat_sessions(user_id)
        ''')
        conn.execute('''
            CREATE INDEX IF NOT EXISTS idx_messages_session ON chat_messages(session_id)
        ''')
        conn.commit()

def get_db():
    """Get database connection"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

# Initialize database on startup
init_db()
print(f"Database initialized at: {DATABASE}") 

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_keywords(text):
    words = re.findall(r'\b[a-zA-Z]{4,}\b', text.lower())
    stopwords = {
        'what', 'when', 'where', 'which', 'about', 'this', 'that', 'with', 'from', 
        'have', 'been', 'there', 'their', 'would', 'could', 'should', 'does', 'doesn',
        'will', 'shall', 'must', 'might', 'may', 'can', 'cannot', 'couldn', 'wouldn',
        'shouldn', 'isn', 'aren', 'wasn', 'weren', 'hasn', 'haven', 'hadn', 'doesn',
        'didn', 'won', 'shan', 'mustn', 'needn', 'oughtn', 'daren', 'mayn', 'mightn',
        'and', 'all', 'are', 'the', 'for', 'not', 'but', 'you', 'your', 'yours',
        'they', 'them', 'their', 'theirs', 'these', 'those', 'then', 'than', 'them',
        'how', 'why', 'who', 'whom', 'whose', 'while', 'until', 'unless', 'though',
        'although', 'because', 'since', 'after', 'before', 'during', 'through', 'under',
        'above', 'below', 'between', 'among', 'around', 'across', 'beside', 'behind',
        'beyond', 'inside', 'outside', 'within', 'without', 'toward', 'towards'
    }
    keywords = [w for w in words if w not in stopwords]
    return keywords

@app.route('/api/test', methods=['GET'])
def test_endpoint():
    return jsonify({'status': 'ok', 'message': 'Backend is running'}), 200

@app.errorhandler(413)
def request_entity_too_large(error):
    return jsonify({'error': 'File too large. Maximum size is 16MB.'}), 413

@app.errorhandler(403)
def forbidden(error):
    print(f"403 Forbidden error: {error}")
    return jsonify({'error': 'Forbidden: Check CORS configuration and file permissions'}), 403

@app.route('/api/upload-pdf', methods=['POST'])
def upload_pdf():
    global current_pdf_path, current_agent
    print(f"Upload request received - Method: {request.method}, Content-Type: {request.content_type}")
    print(f"Files in request: {list(request.files.keys())}")
    print(f"Request headers: {dict(request.headers)}")
    
    try:
        if 'file' not in request.files:
            print("ERROR: No file part in request")
            print(f"Available keys: {list(request.files.keys())}")
            return jsonify({'error': 'No file part in request'}), 400
        
        file = request.files['file']
        if file.filename == '':
            print("ERROR: No file selected")
            return jsonify({'error': 'No file selected'}), 400
        
        if not file or not allowed_file(file.filename):
            print(f"ERROR: Invalid file type - {file.filename if file else 'None'}")
            return jsonify({'error': 'Invalid file type. Only PDF files are allowed.'}), 400
        
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        # Ensure upload directory exists
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        
        # Save file first
        try:
            file.save(filepath)
            print(f"File saved successfully to: {filepath}")
        except Exception as e:
            print(f"ERROR saving file: {str(e)}")
            return jsonify({'error': f'Failed to save file: {str(e)}'}), 500
        
        # Verify file exists and is readable
        if not os.path.exists(filepath):
            print(f"ERROR: File not found after save: {filepath}")
            return jsonify({'error': 'File was not saved correctly'}), 500
        
        # Process PDF and create agent
        try:
            print(f"Creating RAG agent for PDF: {filepath}")
            current_agent = create_new_agent(filepath)
            current_pdf_path = filepath
            chat_history.clear()
            print(f"PDF processed successfully: {filename}")
            return jsonify({'message': 'PDF uploaded successfully', 'filename': filename}), 200
        except Exception as e:
            import traceback
            error_trace = traceback.format_exc()
            print(f"ERROR processing PDF: {str(e)}")
            print(f"Traceback: {error_trace}")
            # Try to clean up the uploaded file if processing failed
            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
            except:
                pass
            return jsonify({'error': f'Error processing PDF: {str(e)}'}), 500
            
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"Unexpected error in upload_pdf: {str(e)}")
        print(f"Traceback: {error_trace}")
        return jsonify({'error': f'Unexpected error: {str(e)}'}), 500

@app.route('/api/chat', methods=['POST', 'OPTIONS'])
def chat():
    # Handle OPTIONS preflight request
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'ok'})
        return response
    
    global current_agent, chat_history, current_pdf_path
    print(f"Chat request received - Method: {request.method}, Content-Type: {request.content_type}")
    
    try:
        if not request.is_json:
            print("ERROR: Request is not JSON")
            return jsonify({'error': 'Content-Type must be application/json'}), 400
        
        data = request.get_json()
        if not data:
            print("ERROR: No JSON data in request")
            return jsonify({'error': 'Invalid JSON data'}), 400
        
        user_message = data.get('message', '')
        user_id = data.get('user_id', 'default')
        session_id = data.get('session_id', None)
        mode = data.get('mode', 'text-text')
        
        print(f"Chat request - User: {user_id}, Session: {session_id}, Message: {user_message[:50]}..., Mode: {mode}")
        
        if not user_message:
            return jsonify({'error': 'Message is required'}), 400
        
        # Get or create session
        if not session_id:
            # Create new session
            pdf_filename = os.path.basename(current_pdf_path) if current_pdf_path else None
            session_name = user_message[:50] + "..." if len(user_message) > 50 else user_message
            try:
                with closing(get_db()) as conn:
                    cursor = conn.cursor()
                    cursor.execute('''
                        INSERT INTO chat_sessions (user_id, session_name, pdf_filename)
                        VALUES (?, ?, ?)
                    ''', (user_id, session_name, pdf_filename))
                    session_id = cursor.lastrowid
                    conn.commit()
                    print(f"New session created - Session ID: {session_id}, Name: {session_name}")
            except Exception as db_error:
                print(f"Database error creating session: {db_error}")
                import traceback
                traceback.print_exc()
                # Create a temporary session_id if database fails
                session_id = None
        
        print(f"Invoking agent with message: {user_message[:100]}...")
        # Agent has max_iterations=15 and max_execution_time=60 to allow proper completion
        ai_response = None
        start_time = time.time()
        response = None
        try:
            response = current_agent.invoke({"input": user_message})
            elapsed_time = time.time() - start_time
            
            # Extract only the final output, not intermediate steps
            if isinstance(response, dict):
                ai_response = response.get('output', '')
                # If output is empty, try to get it from other keys
                if not ai_response:
                    ai_response = response.get('result', response.get('text', ''))
            else:
                ai_response = str(response)
            
            # If still no response, try to extract from string representation
            if not ai_response or len(ai_response.strip()) < 10:
                response_str = str(response)
                if 'output' in response_str:
                    # Try to extract output value
                    import re
                    match = re.search(r'output[:\s]+([^\n]+)', response_str, re.IGNORECASE)
                    if match:
                        ai_response = match.group(1).strip()
            
            # Clean up the response - remove any verbose chain output patterns
            if ai_response:
                # Check if response contains verbose chain output
                if 'Entering new AgentExecutor chain' in ai_response or 'Thought:' in ai_response:
                    # Extract only the final answer part
                    # Look for "Final Answer:" or the last substantial content after "Action Input:"
                    if 'Final Answer:' in ai_response:
                        # Extract everything after "Final Answer:"
                        parts = ai_response.split('Final Answer:')
                        if len(parts) > 1:
                            ai_response = parts[-1].strip()
                    elif 'Action Input:' in ai_response:
                        # The answer is usually after the last "Action Input:" section
                        # Find the last occurrence and extract content after it
                        last_action_input = ai_response.rfind('Action Input:')
                        if last_action_input != -1:
                            # Get text after the last "Action Input:"
                            after_action = ai_response[last_action_input + len('Action Input:'):]
                            # Remove any remaining chain markers
                            lines = after_action.split('\n')
                            cleaned = []
                            for line in lines:
                                stripped = line.strip()
                                if stripped and not any(x in stripped for x in ['Thought:', 'Action:', 'Observation:', 'Entering']):
                                    cleaned.append(line)
                            if cleaned:
                                ai_response = '\n'.join(cleaned).strip()
                    
                    # Final cleanup: remove any remaining chain markers at the start
                    lines = ai_response.split('\n')
                    cleaned_lines = []
                    for line in lines:
                        stripped = line.strip()
                        if stripped and not any(x in stripped for x in ['Entering new', 'Thought:', 'Action:', 'Action Input:', 'Observation:']):
                            cleaned_lines.append(line)
                    if cleaned_lines:
                        ai_response = '\n'.join(cleaned_lines).strip()
            
            print(f"Agent response received - Length: {len(ai_response)} chars, Time: {elapsed_time:.2f}s")
            
            # Check if response seems like it's looping (same content repeated)
            if ai_response and len(ai_response) > 500:
                # Check for repeated patterns that might indicate looping
                words = ai_response.split()
                if len(words) > 100:
                    # Check if first 50 words repeat
                    first_half = ' '.join(words[:50])
                    second_half = ' '.join(words[50:100])
                    if first_half == second_half:
                        print("Warning: Detected potential looping in response")
                        ai_response = ai_response[:500] + "... [Response truncated to prevent looping]"
                        
        except Exception as agent_error:
            elapsed_time = time.time() - start_time
            error_str = str(agent_error)
            print(f"Agent error after {elapsed_time:.2f}s: {error_str}")
            import traceback
            traceback.print_exc()
            
            # First, try to get response even if there was an error
            if response and isinstance(response, dict):
                ai_response = response.get('output', '')
                if ai_response and len(ai_response.strip()) > 10:
                    print(f"Got response despite error: {ai_response[:100]}...")
                    # Continue with this response
                else:
                    ai_response = None
            
            # Try to extract any partial response from the error
            if not ai_response:
                partial_response = None
                if hasattr(agent_error, 'last_output') and agent_error.last_output:
                    partial_response = str(agent_error.last_output)
                elif hasattr(agent_error, 'response') and agent_error.response:
                    try:
                        if isinstance(agent_error.response, dict):
                            partial_response = agent_error.response.get('output', '')
                    except:
                        pass
                
                # Check for rate limit error
                if 'RateLimitError' in error_str or 'rate_limit' in error_str.lower() or '429' in error_str:
                    ai_response = "I've reached the API rate limit for today. Please try again later or upgrade your API plan. The service will be available again soon."
                elif 'timeout' in error_str.lower() or 'Timeout' in error_str or elapsed_time > 55:
                    # If we have a partial response, use it
                    if partial_response and len(partial_response) > 50:
                        ai_response = partial_response + "\n\n[Note: Response was cut off due to timeout, but here's what I found so far.]"
                    else:
                        ai_response = "The request took too long to process. Please try again with a shorter question."
                elif 'max_iterations' in error_str.lower() or 'iteration' in error_str.lower() or 'max_execution_time' in error_str.lower() or 'stopped' in error_str.lower():
                    # If we have a partial response, use it
                    if partial_response and len(partial_response) > 50:
                        ai_response = partial_response
                    else:
                        # Try one more time to get response from RAG directly using current_agent
                        try:
                            if current_agent and hasattr(current_agent, 'tools'):
                                # Try to use RAG tool directly
                                for tool in current_agent.tools:
                                    if hasattr(tool, 'name') and 'rag' in tool.name.lower():
                                        direct_result = tool.invoke(user_message)
                                        if direct_result and len(str(direct_result)) > 50:
                                            ai_response = str(direct_result)
                                            print(f"Got direct RAG response: {ai_response[:100]}...")
                                            break
                        except Exception as e:
                            print(f"Failed to get direct RAG response: {e}")
                        
                        if not ai_response or len(ai_response) < 50:
                            ai_response = "I'm processing your request. Please try asking your question again, or break it into smaller parts."
                else:
                    # Fallback response - try to use partial if available
                    if partial_response and len(partial_response) > 50:
                        ai_response = partial_response
                    else:
                        ai_response = "I apologize, but I encountered an error processing your request. Please try again in a moment."
        
        # Ensure we have a response
        if not ai_response:
            ai_response = "I apologize, but I encountered an error processing your request. Please try again in a moment."
        
        timestamp = datetime.now().isoformat()
        
        # Save to database (only if session_id exists)
        if session_id:
            try:
                with closing(get_db()) as conn:
                    cursor = conn.cursor()
                    cursor.execute('''
                        INSERT INTO chat_messages (session_id, user_message, assistant_message, timestamp)
                        VALUES (?, ?, ?, ?)
                    ''', (session_id, user_message, ai_response, timestamp))
                    # Update session updated_at
                    cursor.execute('''
                        UPDATE chat_sessions SET updated_at = ? WHERE id = ?
                    ''', (timestamp, session_id))
                    conn.commit()
                    print(f"Message saved to database - Session ID: {session_id}")
            except Exception as db_error:
                print(f"Database error: {db_error}")
                import traceback
                traceback.print_exc()
        else:
            print("Warning: No session_id, message not saved to database")
        
        # Also keep in-memory for backward compatibility
        if user_id not in chat_history:
            chat_history[user_id] = {'messages': [], 'topics': Counter(), 'search_history': []}
        chat_history[user_id]['messages'].append({
            'user': user_message, 
            'assistant': ai_response, 
            'timestamp': timestamp,
            'mode': mode
        })
        chat_history[user_id]['topics'].update(extract_keywords(user_message))
        chat_history[user_id]['search_history'].append({
            'query': user_message,
            'timestamp': timestamp
        })
        
        print(f"Chat response generated successfully - Length: {len(ai_response)} chars")
        return jsonify({
            'response': ai_response, 
            'timestamp': timestamp,
            'session_id': session_id
        }), 200
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        error_str = str(e)
        print(f"ERROR in chat: {error_str}")
        print(f"Traceback: {error_trace}")
        
        # Check for rate limit error
        if 'RateLimitError' in error_str or 'rate_limit' in error_str.lower() or '429' in error_str:
            error_message = "I've reached the API rate limit for today. Please try again later or upgrade your API plan."
        elif 'timeout' in error_str.lower():
            error_message = "The request took too long to process. Please try again with a shorter question."
        else:
            error_message = "I apologize, but I encountered an error processing your request. Please try again in a moment."
        
        # Still return a response so frontend can display it
        return jsonify({
            'response': error_message,
            'timestamp': datetime.now().isoformat(),
            'session_id': None
        }), 200

@app.route('/api/chat/speech-to-text', methods=['POST', 'OPTIONS'])
def chat_speech_to_text():
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'ok'})
        return response
    
    global current_agent, chat_history, current_pdf_path
    data = request.get_json() or {}
    audio_data = data.get('audio', '')
    user_id = data.get('user_id', 'default')
    session_id = data.get('session_id', None)
    
    if not audio_data:
        return jsonify({'error': 'Audio data is required'}), 400
    
    try:
        # Decode base64 audio
        audio_bytes = base64.b64decode(audio_data)
        audio_filename = f"temp_speech_{user_id}_{int(time.time())}.wav"
        audio_path = os.path.join(app.config['UPLOAD_FOLDER'], audio_filename)
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        
        with open(audio_path, 'wb') as f:
            f.write(audio_bytes)
        
        # Use Google Speech-to-Text API
        user_message = None
        try:
            from google.cloud import speech
            try:
                client = speech.SpeechClient()
                
                with open(audio_path, 'rb') as audio_file:
                    content = audio_file.read()
                
                audio = speech.RecognitionAudio(content=content)
                config = speech.RecognitionConfig(
                    encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
                    sample_rate_hertz=16000,
                    language_code='en-US'
                )
                
                response = client.recognize(config=config, audio=audio)
                user_message = response.results[0].alternatives[0].transcript if response.results else ""
            except Exception as google_error:
                # Google STT failed (likely credentials issue) - fallback to frontend transcription
                print(f"Google STT error (using frontend transcription): {google_error}")
                user_message = None
        except ImportError:
            # Google Cloud Speech library not installed
            print("Google Cloud Speech library not installed, using frontend transcription")
            user_message = None
        
        # Fallback: Use Web Speech API result from frontend if Google STT failed
        if not user_message:
            user_message = data.get('transcribed_text', '')
            if not user_message:
                return jsonify({'error': 'Could not transcribe audio. Please use browser speech recognition.'}), 400
        
        os.remove(audio_path)
        
        if not user_message:
            return jsonify({'error': 'Could not understand audio'}), 400
        
        # Get or create session
        if not session_id:
            pdf_filename = os.path.basename(current_pdf_path) if current_pdf_path else None
            session_name = user_message[:50] + "..." if len(user_message) > 50 else user_message
            with closing(get_db()) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO chat_sessions (user_id, session_name, pdf_filename)
                    VALUES (?, ?, ?)
                ''', (user_id, session_name, pdf_filename))
                session_id = cursor.lastrowid
                conn.commit()
        
        # Get AI response
        try:
            response = current_agent.invoke({"input": user_message})
            ai_response = response['output']
        except Exception as agent_error:
            error_str = str(agent_error)
            print(f"Agent error in speech-to-text: {error_str}")
            
            # Check for rate limit error
            if 'RateLimitError' in error_str or 'rate_limit' in error_str.lower() or '429' in error_str:
                ai_response = "I've reached the API rate limit for today. Please try again later or upgrade your API plan. The service will be available again soon."
            elif 'timeout' in error_str.lower():
                ai_response = "The request took too long to process. Please try again with a shorter question."
            else:
                ai_response = "I apologize, but I encountered an error processing your request. Please try again in a moment."
        timestamp = datetime.now().isoformat()
        
        # Save to database
        with closing(get_db()) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO chat_messages (session_id, user_message, assistant_message, timestamp)
                VALUES (?, ?, ?, ?)
            ''', (session_id, user_message, ai_response, timestamp))
            cursor.execute('''
                UPDATE chat_sessions SET updated_at = ? WHERE id = ?
            ''', (timestamp, session_id))
            conn.commit()
        
        # Also keep in-memory for backward compatibility
        if user_id not in chat_history:
            chat_history[user_id] = {'messages': [], 'topics': Counter(), 'search_history': []}
        chat_history[user_id]['messages'].append({
            'user': user_message,
            'assistant': ai_response,
            'timestamp': timestamp,
            'mode': 'speech-text'
        })
        chat_history[user_id]['topics'].update(extract_keywords(user_message))
        chat_history[user_id]['search_history'].append({
            'query': user_message,
            'timestamp': timestamp
        })
        
        return jsonify({
            'transcribed': user_message,
            'response': ai_response,
            'timestamp': timestamp,
            'session_id': session_id
        }), 200
    except Exception as e:
        import traceback
        print(f"ERROR in speech-to-text: {str(e)}")
        print(traceback.format_exc())
        return jsonify({'error': f'Error processing request: {str(e)}'}), 500

@app.route('/api/chat-history', methods=['GET'])
def get_chat_history():
    user_id = request.args.get('user_id', 'default')
    session_id = request.args.get('session_id', None)
    
    if session_id:
        # Get messages for specific session
        with closing(get_db()) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT user_message, assistant_message, timestamp
                FROM chat_messages
                WHERE session_id = ?
                ORDER BY timestamp ASC
            ''', (session_id,))
            messages = []
            for row in cursor.fetchall():
                messages.append({
                    'user': row['user_message'],
                    'assistant': row['assistant_message'],
                    'timestamp': row['timestamp']
                })
            return jsonify({'history': messages}), 200
    else:
        # Fallback to in-memory history
        if user_id in chat_history:
            return jsonify({'history': chat_history[user_id]['messages']}), 200
        else:
            return jsonify({'history': []}), 200

@app.route('/api/clear-history', methods=['POST', 'OPTIONS'])
def clear_history():
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'ok'})
        return response
    
    data = request.get_json() or {}
    user_id = data.get('user_id', 'default')
    if user_id in chat_history:
        chat_history[user_id] = {'messages': [], 'topics': Counter(), 'search_history': []}
    return jsonify({'message': 'History cleared'}), 200

@app.route('/api/sessions', methods=['GET'])
def get_sessions():
    """Get all chat sessions for a user"""
    user_id = request.args.get('user_id', 'default')
    with closing(get_db()) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, session_name, pdf_filename, created_at, updated_at
            FROM chat_sessions
            WHERE user_id = ?
            ORDER BY updated_at DESC
        ''', (user_id,))
        sessions = []
        for row in cursor.fetchall():
            sessions.append({
                'id': row['id'],
                'session_name': row['session_name'],
                'pdf_filename': row['pdf_filename'],
                'created_at': row['created_at'],
                'updated_at': row['updated_at']
            })
        return jsonify({'sessions': sessions}), 200

@app.route('/api/sessions', methods=['POST', 'OPTIONS'])
def create_session():
    """Create a new chat session"""
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'ok'})
        return response
    
    data = request.get_json() or {}
    user_id = data.get('user_id', 'default')
    session_name = data.get('session_name', 'New Chat')
    pdf_filename = data.get('pdf_filename', None)
    
    global current_pdf_path
    if not pdf_filename and current_pdf_path:
        pdf_filename = os.path.basename(current_pdf_path)
    
    with closing(get_db()) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO chat_sessions (user_id, session_name, pdf_filename)
            VALUES (?, ?, ?)
        ''', (user_id, session_name, pdf_filename))
        session_id = cursor.lastrowid
        conn.commit()
        
        return jsonify({
            'session_id': session_id,
            'session_name': session_name,
            'message': 'Session created successfully'
        }), 200

@app.route('/api/sessions/<int:session_id>', methods=['GET'])
def get_session(session_id):
    """Get a specific session with all messages"""
    with closing(get_db()) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, user_id, session_name, pdf_filename, created_at, updated_at
            FROM chat_sessions
            WHERE id = ?
        ''', (session_id,))
        session_row = cursor.fetchone()
        
        if not session_row:
            return jsonify({'error': 'Session not found'}), 404
        
        cursor.execute('''
            SELECT user_message, assistant_message, timestamp
            FROM chat_messages
            WHERE session_id = ?
            ORDER BY timestamp ASC
        ''', (session_id,))
        
        messages = []
        for row in cursor.fetchall():
            messages.append({
                'user': row['user_message'],
                'assistant': row['assistant_message'],
                'timestamp': row['timestamp']
            })
        
        return jsonify({
            'session': {
                'id': session_row['id'],
                'user_id': session_row['user_id'],
                'session_name': session_row['session_name'],
                'pdf_filename': session_row['pdf_filename'],
                'created_at': session_row['created_at'],
                'updated_at': session_row['updated_at']
            },
            'messages': messages
        }), 200

@app.route('/api/sessions/<int:session_id>', methods=['DELETE', 'OPTIONS'])
def delete_session(session_id):
    """Delete a chat session"""
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'ok'})
        return response
    
    with closing(get_db()) as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM chat_sessions WHERE id = ?', (session_id,))
        conn.commit()
        
        if cursor.rowcount > 0:
            return jsonify({'message': 'Session deleted successfully'}), 200
        else:
            return jsonify({'error': 'Session not found'}), 404

def generate_report(user_id):
    if user_id not in chat_history:
        return None
    user_data = chat_history[user_id]
    top_topics = user_data['topics'].most_common(5)
    week_ago = datetime.now() - timedelta(days=7)
    recent_searches = [
        s for s in user_data['search_history']
        if datetime.fromisoformat(s['timestamp']) >= week_ago
    ]
    report = f"""Weekly Study Report
===================

Total Questions This Week: {len(recent_searches)}

Top Topics You Explored:
"""
    for topic, count in top_topics:
        report += f"- {topic.title()}: {count} questions\n"
    report += f"\nRecent Searches ({len(recent_searches)}):\n"
    for i, search in enumerate(recent_searches[-10:], 1):
        report += f"{i}. {search['query']}\n"
    report += "\nKeep up the great work! 📚"
    return report

def send_report_email(user_email, user_id, report_text=None):
    try:
        if not report_text:
            report = generate_report(user_id)
            if not report:
                return False
        else:
            report = report_text
        sender_email = os.getenv("EMAIL_ADDRESS")
        password = os.getenv("EMAIL_PASSWORD")
        if not sender_email or not password:
            print("Email credentials not configured")
            return False
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = user_email
        msg['Subject'] = "Weekly Study Report - Study Buddy"
        msg.attach(MIMEText(report, 'plain'))
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(sender_email, password)
            server.sendmail(sender_email, user_email, msg.as_string())
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        return False

@app.route('/api/report-stats', methods=['GET'])
def get_report_stats():
    """Get statistics for the report panel"""
    user_id = request.args.get('user_id', 'default')
    
    try:
        with closing(get_db()) as conn:
            cursor = conn.cursor()
            # Get total questions count
            cursor.execute('''
                SELECT COUNT(*) as total
                FROM chat_messages cm
                JOIN chat_sessions cs ON cm.session_id = cs.id
                WHERE cs.user_id = ?
            ''', (user_id,))
            total_questions = cursor.fetchone()['total']
            
            # Get all user messages and extract topics
            cursor.execute('''
                SELECT user_message
                FROM chat_messages cm
                JOIN chat_sessions cs ON cm.session_id = cs.id
                WHERE cs.user_id = ?
            ''', (user_id,))
            
            topics_counter = Counter()
            for row in cursor.fetchall():
                keywords = extract_keywords(row['user_message'])
                topics_counter.update(keywords)
            
            # Get top 10 topics
            top_topics = topics_counter.most_common(10)
            
            return jsonify({
                'total_questions': total_questions,
                'top_topics': [{'topic': topic, 'count': count} for topic, count in top_topics]
            }), 200
    except Exception as e:
        print(f"Error getting report stats: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/generate-report', methods=['POST', 'OPTIONS'])
def generate_report_endpoint():
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'ok'})
        return response
    
    data = request.get_json() or {}
    user_id = data.get('user_id', 'default')
    email = data.get('email', None)
    
    try:
        with closing(get_db()) as conn:
            cursor = conn.cursor()
            # Get total questions
            cursor.execute('''
                SELECT COUNT(*) as total
                FROM chat_messages cm
                JOIN chat_sessions cs ON cm.session_id = cs.id
                WHERE cs.user_id = ?
            ''', (user_id,))
            total_questions = cursor.fetchone()['total']
            
            if total_questions == 0:
                return jsonify({'error': 'No data available for report'}), 404
            
            # Get topics from all messages
            cursor.execute('''
                SELECT user_message
                FROM chat_messages cm
                JOIN chat_sessions cs ON cm.session_id = cs.id
                WHERE cs.user_id = ?
            ''', (user_id,))
            
            topics_counter = Counter()
            for row in cursor.fetchall():
                keywords = extract_keywords(row['user_message'])
                topics_counter.update(keywords)
            
            # Generate report with only topics
            top_topics = topics_counter.most_common(10)
            report = f"""Study Report
===================

Total Questions: {total_questions}

Top Topics Explored:
"""
            for i, (topic, count) in enumerate(top_topics, 1):
                report += f"{i}. {topic.title()}: {count} questions\n"
            
            report += "\nKeep up the great work! 📚"
            
            response = {'report': report}
            if email:
                success = send_report_email(email, user_id, report)
                response['email_sent'] = success
            return jsonify(response), 200
    except Exception as e:
        print(f"Error generating report: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/schedule-report', methods=['POST', 'OPTIONS'])
def schedule_report():
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'ok'})
        return response
    
    data = request.get_json() or {}
    user_id = data.get('user_id', 'default')
    email = data.get('email')
    enabled = data.get('enabled', True)
    if not email:
        return jsonify({'error': 'Email is required'}), 400
    if user_id in scheduled_reports:
        job = scheduled_reports[user_id].get('job')
        if job:
            schedule.cancel_job(job)
    if enabled:
        def job():
            send_report_email(email, user_id)
        scheduled_job = schedule.every().monday.at("09:00").do(job)
        scheduled_reports[user_id] = {'email': email, 'job': scheduled_job, 'enabled': True}
        return jsonify({
            'message': 'Weekly reports scheduled successfully',
            'schedule': 'Every Monday at 9:00 AM',
            'enabled': True
        }), 200
    else:
        if user_id in scheduled_reports:
            scheduled_reports[user_id]['enabled'] = False
            del scheduled_reports[user_id]
        return jsonify({'message': 'Weekly reports disabled', 'enabled': False}), 200

@app.route('/api/chat/text-to-speech', methods=['POST', 'OPTIONS'])
def chat_text_to_speech():
    if request.method == 'OPTIONS':
        response = jsonify({'status': 'ok'})
        return response
    
    data = request.get_json() or {}
    text = data.get('text', '')
    
    if not text:
        return jsonify({'error': 'Text is required'}), 400
    
    try:
        if GOOGLE_TTS_AVAILABLE:
            try:
                # Use Google Cloud Text-to-Speech
                client = texttospeech.TextToSpeechClient()
                
                synthesis_input = texttospeech.SynthesisInput(text=text)
                voice = texttospeech.VoiceSelectionParams(
                    language_code='en-US',
                    ssml_gender=texttospeech.SsmlVoiceGender.NEUTRAL
                )
                audio_config = texttospeech.AudioConfig(
                    audio_encoding=texttospeech.AudioEncoding.MP3
                )
                
                response = client.synthesize_speech(
                    input=synthesis_input,
                    voice=voice,
                    audio_config=audio_config
                )
                
                audio_data = base64.b64encode(response.audio_content).decode('utf-8')
                return jsonify({'audio': audio_data, 'format': 'mp3'}), 200
            except Exception as google_error:
                # Google TTS failed (likely credentials issue) - fallback to browser TTS
                print(f"Google TTS error (falling back to browser TTS): {str(google_error)}")
                return jsonify({'error': 'Google TTS not configured. Using browser TTS.', 'use_browser_tts': True}), 200
        else:
            # Fallback message - frontend will use browser TTS
            return jsonify({'error': 'Google TTS not configured. Using browser TTS.', 'use_browser_tts': True}), 200
    except Exception as e:
        import traceback
        print(f"ERROR in text-to-speech: {str(e)}")
        print(traceback.format_exc())
        # Return 200 with use_browser_tts flag so frontend can use browser TTS
        return jsonify({'error': 'Error generating speech. Using browser TTS.', 'use_browser_tts': True}), 200

# Scheduler Logic
def run_scheduler():
    while True:
        schedule.run_pending()
        time.sleep(60)

if __name__ == '__main__':
    # Start scheduler
    threading.Thread(target=run_scheduler, daemon=True).start()
    
    print("\n" + "="*50)
    print("Study Buddy Backend Starting on PORT 5001")
    print("Address: http://localhost:5001")
    print("="*50 + "\n")
    
    # Running on 5001 to avoid macOS AirPlay conflict
    app.run(debug=True, port=5001, host='0.0.0.0')