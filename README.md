# AIFlow Studio

**Build Once. Configure Forever.**

AIFlow Studio is a Creative AI Operating System that allows you to build and configure AI-powered workflows without writing code.

## Version

**v1.0.0** - Foundation

## Tech Stack

### Frontend
- React
- Vite
- TailwindCSS
- shadcn/ui
- Framer Motion
- React Router
- Zustand
- Firebase Authentication

### Backend
- FastAPI
- Python
- Firebase Admin SDK

### Database & Storage
- Firebase Firestore
- Cloudinary (prepared, not yet functional)

## Getting Started

### Prerequisites

- Node.js 18+ and npm
- Python 3.9+
- Firebase project with Authentication enabled
- Cloudinary account (optional)

### Installation

#### 1. Clone the repository

```bash
git clone <repository-url>
cd aiflow-studio
```

#### 2. Setup Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# Copy and configure environment variables
cp .env.example .env
# Edit .env with your configuration

# Start the backend
python main.py
```

The backend will run on `http://localhost:8000`

#### 3. Setup Frontend

```bash
cd frontend
npm install

# Copy and configure environment variables
cp .env.example .env
# Edit .env with your Firebase configuration

# Start the frontend
npm run dev
```

The frontend will run on `http://localhost:5173`

### Firebase Setup

1. Create a Firebase project at [https://console.firebase.google.com](https://console.firebase.google.com)
2. Enable Authentication with Google sign-in provider
3. Create a Firestore database
4. Generate a service account key for the backend
5. Add your Firebase configuration to `.env` files

## Project Structure

```
aiflow-studio/
├── frontend/               # React application
│   ├── src/
│   │   ├── components/     # Reusable UI components
│   │   │   └── ui/         # shadcn/ui components
│   │   ├── pages/          # Page components
│   │   ├── layouts/        # Layout components
│   │   ├── hooks/          # Custom React hooks
│   │   ├── services/       # API and Firebase services
│   │   ├── stores/         # Zustand stores
│   │   ├── lib/            # Utility functions
│   │   ├── types/          # TypeScript types
│   │   └── styles/         # Global styles
│   └── ...
└── backend/                # FastAPI application
    ├── app/
    │   ├── api/            # API routes
    │   ├── core/           # Core services
    │   ├── config/         # Configuration
    │   ├── models/         # Data models
    │   ├── services/       # Business logic
    │   └── utils/          # Utility functions
    └── main.py             # Entry point
```

## API Endpoints

### Health Check

```
GET /api/health
```

Response:
```json
{
  "status": "ok",
  "version": "1.0.0",
  "services": {
    "firebase": {
      "service": "Firebase",
      "status": "connected",
      "project_id": "your-project-id"
    },
    "cloudinary": {
      "service": "Cloudinary",
      "status": "disconnected",
      "cloud_name": "Not configured"
    }
  }
}
```

## Features

- ✅ Google Authentication
- ✅ Dashboard with system status
- ✅ Settings with multiple tabs
- ✅ About page
- ✅ Responsive sidebar navigation
- ✅ Dark mode support
- ✅ Modern UI with animations

## Coming Soon

- 🔜 AI workflow builder
- 🔜 Marketplace for extensions
- 🔜 Connection management
- 🔜 Email/Password authentication
- 🔜 Cloudinary file uploads

## License

MIT

---

**AIFlow Studio** - Build Once. Configure Forever.
