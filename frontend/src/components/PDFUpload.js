import React, { useState } from 'react';
import api from '../utils/api';
import { Upload, FileText, CheckCircle, AlertCircle } from 'lucide-react';
import './PDFUpload.css';

const PDFUpload = ({ onFileUpload, uploadedFile }) => {
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState({ type: '', text: '' });

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    if (selectedFile && selectedFile.type === 'application/pdf') {
      setFile(selectedFile);
      setMessage({ type: '', text: '' });
    } else {
      setMessage({ type: 'error', text: 'Please select a valid PDF file' });
      setFile(null);
    }
  };

  const handleUpload = async () => {
    if (!file) {
      setMessage({ type: 'error', text: 'Please select a file first' });
      return;
    }

    const formData = new FormData();
    formData.append('file', file);

    setUploading(true);
    setMessage({ type: '', text: '' });

    try {
      // Use the api instance which handles FormData correctly
      // Direct connection to backend (http://localhost:5001/api/upload-pdf)
      const response = await api.post('/api/upload-pdf', formData);

      setMessage({ type: 'success', text: response.data.message });
      onFileUpload(response.data.filename);
      setFile(null);
      // Reset file input
      document.getElementById('pdf-input').value = '';
    } catch (error) {
      console.error('Upload error:', error);
      const errorMessage = error.response?.data?.error || error.message || 'Failed to upload PDF. Please try again.';
      setMessage({
        type: 'error',
        text: errorMessage,
      });
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="pdf-upload-container">
      <div className="upload-card">
        <div className="upload-header">
          <FileText size={48} className="upload-icon" />
          <h2>Upload Your PDF Document</h2>
          <p>Upload a PDF file to start chatting with your AI study buddy</p>
        </div>

        <div className="upload-area">
          <input
            type="file"
            id="pdf-input"
            accept=".pdf"
            onChange={handleFileChange}
            className="file-input"
          />
          <label htmlFor="pdf-input" className="file-label">
            <Upload size={24} />
            <span>{file ? file.name : 'Choose PDF File'}</span>
          </label>
        </div>

        {file && (
          <div className="file-info">
            <FileText size={20} />
            <span>{file.name}</span>
            <span className="file-size">
              ({(file.size / 1024 / 1024).toFixed(2)} MB)
            </span>
          </div>
        )}

        <button
          onClick={handleUpload}
          disabled={!file || uploading}
          className="upload-btn"
        >
          {uploading ? 'Uploading...' : 'Upload PDF'}
        </button>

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

        {uploadedFile && (
          <div className="current-file">
            <CheckCircle size={20} className="check-icon" />
            <span>Current Document: {uploadedFile}</span>
          </div>
        )}
      </div>
    </div>
  );
};

export default PDFUpload;

