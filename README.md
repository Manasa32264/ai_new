# Study Buddy - AI Document Chat Assistant

A full-stack web application that allows users to upload PDF documents and chat with an AI assistant based on the document content. The application supports multiple interaction modes and provides comprehensive reporting features.

## Features

### 1. PDF Upload & Processing
- Upload PDF documents to create a knowledge base
- Automatic document processing using RAG (Retrieval Augmented Generation)
- Support for multiple PDF documents

### 2. Three Chat Modes (All in One Page)
- **Text → Text**: Type questions and receive text responses
- **Text → Speech**: Type questions and receive audio responses
- **Speech → Text**: Ask questions via voice and receive text responses

### 3. Chat History
- Persistent chat history stored in localStorage
- Similar to ChatGPT interface with message history
- Clear history functionality

### 4. Weekly Reports
- Automatic weekly email reports (sent every Monday at 9:00 AM)
- Manual report generation with email option
- Report includes:
  - Total questions asked
  - Top 5 topics explored
  - Recent search history
- Download reports as text files

## Technology Stack

### Backend
- **Flask**: Web framework
- **LangChain**: RAG implementation
- **Groq**: LLM provider (Llama 3.3 70B)
- **FAISS**: Vector database for embeddings
- **HuggingFace**: Sentence transformers for embeddings
- **PyPDF**: PDF processing
- **SpeechRecognition**: Speech-to-text conversion
- **pyttsx3**: Text-to-speech conversion

### Frontend
- **React**: UI framework
- **Axios**: HTTP client
- **Lucide React**: Icons
- **CSS3**: Styling with modern gradients and animations

## Installation

### Prerequisites
- Python 3.8+
- Node.js 16+
- npm or yarn

### Backend Setup

1. **Navigate to the project directory:**
   ```bash
   cd Study_Stupid
   ```

2. **Create a virtual environment (recommended):**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install Python dependencies:**
   ```bash
   pip install -r requirement.txt
   ```

4. **Create a `.env` file in the root directory:**
   ```env
   GROQ_API_KEY=your_groq_api_key_here
   EMAIL_ADDRESS=your_email@gmail.com
   EMAIL_PASSWORD=your_app_password_here
   ```

   **Note for Gmail:**
   - You'll need to generate an "App Password" from your Google Account settings
   - Go to: Google Account → Security → 2-Step Verification → App passwords

5. **Install system dependencies for audio (if needed):**
   ```bash
   # macOS
   brew install portaudio
   
   # Ubuntu/Debian
   sudo apt-get install portaudio19-dev
   
   # Windows
   # PyAudio wheels should install automatically
   ```

### Frontend Setup

1. **Navigate to the frontend directory:**
   ```bash
   cd frontend
   ```

2. **Install dependencies:**
   ```bash
   npm install
   ```

## Running the Application

### Start the Backend Server

1. **Activate your virtual environment (if not already activated):**
   ```bash
   source venv/bin/activate
   ```

2. **Run the Flask server:**
   ```bash
   python app.py
   ```

   The backend will run on `http://localhost:5000`

### Start the Frontend Development Server

1. **In a new terminal, navigate to the frontend directory:**
   ```bash
   cd frontend
   ```

2. **Start the React development server:**
   ```bash
   npm start
   ```

   The frontend will run on `http://localhost:3000` and automatically open in your browser.

## Usage

1. **Upload a PDF:**
   - Click on "Upload PDF" in the sidebar
   - Select a PDF file from your computer
   - Click "Upload PDF" button
   - Wait for the file to be processed

2. **Start Chatting:**
   - Navigate to the "Chat" tab
   - Select your preferred chat mode:
     - **Text → Text**: Type and send questions
     - **Text → Speech**: Type questions and listen to responses
     - **Speech → Text**: Hold the microphone button to record your question
   - View your chat history below

3. **Generate Reports:**
   - Go to the "Reports" tab
   - View your statistics (total questions, top topics)
   - Generate a report manually or enable weekly automatic reports
   - Enter your email to receive reports via email

## API Endpoints

### PDF Upload
- `POST /api/upload-pdf`: Upload a PDF file

### Chat Endpoints
- `POST /api/chat`: Text input, text output
- `POST /api/chat/text-to-speech`: Text input, speech output
- `POST /api/chat/speech-to-text`: Speech input, text output

### Chat History
- `GET /api/chat-history?user_id=<id>`: Get chat history
- `POST /api/clear-history`: Clear chat history

### Reports
- `POST /api/generate-report`: Generate a report (optional email)
- `POST /api/schedule-report`: Enable/disable weekly reports

## Project Structure

```
Study_Stupid/
├── app.py                 # Flask backend server
├── agent.py               # LangChain agent setup
├── rag_core.py            # RAG chain implementation
├── main.py                # Original CLI version
├── requirement.txt        # Python dependencies
├── uploads/               # Uploaded PDF files (created automatically)
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   │   ├── PDFUpload.js/css
│   │   │   ├── ChatInterface.js/css
│   │   │   └── ReportPanel.js/css
│   │   ├── App.js/css
│   │   └── index.js/css
│   └── package.json
└── README.md
```

## Troubleshooting

### Audio Issues
- **Microphone not working**: Check browser permissions for microphone access
- **TTS not working**: Ensure `pyttsx3` is properly installed and system audio is enabled
- **Speech recognition errors**: Check internet connection (uses Google Speech Recognition API)

### PDF Upload Issues
- **File size error**: Maximum file size is 16MB
- **Processing error**: Ensure the PDF is not corrupted or password-protected

### Email Issues
- **Email not sending**: Verify your email credentials in `.env` file
- **Gmail issues**: Make sure you're using an App Password, not your regular password

### API Key Issues
- **GROQ_API_KEY error**: Sign up at [Groq](https://console.groq.com/) and get your API key
- **Rate limiting**: Groq has rate limits on free tier accounts

## Future Enhancements

- [ ] Database integration for persistent chat history
- [ ] User authentication and multi-user support
- [ ] Support for multiple file formats (DOCX, TXT, etc.)
- [ ] Advanced analytics and visualization
- [ ] Export reports in PDF format
- [ ] Custom report scheduling times
- [ ] Dark mode theme
- [ ] Mobile app version

## License

This project is open source and available for educational purposes.

## Contributing

Feel free to submit issues and enhancement requests!

## Support

For issues or questions, please open an issue on the repository or contact the development team.

