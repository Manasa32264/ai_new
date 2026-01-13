import axios from 'axios';

// Get backend URL - use environment variable or default to direct connection
// For file uploads, direct connection is more reliable than proxy
const getBackendUrl = () => {
  if (process.env.REACT_APP_BACKEND_URL) {
    return process.env.REACT_APP_BACKEND_URL;
  }
  // In development, connect directly to backend on port 5001
  // This avoids proxy issues with file uploads and CORS
  return 'http://localhost:5001';
};

// Create axios instance with base configuration
const api = axios.create({
  baseURL: getBackendUrl(),
  timeout: 300000, // 5 minutes timeout for large file uploads
});

// Request interceptor
api.interceptors.request.use(
  (config) => {
    // Don't set Content-Type for FormData - let axios handle it automatically
    // Axios will set multipart/form-data with boundary for FormData
    if (config.data instanceof FormData) {
      delete config.headers['Content-Type'];
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor for error handling
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response) {
      console.error('API Error Response:', {
        status: error.response.status,
        statusText: error.response.statusText,
        data: error.response.data,
        headers: error.response.headers
      });
    } else if (error.request) {
      console.error('API Error - No response received:', error.request);
    } else {
      console.error('API Error - Request setup:', error.message);
    }
    return Promise.reject(error);
  }
);

export default api;

