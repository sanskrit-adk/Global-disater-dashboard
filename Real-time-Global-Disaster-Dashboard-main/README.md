# Global Disaster Management Dashboard

A real-time disaster monitoring system that collects data from Reddit, processes it with NLP, and displays insights on a web dashboard.

## Features

- Real-time data collection from multiple Reddit sources
- Advanced NLP processing for disaster classification
- Automatic severity scoring and sentiment analysis
- WebSocket-based real-time updates
- Interactive dashboard with charts and visualizations
- Automatic data cleanup after 50 days
- Location-based incident tracking
- Critical alert notifications

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   python -m spacy download en_core_web_sm
   ```

2. Configure Reddit API credentials in fetch_data.py

3. Start the system:
   ```bash
   # Terminal 1: Start API server
   python main.py
   
   # Terminal 2: Start data collection
   python fetch_data.py
   
   # Terminal 3: Start web server for frontend
   python -m http.server 9000
   ```

4. Open dashboard: http://localhost:9000

## System Components

- `fetch_data.py`: Data collection and NLP processing
- `main.py`: FastAPI backend with WebSocket support
- `index.html`: Real-time dashboard frontend
- `setup.py`: System setup and initialization

## Configuration

Update Reddit API credentials in fetch_data.py:
- client_id: Your Reddit app client ID
- client_secret: Your Reddit app client secret
- user_agent: Your app identifier

## Data Retention

Data is automatically deleted after 50 days to comply with storage policies.
