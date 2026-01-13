import React, { useState, useEffect } from 'react';
import api from '../utils/api';
import { Mail, Calendar, Download, Loader, CheckCircle, AlertCircle, BarChart3 } from 'lucide-react';
import './ReportPanel.css';

const ReportPanel = ({ userId }) => {
  const [email, setEmail] = useState('');
  const [report, setReport] = useState('');
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState({ type: '', text: '' });
  const [weeklyEnabled, setWeeklyEnabled] = useState(false);
  const [stats, setStats] = useState({ totalQuestions: 0, topTopics: [] });
  const [loadingStats, setLoadingStats] = useState(true);

  // Load stats from database
  useEffect(() => {
    loadStats();
  }, [userId]);

  const loadStats = async () => {
    try {
      setLoadingStats(true);
      const response = await api.get('/api/report-stats', {
        params: { user_id: userId }
      });
      setStats({
        totalQuestions: response.data.total_questions || 0,
        topTopics: response.data.top_topics || []
      });
    } catch (error) {
      console.error('Error loading stats:', error);
    } finally {
      setLoadingStats(false);
    }
  };

  const handleGenerateReport = async (sendEmail = false) => {
    setLoading(true);
    setMessage({ type: '', text: '' });

    try {
      const response = await api.post('/api/generate-report', {
        user_id: userId,
        email: sendEmail ? email : null,
      });

      setReport(response.data.report);
      
      // Refresh stats after generating report
      loadStats();
      
      if (sendEmail && response.data.email_sent) {
        setMessage({ type: 'success', text: 'Report generated and sent to your email!' });
      } else if (sendEmail) {
        setMessage({ type: 'error', text: 'Report generated but email failed to send.' });
      } else {
        setMessage({ type: 'success', text: 'Report generated successfully!' });
      }
    } catch (error) {
      setMessage({
        type: 'error',
        text: error.response?.data?.error || 'Failed to generate report. Please try again.',
      });
      setReport('');
    } finally {
      setLoading(false);
    }
  };

  const handleScheduleWeekly = async () => {
    if (!email) {
      setMessage({ type: 'error', text: 'Please enter your email address first.' });
      return;
    }

    setLoading(true);
    setMessage({ type: '', text: '' });

    try {
      const response = await api.post('/api/schedule-report', {
        user_id: userId,
        email: email,
        enabled: !weeklyEnabled,
      });

      const newEnabledState = response.data.enabled !== undefined 
        ? response.data.enabled 
        : !weeklyEnabled;
      
      setWeeklyEnabled(newEnabledState);
      setMessage({
        type: 'success',
        text: response.data.message || (newEnabledState 
          ? 'Weekly reports enabled! Reports will be sent every Monday at 9:00 AM.'
          : 'Weekly reports disabled.'),
      });
    } catch (error) {
      setMessage({
        type: 'error',
        text: error.response?.data?.error || 'Failed to schedule reports. Please try again.',
      });
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadReport = () => {
    if (!report) {
      setMessage({ type: 'error', text: 'Please generate a report first.' });
      return;
    }

    const blob = new Blob([report], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `study-report-${new Date().toISOString().split('T')[0]}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div className="report-panel">
      <div className="report-header">
        <BarChart3 size={32} className="report-icon" />
        <h2>Study Reports & Analytics</h2>
        <p>Track your learning progress and receive weekly summaries</p>
      </div>

      <div className="report-content">
        <div className="stats-cards">
          <div className="stat-card">
            <h3>Total Questions</h3>
            {loadingStats ? (
              <div className="stat-loading">
                <Loader className="spinner" size={20} />
              </div>
            ) : (
              <p className="stat-value">{stats.totalQuestions}</p>
            )}
          </div>
          <div className="stat-card">
            <h3>Top Topics</h3>
            {loadingStats ? (
              <div className="stat-loading">
                <Loader className="spinner" size={20} />
              </div>
            ) : (
              <div className="topics-list">
                {stats.topTopics.length > 0 ? (
                  stats.topTopics.slice(0, 5).map((item, idx) => (
                    <div key={idx} className="topic-item">
                      <span className="topic-name">{item.topic}</span>
                      <span className="topic-count">{item.count}</span>
                    </div>
                  ))
                ) : (
                  <p className="no-data">No topics yet</p>
                )}
              </div>
            )}
          </div>
        </div>

        <div className="report-actions">
          <div className="action-card">
            <h3>
              <Mail size={20} />
              Generate Report
            </h3>
            <p>Create a detailed report of your study activity</p>
            
            <div className="email-input-group">
              <input
                type="email"
                placeholder="Enter your email (optional)"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="email-input"
              />
            </div>

            <div className="action-buttons">
              <button
                onClick={() => handleGenerateReport(false)}
                disabled={loading || stats.totalQuestions === 0}
                className="action-btn primary"
              >
                {loading ? (
                  <>
                    <Loader className="spinner" size={18} />
                    Generating...
                  </>
                ) : (
                  <>
                    <Download size={18} />
                    Generate Report
                  </>
                )}
              </button>
              
              {email && (
                <button
                  onClick={() => handleGenerateReport(true)}
                  disabled={loading || stats.totalQuestions === 0}
                  className="action-btn secondary"
                >
                  <Mail size={18} />
                  Generate & Email
                </button>
              )}
            </div>
          </div>

          <div className="action-card">
            <h3>
              <Calendar size={20} />
              Weekly Reports
            </h3>
            <p>Automatically receive reports every Monday at 9:00 AM</p>
            
            <div className="email-input-group">
              <input
                type="email"
                placeholder="Enter your email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="email-input"
                required
              />
            </div>

            <button
              onClick={handleScheduleWeekly}
              disabled={loading || !email}
              className={`action-btn ${weeklyEnabled ? 'danger' : 'success'}`}
            >
              {loading ? (
                <>
                  <Loader className="spinner" size={18} />
                  Processing...
                </>
              ) : (
                <>
                  <Calendar size={18} />
                  {weeklyEnabled ? 'Disable Weekly Reports' : 'Enable Weekly Reports'}
                </>
              )}
            </button>

            {weeklyEnabled && (
              <div className="status-indicator">
                <CheckCircle size={16} />
                <span>Weekly reports are enabled</span>
              </div>
            )}
          </div>
        </div>

        {message.text && (
          <div className={`message ${message.type}`}>
            {message.type === 'success' ? (
              <CheckCircle size={20} />
            ) : (
              <AlertCircle size={20} />
            )}
            <span>{message.text}</span>
          </div>
        )}

        {report && (
          <div className="report-display">
            <div className="report-header-section">
              <h3>Generated Report</h3>
              <button onClick={handleDownloadReport} className="download-btn">
                <Download size={18} />
                Download
              </button>
            </div>
            <div className="report-content-text">
              <pre>{report}</pre>
            </div>
          </div>
        )}

        {stats.totalQuestions === 0 && !loadingStats && (
          <div className="empty-report">
            <BarChart3 size={48} />
            <p>No chat history available. Start chatting to generate reports!</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default ReportPanel;
