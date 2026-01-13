import React, { useState, useEffect } from 'react';
import api from '../utils/api';
import { MessageSquare, Plus, Trash2, Clock, FileText, MessageCircle } from 'lucide-react';
import './ChatHistorySidebar.css';

const ChatHistorySidebar = ({ userId, currentSessionId, onSessionSelect, onNewChat, uploadedFile, activeTab, onTabChange, refreshTrigger }) => {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadSessions = async (showLoading = true) => {
    try {
      if (showLoading) {
        setLoading(true);
      }
      const response = await api.get('/api/sessions', {
        params: { user_id: userId }
      });
      setSessions(response.data.sessions || []);
    } catch (error) {
      console.error('Error loading sessions:', error);
    } finally {
      if (showLoading) {
        setLoading(false);
      }
    }
  };

  // Load sessions on mount and when userId changes
  useEffect(() => {
    loadSessions();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [userId]);

  // Refresh when refreshTrigger changes (new session created)
  useEffect(() => {
    if (refreshTrigger) {
      // Use a small delay to ensure backend has saved the session
      const timer = setTimeout(() => {
        loadSessions(false); // Don't show loading spinner for refresh
      }, 300);
      return () => clearTimeout(timer);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshTrigger]);

  // Expose refresh function globally for other components
  useEffect(() => {
    window.refreshSidebar = () => loadSessions(false);
    return () => {
      delete window.refreshSidebar;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleDeleteSession = async (sessionId, e) => {
    e.stopPropagation();
    if (window.confirm('Are you sure you want to delete this chat?')) {
      try {
        // Optimistically update UI
        setSessions(prev => prev.filter(s => s.id !== sessionId));
        if (currentSessionId === sessionId) {
          onNewChat();
        }
        // Then delete from backend
        await api.delete(`/api/sessions/${sessionId}`);
      } catch (error) {
        console.error('Error deleting session:', error);
        // Reload on error to restore state
        loadSessions(false);
        alert('Failed to delete session');
      }
    }
  };

  const handleNewChatClick = () => {
    onNewChat();
    onTabChange('chat');
  };

  const formatDate = (dateString) => {
    const date = new Date(dateString);
    const now = new Date();
    const diff = now - date;
    const minutes = Math.floor(diff / 60000);
    const hours = Math.floor(diff / 3600000);
    const days = Math.floor(diff / 86400000);

    if (minutes < 1) return 'Just now';
    if (minutes < 60) return `${minutes}m ago`;
    if (hours < 24) return `${hours}h ago`;
    if (days < 7) return `${days}d ago`;
    return date.toLocaleDateString();
  };

  return (
    <div className="chat-history-sidebar">
      {/* New Chat Button at Top */}
      <button className="new-chat-top-btn" onClick={handleNewChatClick}>
        <Plus size={18} />
        New Chat
      </button>

      {/* Chat History Section */}
      <div className="history-section">
        <div className="section-label">Chat History</div>
        <div className="sessions-list">
          {loading && sessions.length === 0 ? (
            <div className="loading-sessions">Loading...</div>
          ) : sessions.length === 0 ? (
            <div className="empty-sessions">
              <p>No chat history yet</p>
            </div>
          ) : (
            sessions.map((session) => (
              <div
                key={session.id}
                className={`session-item ${currentSessionId === session.id ? 'active' : ''}`}
                onClick={() => {
                  onSessionSelect(session.id);
                  onTabChange('chat');
                }}
              >
                <div className="session-content">
                  <div className="session-icon">
                    <MessageSquare size={16} />
                  </div>
                  <div className="session-info">
                    <div className="session-name">{session.session_name || 'New Chat'}</div>
                    <div className="session-meta">
                      <Clock size={12} />
                      <span>{formatDate(session.updated_at)}</span>
                    </div>
                  </div>
                </div>
                <button
                  className="delete-session-btn"
                  onClick={(e) => handleDeleteSession(session.id, e)}
                  title="Delete chat"
                >
                  <Trash2 size={14} />
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Navigation Buttons */}
      <div className="nav-section">
        <div className="section-label">Navigation</div>
        <nav className="sidebar-nav">
          <button
            className={`nav-btn ${activeTab === 'upload' ? 'active' : ''}`}
            onClick={() => onTabChange('upload')}
          >
            <FileText size={18} />
            Upload PDF
          </button>
          <button
            className={`nav-btn ${activeTab === 'chat' ? 'active' : ''}`}
            onClick={() => onTabChange('chat')}
          >
            <MessageCircle size={18} />
            Chat
          </button>
        </nav>
      </div>
    </div>
  );
};

export default ChatHistorySidebar;
