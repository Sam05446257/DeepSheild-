#  DeepShield – See Beyond the Surface

**AI Deepfake Detection & Digital Media Forensics Platform**

DeepShield is a cybersecurity-focused digital media investigation platform designed to analyze images and videos, identify potential signs of AI generation and manipulation, extract digital metadata, and investigate the online presence of visual media.

The platform brings together image forensics, video frame analysis, metadata inspection, reverse image investigation, and forensic report generation in one interface.

Built with React, FastAPI, Python, and computer vision technologies, DeepShield aims to make digital media verification more accessible through an interactive and structured investigation workflow.

---

##  Project Objectives

- Investigate the authenticity of digital images and videos.
- Identify potential AI-generated and manipulated visual content.
- Examine image metadata and available digital traces.
- Explore publicly accessible online appearances of images.
- Compare media files to identify visual differences.
- Maintain investigation records and generate downloadable reports.
- Provide a centralized interface for digital media forensics.

---

## ✨ Features

### 1. AI Image Analysis
- Upload and analyze digital images.
- Optional integration with pretrained AI image classification models.
- Display detection classifications and confidence information when a model is configured.
- Provide an inconclusive result when a model is unavailable.

### 2. Image Manipulation Analysis
- Error Level Analysis (ELA)-style image heatmaps.
- Visual examination of potentially suspicious image regions.
- Image property and manipulation indicators.

### 3. Video Analysis
- Upload video files for investigation.
- Extract selected frames using OpenCV.
- Analyze sampled frames using available image-analysis indicators.
- Display extracted frames in an investigation timeline.
- Review individual frames.

### 4. Metadata & EXIF Scanner
- Extract available image metadata.
- Examine image dimensions and file properties.
- Inspect available camera and software information.
- Identify missing metadata fields.

### 5. Reverse Image Investigation
- Reverse image search interface.
- Bing Visual Search integration point.
- Display source information and matching image records.
- Demo mode with clearly identified sample results when live search is unavailable.

### 6. Media Comparison
- Upload and compare two images.
- View images side by side.
- Examine pixel-level differences.
- Generate a basic visual comparison.

### 7. Investigation History
- Store investigation records using SQLite.
- Search and filter previous investigations.
- View investigation details.
- Delete investigation records.

### 8. PDF Forensic Reports
- Generate downloadable PDF investigation reports.
- Include media information and analysis findings.
- Organize investigation results into a structured report.

### 9. User Authentication & Security
- User registration and login.
- Password hashing.
- Investigation ownership.
- Security headers.
- Temporary upload cleanup.
- Environment-based configuration.

---

##  Technology Stack

| Technology | Purpose |
|---|---|
| React.js | Frontend development |
| Vite | Frontend development server and build |
| FastAPI | Backend REST API |
| Python | Backend processing |
| OpenCV | Video and image processing |
| Pillow | Image handling |
| NumPy | Numerical image analysis |
| SQLite | Investigation database |
| ReportLab | PDF report generation |
| CSS | User interface styling |

---

##  Project Architecture

```text
DeepShield/
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── layouts/
│   │   ├── services/
│   │   └── assets/
│   ├── package.json
│   └── vite.config.js
│
├── backend/
│   ├── routes/
│   ├── services/
│   ├── models/
│   ├── database/
│   ├── security/
│   ├── main.py
│   └── requirements.txt
│
├── README.md
├── .gitignore
└── .env.example
```

*The directory structure above represents the intended organization; refer to the actual repository for the complete file structure.*

---

##  Installation & Setup

### Prerequisites

- Python 3.10+
- Node.js and npm
- Git

### 1. Clone the repository

```bash
git clone YOUR_REPOSITORY_URL
cd DeepShield
```

### 2. Configure the backend

```bash
cd backend
python -m venv venv
```

Activate the virtual environment:

**Windows:**

```bash
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure the environment variables using the provided `.env.example` file. Keep your actual `.env` file private.

Start the backend:

```bash
uvicorn main:app --reload
```

### 3. Configure the frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

### 4. Open the application

Frontend:

```text
http://127.0.0.1:5173/
```

Backend API:

```text
http://127.0.0.1:8000/
```

These are local development addresses, not public deployment URLs.

---

## 🔬 Current Development Status

DeepShield has progressed through six development stages:

| Stage | Implementation |
|---|---|
| Stage 1 | Landing page, dashboard, navigation, image upload, metadata extraction and SQLite |
| Stage 2 | Image analysis, ELA-style heatmap and optional AI classifier integration |
| Stage 3 | Video upload, frame extraction and frame-level review |
| Stage 4 | Reverse image search interface and Bing integration point |
| Stage 5 | Image comparison, investigation history and PDF reports |
| Stage 6 | Authentication, security improvements, metadata export and settings |

### Current Limitations & Future Improvements

- Configure and evaluate a real pretrained AI image detection model.
- Integrate a dedicated video deepfake detection model.
- Enable live Bing Visual Search using supported provider credentials.
- Implement automated backend and frontend testing.
- Expand image comparison beyond basic pixel differences.
- Strengthen authentication, session security and rate limiting.
- Complete formal security testing and production hardening.
- Explore PostgreSQL migration and public deployment.

---

## Security Considerations

DeepShield is designed with basic application security practices, including:

- Secure upload validation.
- Password hashing.
- Environment-based secret management.
- Temporary file cleanup.
- Investigation ownership.
- Security response headers.

The current implementation is a local prototype and requires further security review before production use.

---

##  Disclaimer

DeepShield is an experimental digital media forensics project.

AI detection scores, image manipulation indicators, metadata findings, and visual similarity results are not definitive proof that media is authentic or fake.

AI-generated content detection can produce false positives and false negatives. Video analysis currently relies on sampled-frame image indicators and does not use a dedicated video deepfake detection model.

Reverse image search demo records are illustrative and should not be interpreted as actual online discoveries.

---

##  Future Vision

The long-term goal of DeepShield is to develop a more comprehensive digital media investigation platform with improved AI detection, advanced video forensics, reliable online source discovery, and enhanced forensic reporting.

The project will continue evolving through model integration, testing, and additional digital investigation capabilities.

---

##  Author

Developed as a cybersecurity and digital media forensics project.

**Project:** DeepShield – See Beyond the Surface

**Domain:** Cybersecurity | Digital Forensics | AI Media Verification

---

Investigate the media. Examine the evidence. See beyond the surface.
