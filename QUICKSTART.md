# Quick Start Guide

## Prerequisites Checklist

- [ ] Python 3.8+ installed
- [ ] Node.js 16+ installed
- [ ] Groq API key ([Get one here](https://console.groq.com/))
- [ ] Gmail account (for email reports)

## 5-Minute Setup

### Step 1: Backend Setup (2 minutes)

```bash
# Navigate to project directory
cd Study_Stupid

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirement.txt

# Create .env file (copy from example)
cp .env.example .env

# Edit .env file and add your credentials
# GROQ_API_KEY=your_key_here
# EMAIL_ADDRESS=your_email@gmail.com
# EMAIL_PASSWORD=your_app_password
```

### Step 2: Frontend Setup (2 minutes)

```bash
# In a new terminal, navigate to frontend
cd frontend

# Install dependencies
npm install
```

### Step 3: Run the Application (1 minute)

**Terminal 1 - Backend:**
```bash
cd Study_Stupid
source venv/bin/activate
python app.py
```

**Terminal 2 - Frontend:**
```bash
cd Study_Stupid/frontend
npm start
```

### Step 4: Use the Application

1. Open `http://localhost:3000` in your browser
2. Upload a PDF document
3. Start chatting!

## Troubleshooting

### "Module not found" errors
- Make sure virtual environment is activated
- Run `pip install -r requirement.txt` again

### "Cannot find module" errors (frontend)
- Make sure you're in the `frontend` directory
- Run `npm install` again

### Audio/Speech not working
- Check browser permissions for microphone
- Ensure microphone is connected and working

### Email not sending
- Verify `.env` file has correct credentials
- For Gmail: Use App Password, not regular password
- Check spam folder

### Port already in use
- Backend: Change port in `app.py` (line 426)
- Frontend: Change port in `frontend/package.json` or use `PORT=3001 npm start`

## Common Commands

```bash
# Backend
python app.py              # Start Flask server
pip install -r requirement.txt  # Install dependencies
source venv/bin/activate   # Activate virtual environment

# Frontend
npm start                  # Start React dev server
npm install                # Install dependencies
npm run build              # Build for production
```

## Need Help?

Check the main [README.md](README.md) for detailed documentation.

