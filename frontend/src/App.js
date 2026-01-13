import React, { useState, useEffect } from 'react';
import './App.css';
import PDFUpload from './components/PDFUpload';
import ChatInterface from './components/ChatInterface';
import ChatHistorySidebar from './components/ChatHistorySidebar';
import { FileText, MessageCircle } from 'lucide-react';

function App() {
  const [activeTab, setActiveTab] = useState('chat');
  const [userId] = useState(() => {
    // Generate or retrieve user ID from localStorage
    let id = localStorage.getItem('userId');
    if (!id) {
      id = 'user_' + Date.now();
      localStorage.setItem('userId', id);
    }
    return id;
  });
  const [uploadedFile, setUploadedFile] = useState(() => {
    return localStorage.getItem('uploadedFile');
  });
  const [currentSessionId, setCurrentSessionId] = useState(() => {
    return localStorage.getItem('currentSessionId') ? parseInt(localStorage.getItem('currentSessionId')) : null;
  });
  const [chatHistory, setChatHistory] = useState([]);

  // Save session ID to localStorage
  useEffect(() => {
    if (currentSessionId) {
      localStorage.setItem('currentSessionId', currentSessionId.toString());
    } else {
      localStorage.removeItem('currentSessionId');
    }
  }, [currentSessionId]);

  // Save uploaded file to localStorage
  useEffect(() => {
    if (uploadedFile) {
      localStorage.setItem('uploadedFile', uploadedFile);
    } else {
      localStorage.removeItem('uploadedFile');
    }
  }, [uploadedFile]);

  const handleFileUpload = (filename) => {
    setUploadedFile(filename);
    setCurrentSessionId(null);
    setChatHistory([]);
  };

  const handleNewMessage = (message) => {
    setChatHistory(prev => [...prev, message]);
  };

  const handleNewChat = () => {
    setCurrentSessionId(null);
    setChatHistory([]);
  };

  const handleSessionSelect = async (sessionId) => {
    setCurrentSessionId(sessionId);
    // Load messages for this session will be handled by ChatInterface
  };

  const handleSessionCreated = (sessionId) => {
    setCurrentSessionId(sessionId);
    // Trigger sidebar refresh
    if (window.refreshSidebar) {
      window.refreshSidebar();
    }
  };

  return (
    <div className="App">
      <header className="app-header">
        <div className="header-left">
          <h1>
            <FileText className="header-icon" />
            Study Buddy
          </h1>
          <p>AI-Powered Document Chat Assistant</p>
        </div>
        {uploadedFile && (
          <div className="uploaded-file-display">
            <FileText size={18} />
            <span>Current Document: {uploadedFile}</span>
          </div>
        )}
      </header>

      <div className="main-container">
        <div className="sidebar">
          <ChatHistorySidebar
            userId={userId}
            currentSessionId={currentSessionId}
            onSessionSelect={handleSessionSelect}
            onNewChat={handleNewChat}
            uploadedFile={uploadedFile}
            activeTab={activeTab}
            onTabChange={setActiveTab}
            refreshTrigger={currentSessionId}
          />
        </div>

        <div className="content-area">
          {activeTab === 'upload' && (
            <PDFUpload onFileUpload={handleFileUpload} uploadedFile={uploadedFile} />
          )}
          {activeTab === 'chat' && (
            <ChatInterface
              userId={userId}
              sessionId={currentSessionId}
              chatHistory={chatHistory}
              onNewMessage={handleNewMessage}
              onNewChat={handleNewChat}
              onSessionCreated={handleSessionCreated}
              uploadedFile={uploadedFile}
            />
          )}
        </div>
      </div>
    </div>
  );
}

export default App;

