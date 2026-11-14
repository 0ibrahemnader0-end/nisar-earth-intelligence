# NISAR Earth Intelligence

> Monitor. Detect. Analyze. Understand.

A web platform that turns NASA NISAR satellite radar data into understandable earth-monitoring results using scientific processing and AI interpretation.

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.11+-green.svg)
![React](https://img.shields.io/badge/react-18-blue.svg)

## Architecture

```mermaid
graph TB
    subgraph Frontend["Frontend (React + Vite + TypeScript)"]
        UI[Bilingual UI AR/EN]
        MAP[Leaflet Map + Draw Tools]
        CHARTS[Recharts Time Series]
    end
    
    subgraph API["REST API (FastAPI)"]
        HEALTH["/api/health"]
        SERVICES["/api/services"]
        GEOCODE["/api/geocode"]
        AVAIL["/api/availability"]
        JOBS["/api/jobs"]
    end
    
    subgraph Engine["Analysis Engine"]
        FLOOD[Flood Monitoring]
        URBAN[Urban Change]
        SUBSID[Land Subsidence]
    end
    
    subgraph Data["Data Layer"]
        ASF[ASF DAAC Search]
        EA[Earthdata Auth]
        H5[HDF5 Streaming]
        CACHE[Disk Cache]
    end
    
    subgraph AI["AI Layer"]
        GEMINI[Google Gemini]
        TMPL[Template Fallback]
        VALID[Response Validator]
    end
    
    subgraph Output["Output"]
        PDF[PDF Reports]
        OVERLAY[Map Overlays]
    end
    
    Frontend --> API
    API --> Engine
    Engine --> Data
    Engine --> AI
    Engine --> Output
    Data --> ASF
    Data --> EA
```

## Features

- **5 Analysis Services**: Flood Monitoring, Urban Change Detection, Land Subsidence (3 active, 2 in development)
- **Interactive Map**: Draw polygons/rectangles for Area of Interest, place search with geocoding
- **Real Satellite Data**: Direct access to NISAR L2 products via ASF DAAC
- **AI Interpretation**: Google Gemini-powered analysis with strict validation (no invented data)
- **PDF Reports**: Full reports with Arabic RTL support
- **Bilingual UI**: Arabic (default) and English with RTL layout support
- **4 KPI Dashboard**: General Status, Affected Area, Maximum Change, Analysis Period

## Prerequisites

- Python 3.11+
- Node.js 20+
- NASA Earthdata Login account ([register here](https://urs.earthdata.nasa.gov/users/new))
- Google Gemini API key (optional, for AI interpretation)

## Quick Start

### 1. Clone and configure

```bash
git clone <repo-url>
cd nisar-earth-intelligence
cp .env.example .env
# Edit .env with your credentials
```

### 2. Set up environment variables

```env
EARTHDATA_USERNAME=your_username
EARTHDATA_PASSWORD=your_password
GEMINI_API_KEY=your_gemini_key  # optional
```

### 3. Run with Docker

```bash
docker-compose up --build
```

### 4. Run without Docker

**Backend:**
```bash
cd backend
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

### 5. Open the app

Navigate to http://localhost:5173

## API Overview

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | System health + auth status |
| `/api/services` | GET | List available analysis services |
| `/api/geocode?q=` | GET | Place search (Nominatim proxy) |
| `/api/availability` | POST | Check data availability for AOI + dates |
| `/api/jobs` | POST | Create analysis job |
| `/api/jobs/{id}` | GET | Job status + progress |
| `/api/jobs/{id}/result` | GET | Analysis results (KPIs, time series, AI) |
| `/api/jobs/{id}/overlay` | GET | Map overlay PNG |
| `/api/jobs/{id}/cancel` | POST | Cancel running job |
| `/api/jobs/{id}/report.pdf` | GET | Download PDF report |

Full OpenAPI docs available at http://localhost:8000/docs

## Analysis Services

### Flood Monitoring (Active)
- **Product**: NISAR L2 GCOV (HH backscatter)
- **Method**: Otsu adaptive thresholding on dB values
- **Output**: Flooded area classification, before/after comparison

### Urban Change Detection (Active)
- **Product**: NISAR L2 GCOV
- **Method**: Log-ratio change detection with morphological filtering
- **Output**: Change classification with area statistics

### Land Subsidence (Active)
- **Product**: NISAR L2 GUNW (unwrapped interferogram)
- **Method**: LOS displacement from unwrapped phase with coherence masking
- **Output**: Displacement map in mm with classification

### Earthquake & Deformation (In Development)
### Soil Moisture (In Development)

## Testing

```bash
# Backend tests
cd backend
pytest tests/ -v

# Frontend tests
cd frontend
npm test
```

## Project Structure

```
nisar-earth-intelligence/
├── frontend/                   # React + Vite + TypeScript
│   ├── src/
│   │   ├── components/         # UI components
│   │   │   ├── Map/            # Leaflet map, draw tools, overlays
│   │   │   ├── Setup/          # Service picker, AOI, dates
│   │   │   ├── Results/        # Dashboard, KPIs, charts, AI
│   │   │   ├── Progress/       # Job progress tracking
│   │   │   └── Common/         # Language toggle, errors, hero
│   │   ├── api/                # Typed API client
│   │   ├── i18n/               # Arabic/English translations
│   │   └── __tests__/          # Vitest tests
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI application
│   │   ├── api/                # Route handlers
│   │   ├── core/               # Config, logging, security
│   │   ├── data/               # ASF search, Earthdata, cache
│   │   ├── services/           # Analysis algorithms
│   │   ├── ai/                 # Gemini client, prompts, validators
│   │   ├── reports/            # PDF generation
│   │   └── models/             # Pydantic + SQLAlchemy
│   ├── tests/                  # Pytest tests
│   └── requirements.txt
├── docs/
│   └── VALIDATION.md           # Validation plans
├── docker-compose.yml
├── .env.example
├── PLAN.md                     # Architecture & research notes
└── README.md
```

## Known Limitations

1. NISAR has a 12-day repeat cycle — not all dates have data for every location
2. Subsidence analysis uses single InSAR pairs (limited accuracy vs. time-series approaches)
3. AI interpretation requires a Gemini API key; uses deterministic templates as fallback
4. NISAR files are large (5-25 GB); windowed reads minimize bandwidth but may be slow
5. Arabic PDF rendering quality depends on font availability

## Roadmap

- [ ] CSV/GIS export (GeoJSON, GeoTIFF download)
- [ ] Biomass & Ecosystem Monitoring service
- [ ] Time-series InSAR for improved subsidence
- [ ] Soil Moisture integration (NISAR L3 SME2)
- [ ] User accounts and saved analyses
- [ ] Monitoring alerts (email/webhook)

## License

MIT
