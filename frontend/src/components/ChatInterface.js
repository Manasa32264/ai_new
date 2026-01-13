import React, { useState, useRef, useEffect } from 'react';
import api from '../utils/api';
import { Send, Mic, Volume2, Loader, Trash2, MessageCircle, VolumeX } from 'lucide-react';
import './ChatInterface.css';

const ChatInterface = ({ userId, sessionId, chatHistory, onNewMessage, onNewChat, onSessionCreated, uploadedFile }) => {
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [recording, setRecording] = useState(false);
  const [messages, setMessages] = useState([]);
  const [currentSessionId, setCurrentSessionId] = useState(sessionId);
  const [playingAudio, setPlayingAudio] = useState({}); // Track which message is playing audio
  const chatEndRef = useRef(null);
  const recognitionRef = useRef(null);
  const synthRef = useRef(null);

  // Load messages when sessionId changes
  useEffect(() => {
    setCurrentSessionId(sessionId);
    if (sessionId) {
      loadSessionMessages(sessionId);
    } else {
      setMessages([]);
    }
  }, [sessionId]);

  // Load messages on mount if sessionId exists
  useEffect(() => {
    if (sessionId && messages.length === 0) {
      loadSessionMessages(sessionId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Load messages from parent chatHistory prop
  useEffect(() => {
    if (chatHistory && chatHistory.length > 0) {
      setMessages(chatHistory);
    }
  }, [chatHistory]);

  const loadSessionMessages = async (sessionId) => {
    try {
      const response = await api.get(`/api/sessions/${sessionId}`);
      if (response.data.messages) {
        const formattedMessages = response.data.messages.map(msg => ({
          user: msg.user,
          assistant: msg.assistant,
          timestamp: msg.timestamp,
          isLoading: false
        }));
        setMessages(formattedMessages);
      }
    } catch (error) {
      console.error('Error loading session messages:', error);
    }
  };

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Initialize Web Speech API
  useEffect(() => {
    if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      recognitionRef.current = new SpeechRecognition();
      recognitionRef.current.continuous = false;
      recognitionRef.current.interimResults = false;
      recognitionRef.current.lang = 'en-US';

      recognitionRef.current.onresult = async (event) => {
        const transcript = event.results[0][0].transcript;
        setInput(transcript);
        setRecording(false);
        // Automatically send after transcription
        await handleSendMessage(transcript);
      };

      recognitionRef.current.onerror = (event) => {
        console.error('Speech recognition error:', event.error);
        setRecording(false);
        alert('Speech recognition error. Please try again.');
      };

      recognitionRef.current.onend = () => {
        setRecording(false);
      };
    }

    // Initialize browser TTS
    if ('speechSynthesis' in window) {
      synthRef.current = window.speechSynthesis;
    }

    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
      if (synthRef.current) {
        synthRef.current.cancel();
      }
    };
  }, []);

  const handleSendMessage = async (messageText = null) => {
    const userMessage = messageText || input.trim();
    if (!userMessage || loading) return;
    if (!uploadedFile) {
      alert('Please upload a PDF file first!');
      return;
    }

    setInput('');
    setLoading(true);

    // Add user message to UI immediately
    const userMsg = {
      user: userMessage,
      assistant: '',
      timestamp: new Date().toISOString(),
      isLoading: true,
    };
    setMessages(prev => [...prev, userMsg]);
    
    // Scroll to bottom
    setTimeout(() => {
      chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, 100);

    try {
      console.log('Sending message to backend...', { userMessage, userId, currentSessionId });
      const response = await api.post('/api/chat', {
        message: userMessage,
        user_id: userId,
        session_id: currentSessionId,
        mode: 'text-text',
      });

      console.log('Response received:', response.data);

      // Update current session ID if a new session was created
      if (response.data.session_id) {
        if (!currentSessionId) {
          setCurrentSessionId(response.data.session_id);
          // Notify parent that a new session was created
          if (onSessionCreated) {
            onSessionCreated(response.data.session_id);
          }
        } else {
          setCurrentSessionId(response.data.session_id);
        }
      }

      // Ensure we have a response
      const aiResponse = response.data.response || response.data.error || 'No response received';
      console.log('AI Response:', aiResponse);

      // Update message with response
      const updatedMsg = {
        user: userMessage,
        assistant: aiResponse,
        timestamp: response.data.timestamp || new Date().toISOString(),
        isLoading: false,
      };
      
      setMessages(prev => prev.map((msg, idx) => 
        idx === prev.length - 1 ? updatedMsg : msg
      ));
      onNewMessage(updatedMsg);
      
      // Scroll to bottom after response
      setTimeout(() => {
        chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
      }, 100);
      
      // Refresh sidebar only if a new session was created
      if (response.data.session_id && !currentSessionId && window.refreshSidebar) {
        setTimeout(() => window.refreshSidebar(), 500);
      }
    } catch (error) {
      console.error('Error sending message:', error);
      let errorMessage = 'I apologize, but I encountered an issue. Please try again in a moment.';
      
      // Check for specific error types
      if (error.response?.data?.error) {
        const errorText = error.response.data.error.toLowerCase();
        if (errorText.includes('rate limit') || errorText.includes('429')) {
          errorMessage = 'I\'ve reached the API rate limit for today. Please try again later or upgrade your API plan.';
        } else if (errorText.includes('timeout')) {
          errorMessage = 'The request took too long. Please try again with a shorter question.';
        } else if (error.response.data.error) {
          errorMessage = error.response.data.error;
        }
      }
      
      // Show error message in chat instead of removing it
      const errorMsg = {
        user: userMessage,
        assistant: errorMessage,
        timestamp: new Date().toISOString(),
        isLoading: false,
      };
      
      setMessages(prev => prev.map((msg, idx) => 
        idx === prev.length - 1 ? errorMsg : msg
      ));
      onNewMessage(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  const startRecording = () => {
    if (!uploadedFile) {
      alert('Please upload a PDF file first!');
      return;
    }

    if (recognitionRef.current) {
      try {
        recognitionRef.current.start();
        setRecording(true);
      } catch (error) {
        console.error('Error starting recognition:', error);
        alert('Could not start speech recognition. Please check permissions.');
      }
    } else {
      alert('Speech recognition is not supported in your browser.');
    }
  };

  const stopRecording = () => {
    if (recognitionRef.current && recording) {
      recognitionRef.current.stop();
      setRecording(false);
    }
  };

  const playBrowserTTS = (text, messageIndex) => {
    if (synthRef.current) {
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = 'en-US';
      utterance.rate = 1.0;
      utterance.pitch = 1.0;
      utterance.volume = 1.0;

      utterance.onend = () => {
        setPlayingAudio(prev => ({ ...prev, [messageIndex]: false }));
      };

      utterance.onerror = () => {
        setPlayingAudio(prev => ({ ...prev, [messageIndex]: false }));
        alert('Error playing audio. Please try again.');
      };

      synthRef.current.speak(utterance);
      setPlayingAudio(prev => ({ ...prev, [messageIndex]: true }));
    } else {
      alert('Text-to-speech is not supported in your browser.');
    }
  };

  const handlePlayAudio = async (text, messageIndex) => {
    // Stop any currently playing audio
    if (synthRef.current) {
      synthRef.current.cancel();
    }

    // If this message is already playing, stop it
    if (playingAudio[messageIndex]) {
      setPlayingAudio(prev => ({ ...prev, [messageIndex]: false }));
      return;
    }

    // Try to use Google TTS from backend first
    try {
      const response = await api.post('/api/chat/text-to-speech', { text });
      // Check if backend wants us to use browser TTS
      if (response.data.use_browser_tts || response.data.error) {
        console.log('Using browser TTS:', response.data.error || 'Requested by backend');
        playBrowserTTS(text, messageIndex);
      } else if (response.data.audio) {
        const audio = new Audio(`data:audio/${response.data.format || 'mp3'};base64,${response.data.audio}`);
        audio.onended = () => {
          setPlayingAudio(prev => ({ ...prev, [messageIndex]: false }));
        };
        audio.onerror = () => {
          // Fallback to browser TTS
          console.log('Audio playback error, falling back to browser TTS');
          playBrowserTTS(text, messageIndex);
        };
        audio.play();
        setPlayingAudio(prev => ({ ...prev, [messageIndex]: true }));
      } else {
        // Fallback to browser TTS
        playBrowserTTS(text, messageIndex);
      }
    } catch (error) {
      console.error('Error with Google TTS, using browser TTS:', error);
      // Fallback to browser TTS
      playBrowserTTS(text, messageIndex);
    }
  };

  const handleStopAudio = (messageIndex) => {
    if (synthRef.current) {
      synthRef.current.cancel();
    }
    setPlayingAudio(prev => ({ ...prev, [messageIndex]: false }));
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  if (!uploadedFile) {
    return (
      <div className="chat-placeholder">
        <h2>Welcome to Study Buddy</h2>
        <p>Please upload a PDF file first to start chatting</p>
      </div>
    );
  }

  return (
    <div className="chat-interface">
      <div className="chat-messages">
        {messages.length === 0 ? (
          <div className="empty-chat">
            <h2>Welcome to Study Buddy</h2>
            <p>Start a conversation with your document</p>
          </div>
        ) : (
          messages.map((msg, idx) => (
            <div key={idx} className="message-container">
              <div className="message user-message">
                <div className="message-content">
                  <strong>You:</strong>
                  <p>{msg.user}</p>
                </div>
              </div>
              {(msg.isLoading || msg.assistant) && (
                <div className="message assistant-message">
                  <div className="message-content">
                    <strong>AI:</strong>
                    {msg.isLoading ? (
                      <div className="loading">
                        <Loader className="spinner" size={20} />
                        <span>AI is thinking...</span>
                      </div>
                    ) : (
                      <p>{msg.assistant}</p>
                    )}
                  </div>
                  {!msg.isLoading && msg.assistant && (
                    <button
                      className={`voice-btn ${playingAudio[idx] ? 'playing' : ''}`}
                      onClick={() => {
                        if (playingAudio[idx]) {
                          handleStopAudio(idx);
                        } else {
                          handlePlayAudio(msg.assistant, idx);
                        }
                      }}
                      title={playingAudio[idx] ? 'Stop audio' : 'Play audio'}
                    >
                      {playingAudio[idx] ? (
                        <VolumeX size={18} />
                      ) : (
                        <Volume2 size={18} />
                      )}
                    </button>
                  )}
                </div>
              )}
            </div>
          ))
        )}
        <div ref={chatEndRef} />
      </div>

      <div className="chat-input-container">
        <div className="text-input">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Type your message here... (Press Enter to send)"
            rows="1"
            disabled={loading || recording}
            className="chat-textarea"
          />
          <button
            className={`mic-btn ${recording ? 'recording' : ''}`}
            onClick={recording ? stopRecording : startRecording}
            disabled={loading}
            title={recording ? 'Stop recording' : 'Start voice input'}
          >
            <Mic size={20} />
          </button>
          <button
            onClick={() => handleSendMessage()}
            disabled={!input.trim() || loading || recording}
            className="send-btn"
          >
            {loading ? <Loader className="spinner" size={20} /> : <Send size={20} />}
          </button>
        </div>
      </div>
    </div>
  );
};

export default ChatInterface;
