import sqlite3
import uvicorn
from fastapi import FastAPI, WebSocket, HTTPException, Query, BackgroundTasks
from fastapi.websockets import WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import json
import logging
from datetime import datetime, timedelta
import asyncio
from collections import defaultdict, Counter
import statistics
import os
import re
from math import sqrt

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('api_server.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="Global Disaster Management Dashboard API",
    description="Real-time disaster monitoring and analytics API",
    version="2.1.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files (for the dashboard)
if os.path.exists("index.html"):
    @app.get("/")
    async def serve_dashboard():
        return FileResponse("index.html")

# Pydantic models
class Post(BaseModel):
    id: str
    title: str
    text: Optional[str]
    timestamp: str
    location: Optional[str]
    source_subreddit: Optional[str]
    score: int = 0
    num_comments: int = 0

class Insight(BaseModel):
    post_id: str
    disaster_type: str
    severity_score: int
    sentiment: float
    location: Optional[str]
    date_time: str
    request_offer: Optional[str]
    trending_keywords: Optional[str]
    urgency_level: str
    confidence_score: float = 0.0
    affected_population: Optional[str]

class LiveStats(BaseModel):
    timestamp: str
    total_incidents: int
    urgent_incidents: int
    avg_sentiment: float
    top_disaster_type: str
    top_location: str
    hourly_count: int

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"New WebSocket connection. Total: {len(self.active_connections)}")
        
        # Send initial data to new connection
        try:
            dashboard_data = await get_dashboard_data()
            await websocket.send_json({
                "type": "initial_data",
                "data": dashboard_data
            })
        except Exception as e:
            logger.error(f"Error sending initial data: {e}")
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket disconnected. Total: {len(self.active_connections)}")
    
    async def broadcast_json(self, data: dict):
        if not self.active_connections:
            return
        
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(data)
            except Exception as e:
                logger.debug(f"Error broadcasting to WebSocket: {e}")
                disconnected.append(connection)
        
        # Remove disconnected connections
        for conn in disconnected:
            self.disconnect(conn)

# WebSocket manager
manager = ConnectionManager()

# Database helper functions
def get_db_connection():
    conn = sqlite3.connect("disaster_data.db", timeout=30.0)
    conn.row_factory = sqlite3.Row
    # Enable WAL mode for better concurrent access
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def dict_from_row(row):
    return dict(row) if row else None

# Location mapping for choropleth data
COUNTRY_MAPPING = {
    'california': 'USA', 'texas': 'USA', 'florida': 'USA', 'new york': 'USA', 'usa': 'USA',
    'united states': 'USA', 'america': 'USA', 'us': 'USA',
    'japan': 'JPN', 'tokyo': 'JPN', 'osaka': 'JPN',
    'china': 'CHN', 'beijing': 'CHN', 'shanghai': 'CHN',
    'india': 'IND', 'mumbai': 'IND', 'delhi': 'IND',
    'uk': 'GBR', 'england': 'GBR', 'london': 'GBR', 'united kingdom': 'GBR',
    'germany': 'DEU', 'berlin': 'DEU',
    'france': 'FRA', 'paris': 'FRA',
    'italy': 'ITA', 'rome': 'ITA',
    'spain': 'ESP', 'madrid': 'ESP',
    'canada': 'CAN', 'toronto': 'CAN', 'vancouver': 'CAN',
    'australia': 'AUS', 'sydney': 'AUS', 'melbourne': 'AUS',
    'brazil': 'BRA', 'rio': 'BRA', 'sao paulo': 'BRA',
    'mexico': 'MEX', 'mexico city': 'MEX',
    'russia': 'RUS', 'moscow': 'RUS',
    'south korea': 'KOR', 'seoul': 'KOR',
    'indonesia': 'IDN', 'jakarta': 'IDN',
    'turkey': 'TUR', 'istanbul': 'TUR',
    'iran': 'IRN', 'tehran': 'IRN',
    'pakistan': 'PAK', 'karachi': 'PAK',
    'bangladesh': 'BGD', 'dhaka': 'BGD',
    'nigeria': 'NGA', 'lagos': 'NGA',
    'egypt': 'EGY', 'cairo': 'EGY',
    'south africa': 'ZAF', 'cape town': 'ZAF',
    'argentina': 'ARG', 'buenos aires': 'ARG',
    'chile': 'CHL', 'santiago': 'CHL',
    'peru': 'PER', 'lima': 'PER',
    'colombia': 'COL', 'bogota': 'COL',
    'venezuela': 'VEN', 'caracas': 'VEN',
    'ukraine': 'UKR', 'kiev': 'UKR',
    'poland': 'POL', 'warsaw': 'POL',
    'netherlands': 'NLD', 'amsterdam': 'NLD',
    'belgium': 'BEL', 'brussels': 'BEL',
    'sweden': 'SWE', 'stockholm': 'SWE',
    'norway': 'NOR', 'oslo': 'NOR',
    'denmark': 'DNK', 'copenhagen': 'DNK',
    'finland': 'FIN', 'helsinki': 'FIN',
    'greece': 'GRC', 'athens': 'GRC',
    'portugal': 'PRT', 'lisbon': 'PRT',
    'switzerland': 'CHE', 'zurich': 'CHE',
    'austria': 'AUT', 'vienna': 'AUT',
    'czech republic': 'CZE', 'prague': 'CZE',
    'hungary': 'HUN', 'budapest': 'HUN',
    'romania': 'ROU', 'bucharest': 'ROU',
    'bulgaria': 'BGR', 'sofia': 'BGR',
    'croatia': 'HRV', 'zagreb': 'HRV',
    'serbia': 'SRB', 'belgrade': 'SRB',
    'israel': 'ISR', 'tel aviv': 'ISR',
    'saudi arabia': 'SAU', 'riyadh': 'SAU',
    'uae': 'ARE', 'dubai': 'ARE', 'abu dhabi': 'ARE',
    'qatar': 'QAT', 'doha': 'QAT',
    'kuwait': 'KWT', 'kuwait city': 'KWT',
    'thailand': 'THA', 'bangkok': 'THA',
    'vietnam': 'VNM', 'ho chi minh': 'VNM',
    'malaysia': 'MYS', 'kuala lumpur': 'MYS',
    'singapore': 'SGP',
    'philippines': 'PHL', 'manila': 'PHL',
    'new zealand': 'NZL', 'auckland': 'NZL'
}

def get_country_code(location):
    """Convert location to country code for choropleth map"""
    if not location:
        return None
    
    location_lower = location.lower().strip()
    
    # Direct mapping
    if location_lower in COUNTRY_MAPPING:
        return COUNTRY_MAPPING[location_lower]
    
    # Check if any key is contained in the location
    for key, code in COUNTRY_MAPPING.items():
        if key in location_lower or location_lower in key:
            return code
    
    return None

def extract_keywords(text):
    """Extract keywords from text for word cloud"""
    if not text:
        return []
    
    # Common disaster-related keywords
    disaster_keywords = [
        'fire', 'flood', 'earthquake', 'hurricane', 'tornado', 'storm', 'tsunami',
        'wildfire', 'drought', 'landslide', 'avalanche', 'volcano', 'cyclone',
        'blizzard', 'heatwave', 'emergency', 'evacuation', 'damage', 'rescue',
        'disaster', 'crisis', 'alert', 'warning', 'danger', 'threat', 'risk',
        'injured', 'casualties', 'destruction', 'power', 'outage', 'shelter'
    ]
    
    # Clean and split text
    text_lower = re.sub(r'[^\w\s]', ' ', text.lower())
    words = text_lower.split()
    
    # Filter for disaster keywords and meaningful words
    keywords = []
    for word in words:
        if (len(word) > 3 and 
            (word in disaster_keywords or 
             any(dk in word for dk in disaster_keywords) or
             word in ['help', 'need', 'lost', 'missing', 'safe', 'unsafe', 'emergency'])):
            keywords.append(word)
    
    return keywords

# Advanced analytics generation functions
async def generate_choropleth_data():
    """Generate data for choropleth map"""
    try:
        conn = get_db_connection()
        seven_days_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S')
        
        cursor = conn.execute("""
            SELECT location, COUNT(*) as incident_count, AVG(severity_score) as avg_severity
            FROM insights 
            WHERE date_time >= ? AND location IS NOT NULL
            GROUP BY location
            HAVING COUNT(*) >= 1
            ORDER BY incident_count DESC
        """, (seven_days_ago,))
        
        location_data = cursor.fetchall()
        conn.close()
        
        # Convert to country data
        country_data = defaultdict(lambda: {'incident_count': 0, 'severity_sum': 0, 'count': 0})
        
        for row in location_data:
            country_code = get_country_code(row['location'])
            if country_code:
                country_data[country_code]['incident_count'] += row['incident_count']
                country_data[country_code]['severity_sum'] += row['avg_severity'] * row['incident_count']
                country_data[country_code]['count'] += row['incident_count']
        
        # Format for choropleth
        choropleth_data = []
        for country_code, data in country_data.items():
            if data['count'] > 0:
                choropleth_data.append({
                    'country_code': country_code,
                    'country_name': country_code,  # In real app, you'd have a mapping
                    'incident_count': data['incident_count'],
                    'avg_severity': round(data['severity_sum'] / data['count'], 1)
                })
        
        return sorted(choropleth_data, key=lambda x: x['incident_count'], reverse=True)
        
    except Exception as e:
        logger.error(f"Error generating choropleth data: {e}")
        return []

async def generate_radar_data():
    """Generate data for radar chart"""
    try:
        conn = get_db_connection()
        seven_days_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S')
        
        cursor = conn.execute("""
            SELECT 
                disaster_type,
                AVG(severity_score) as avg_severity,
                COUNT(*) as frequency,
                AVG(confidence_score) as avg_confidence,
                AVG(sentiment) as avg_sentiment
            FROM insights 
            WHERE date_time >= ? AND disaster_type IS NOT NULL
            GROUP BY disaster_type
            HAVING COUNT(*) >= 2
            ORDER BY frequency DESC
            LIMIT 10
        """, (seven_days_ago,))
        
        disaster_data = cursor.fetchall()
        conn.close()
        
        if not disaster_data:
            return []
        
        # Normalize data for radar chart (0-100 scale)
        max_freq = max(row['frequency'] for row in disaster_data)
        max_severity = 10  # Severity is already 1-10
        
        radar_data = []
        for row in disaster_data:
            radar_data.append({
                'disaster_type': row['disaster_type'],
                'severity': (row['avg_severity'] / max_severity) * 100,
                'frequency': (row['frequency'] / max_freq) * 100,
                'confidence': row['avg_confidence'] * 100,
                'sentiment_positivity': ((row['avg_sentiment'] + 1) / 2) * 100  # Convert -1,1 to 0,100
            })
        
        return radar_data
        
    except Exception as e:
        logger.error(f"Error generating radar data: {e}")
        return []

async def generate_word_cloud_data():
    """Generate data for word cloud"""
    try:
        conn = get_db_connection()
        seven_days_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S')
        
        # Get trending keywords and post titles
        cursor = conn.execute("""
            SELECT i.trending_keywords, p.title, i.severity_score
            FROM insights i
            JOIN posts p ON i.post_id = p.id
            WHERE i.date_time >= ? 
            AND (i.trending_keywords IS NOT NULL OR p.title IS NOT NULL)
        """, (seven_days_ago,))
        
        text_data = cursor.fetchall()
        logger.info(f"Found {len(text_data)} text records for word cloud")
        
        # If no real data, generate sample data for testing
        if len(text_data) == 0:
            logger.warning("No word cloud data found, generating sample data")
            sample_words = [
                {'text': 'earthquake', 'size': 50, 'max_severity': 8},
                {'text': 'fire', 'size': 45, 'max_severity': 7},
                {'text': 'flood', 'size': 40, 'max_severity': 6},
                {'text': 'emergency', 'size': 35, 'max_severity': 9},
                {'text': 'rescue', 'size': 30, 'max_severity': 5},
                {'text': 'damage', 'size': 25, 'max_severity': 7},
                {'text': 'evacuation', 'size': 20, 'max_severity': 8},
                {'text': 'storm', 'size': 18, 'max_severity': 6},
                {'text': 'disaster', 'size': 15, 'max_severity': 9},
                {'text': 'alert', 'size': 12, 'max_severity': 5}
            ]
            return sample_words
        
        conn.close()
        
        # Extract all keywords
        word_count = Counter()
        word_severity = defaultdict(list)
        
        for row in text_data:
            severity = row['severity_score'] or 1
            
            # Process keywords
            if row['trending_keywords']:
                keywords = extract_keywords(row['trending_keywords'])
                for keyword in keywords:
                    word_count[keyword] += 1
                    word_severity[keyword].append(severity)
            
            # Process titles
            if row['title']:
                keywords = extract_keywords(row['title'])
                for keyword in keywords:
                    word_count[keyword] += 1
                    word_severity[keyword].append(severity)
        
        # Format for word cloud (top 50 words)
        word_cloud_data = []
        for word, count in word_count.most_common(50):
            max_severity = max(word_severity[word]) if word_severity[word] else 1
            word_cloud_data.append({
                'text': word,
                'size': min(count * 8, 100),  # Scale size
                'max_severity': max_severity
            })
        
        logger.info(f"Generated {len(word_cloud_data)} words for word cloud")
        
        # If still no meaningful data, add fallback
        if len(word_cloud_data) == 0:
            word_cloud_data = [
                {'text': 'monitoring', 'size': 30, 'max_severity': 5},
                {'text': 'system', 'size': 25, 'max_severity': 3},
                {'text': 'active', 'size': 20, 'max_severity': 4}
            ]
        
        return word_cloud_data
        
    except Exception as e:
        logger.error(f"Error generating word cloud data: {e}")
        # Return fallback data on error
        return [
            {'text': 'emergency', 'size': 40, 'max_severity': 8},
            {'text': 'alert', 'size': 35, 'max_severity': 7},
            {'text': 'monitoring', 'size': 30, 'max_severity': 5},
            {'text': 'system', 'size': 25, 'max_severity': 4},
            {'text': 'active', 'size': 20, 'max_severity': 3}
        ]

async def generate_stream_data():
    """Generate data for stream graph"""
    try:
        conn = get_db_connection()
        fourteen_days_ago = (datetime.now() - timedelta(days=14)).strftime('%Y-%m-%d')
        
        cursor = conn.execute("""
            SELECT 
                DATE(date_time) as date,
                disaster_type,
                COUNT(*) as count
            FROM insights 
            WHERE date_time >= ? AND disaster_type IS NOT NULL
            GROUP BY DATE(date_time), disaster_type
            ORDER BY date, disaster_type
        """, (fourteen_days_ago,))
        
        daily_data = cursor.fetchall()
        conn.close()
        
        if not daily_data:
            return []
        
        # Organize data by disaster type
        disaster_series = defaultdict(lambda: defaultdict(int))
        all_dates = set()
        
        for row in daily_data:
            date = row['date']
            disaster_type = row['disaster_type']
            count = row['count']
            
            disaster_series[disaster_type][date] = count
            all_dates.add(date)
        
        # Convert to stream format
        all_dates = sorted(all_dates)
        stream_data = []
        
        # Only include disaster types with significant data
        for disaster_type, date_counts in disaster_series.items():
            total_incidents = sum(date_counts.values())
            if total_incidents >= 3:  # Minimum threshold
                series_data = []
                for date in all_dates:
                    series_data.append({
                        'date': date,
                        'count': date_counts.get(date, 0)
                    })
                
                stream_data.append({
                    'name': disaster_type,
                    'data': series_data
                })
        
        # Sort by total incidents (most active first)
        stream_data.sort(key=lambda x: sum(d['count'] for d in x['data']), reverse=True)
        
        return stream_data[:10]  # Top 10 disaster types
        
    except Exception as e:
        logger.error(f"Error generating stream data: {e}")
        return []

# WebSocket endpoint with heartbeat
@app.websocket("/ws/insights")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Send heartbeat every 30 seconds
            await asyncio.sleep(30)
            await websocket.send_json({"type": "heartbeat", "timestamp": datetime.now().isoformat()})
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket)

# Endpoint to receive new insights
@app.post("/new_insight")
async def receive_insight(insight: Insight, background_tasks: BackgroundTasks):
    """Receive new insight and broadcast to connected clients"""
    logger.info(f"Received new insight: {insight.disaster_type} in {insight.location}")
    
    # Broadcast to WebSocket clients
    await manager.broadcast_json({
        "type": "new_insight",
        "data": insight.dict(),
        "timestamp": datetime.now().isoformat()
    })
    
    # Schedule background task to update dashboard
    background_tasks.add_task(broadcast_dashboard_update)
    
    return {"status": "received", "timestamp": datetime.now().isoformat()}

async def broadcast_dashboard_update():
    """Broadcast complete dashboard update"""
    try:
        dashboard_data = await get_dashboard_data()
        await manager.broadcast_json({
            "type": "dashboard_update",
            "data": dashboard_data,
            "timestamp": datetime.now().isoformat()
        })
        logger.debug("Dashboard update broadcasted")
    except Exception as e:
        logger.error(f"Error broadcasting dashboard update: {e}")

# Enhanced endpoints
@app.get("/posts", response_model=List[Post])
async def get_posts(
    limit: int = Query(100, ge=1, le=1000),
    disaster_type: Optional[str] = None,
    location: Optional[str] = None,
    hours_back: int = Query(24, ge=1, le=168)
):
    """Get posts with filtering options"""
    try:
        conn = get_db_connection()
        
        query = """
            SELECT p.*, i.disaster_type 
            FROM posts p
            LEFT JOIN insights i ON p.id = i.post_id
            WHERE p.timestamp >= ?
        """
        params = [(datetime.now() - timedelta(hours=hours_back)).strftime('%Y-%m-%d %H:%M:%S')]
        
        if disaster_type:
            query += " AND i.disaster_type = ?"
            params.append(disaster_type)
        
        if location:
            query += " AND p.location LIKE ?"
            params.append(f"%{location}%")
        
        query += " ORDER BY p.timestamp DESC LIMIT ?"
        params.append(limit)
        
        cursor = conn.execute(query, params)
        posts = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return posts
    except Exception as e:
        logger.error(f"Error fetching posts: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/insights", response_model=List[Insight])
async def get_insights(
    limit: int = Query(100, ge=1, le=1000),
    disaster_type: Optional[str] = None,
    urgency_level: Optional[str] = None,
    min_confidence: float = Query(0.0, ge=0.0, le=1.0),
    hours_back: int = Query(24, ge=1, le=168)
):
    """Get insights with filtering"""
    try:
        conn = get_db_connection()
        
        query = """
            SELECT * FROM insights 
            WHERE confidence_score >= ? 
            AND date_time >= ?
        """
        params = [
            min_confidence,
            (datetime.now() - timedelta(hours=hours_back)).strftime('%Y-%m-%d %H:%M:%S')
        ]
        
        if disaster_type:
            query += " AND disaster_type = ?"
            params.append(disaster_type)
        
        if urgency_level:
            query += " AND urgency_level = ?"
            params.append(urgency_level)
        
        query += " ORDER BY date_time DESC LIMIT ?"
        params.append(limit)
        
        cursor = conn.execute(query, params)
        insights = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return insights
    except Exception as e:
        logger.error(f"Error fetching insights: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/live-stats")
async def get_live_stats():
    """Get latest live statistics"""
    try:
        conn = get_db_connection()
        cursor = conn.execute("""
            SELECT * FROM live_stats 
            ORDER BY timestamp DESC LIMIT 1
        """)
        stats = cursor.fetchone()
        conn.close()
        
        if not stats:
            # Return empty stats if none exist
            return {
                "timestamp": datetime.now().isoformat(),
                "total_incidents": 0,
                "urgent_incidents": 0,
                "avg_sentiment": 0.0,
                "top_disaster_type": "None",
                "top_location": "Unknown",
                "hourly_count": 0
            }
        
        return dict(stats)
    except Exception as e:
        logger.error(f"Error fetching live stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/dashboard-data")
async def get_dashboard_data():
    """Get comprehensive dashboard data including advanced analytics"""
    try:
        conn = get_db_connection()
        
        # Get current stats
        cursor = conn.execute("SELECT * FROM live_stats ORDER BY timestamp DESC LIMIT 1")
        current_stats = cursor.fetchone()
        
        # Get recent insights (last 24 hours)
        twenty_four_hours_ago = (datetime.now() - timedelta(hours=24)).strftime('%Y-%m-%d %H:%M:%S')
        cursor = conn.execute("""
            SELECT * FROM insights 
            WHERE date_time >= ? 
            ORDER BY date_time DESC LIMIT 50
        """, (twenty_four_hours_ago,))
        recent_insights = [dict(row) for row in cursor.fetchall()]
        
        # Disaster type trends (last 7 days)
        seven_days_ago = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S')
        cursor = conn.execute("""
            SELECT disaster_type, COUNT(*) as count, AVG(severity_score) as avg_severity
            FROM insights 
            WHERE date_time >= ? AND disaster_type IS NOT NULL
            GROUP BY disaster_type 
            ORDER BY count DESC LIMIT 15
        """, (seven_days_ago,))
        disaster_trends = {row['disaster_type']: {'count': row['count'], 'avg_severity': round(row['avg_severity'], 1)} 
                          for row in cursor.fetchall()}
        
        # Location data (last 24 hours)
        cursor = conn.execute("""
            SELECT location, COUNT(*) as incident_count, AVG(severity_score) as avg_severity
            FROM insights 
            WHERE date_time >= ? AND location IS NOT NULL
            GROUP BY location 
            ORDER BY incident_count DESC LIMIT 20
        """, (twenty_four_hours_ago,))
        location_data = {row['location']: {'count': row['incident_count'], 'avg_severity': round(row['avg_severity'], 1)} 
                        for row in cursor.fetchall()}
        
        # Sentiment timeline (last 24 hours, hourly)
        cursor = conn.execute("""
            SELECT 
                strftime('%Y-%m-%d %H:00:00', date_time) as hour,
                AVG(sentiment) as avg_sentiment,
                COUNT(*) as incident_count
            FROM insights 
            WHERE date_time >= ?
            GROUP BY strftime('%Y-%m-%d %H:00:00', date_time)
            ORDER BY hour
        """, (twenty_four_hours_ago,))
        sentiment_timeline = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        
        # Generate advanced analytics data
        logger.info("Generating advanced analytics data...")
        choropleth_data = await generate_choropleth_data()
        radar_data = await generate_radar_data()
        word_cloud_data = await generate_word_cloud_data()
        stream_data = await generate_stream_data()
        
        # If no current stats, create default
        if not current_stats:
            current_stats = {
                "timestamp": datetime.now().isoformat(),
                "total_incidents": len(recent_insights),
                "urgent_incidents": len([i for i in recent_insights if i.get('urgency_level') == 'Critical']),
                "avg_sentiment": sum(i.get('sentiment', 0) for i in recent_insights) / max(len(recent_insights), 1),
                "top_disaster_type": max(disaster_trends.keys()) if disaster_trends else "None",
                "top_location": max(location_data.keys()) if location_data else "Unknown",
                "hourly_count": len(recent_insights)
            }
        else:
            current_stats = dict(current_stats)
        
        dashboard_data = {
            "current_stats": current_stats,
            "recent_insights": recent_insights,
            "disaster_trends": disaster_trends,
            "location_data": location_data,
            "sentiment_timeline": sentiment_timeline,
            "advanced_analytics": {
                "choropleth_data": choropleth_data,
                "radar_data": radar_data,
                "word_cloud_data": word_cloud_data,
                "stream_data": stream_data
            },
            "last_updated": datetime.now().isoformat(),
            "system_status": {
                "database_connected": True,
                "total_insights": len(recent_insights),
                "websocket_connections": len(manager.active_connections),
                "advanced_analytics": {
                    "choropleth_points": len(choropleth_data),
                    "radar_series": len(radar_data),
                    "word_count": len(word_cloud_data),
                    "stream_series": len(stream_data)
                }
            }
        }
        
        logger.info(f"Dashboard data generated with {len(choropleth_data)} countries, {len(radar_data)} radar series, {len(word_cloud_data)} words, {len(stream_data)} stream series")
        return dashboard_data
        
    except Exception as e:
        logger.error(f"Error getting dashboard data: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/analytics/trends")
async def get_trends_analytics(days: int = Query(7, ge=1, le=30)):
    """Get trend analytics for specified period"""
    try:
        conn = get_db_connection()
        cutoff_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        
        # Daily trends
        cursor = conn.execute("""
            SELECT 
                DATE(date_time) as date,
                disaster_type,
                COUNT(*) as count,
                AVG(severity_score) as avg_severity,
                AVG(sentiment) as avg_sentiment
            FROM insights 
            WHERE date_time >= ?
            GROUP BY DATE(date_time), disaster_type
            ORDER BY date, disaster_type
        """, (cutoff_date,))
        
        trends = []
        for row in cursor.fetchall():
            trends.append(dict(row))
        
        conn.close()
        return {"trends": trends, "period_days": days}
    except Exception as e:
        logger.error(f"Error getting trends: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/analytics/hotspots")
async def get_hotspots(limit: int = Query(10, ge=1, le=50)):
    """Get disaster hotspots"""
    try:
        conn = get_db_connection()
        
        cursor = conn.execute("""
            SELECT 
                location,
                COUNT(*) as total_incidents,
                AVG(severity_score) as avg_severity,
                AVG(sentiment) as avg_sentiment,
                MAX(date_time) as last_incident
            FROM insights 
            WHERE location IS NOT NULL 
            AND date_time >= datetime('now', '-7 days')
            GROUP BY location 
            ORDER BY total_incidents DESC, avg_severity DESC
            LIMIT ?
        """, (limit,))
        
        hotspots = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return {"hotspots": hotspots}
    except Exception as e:
        logger.error(f"Error getting hotspots: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/analytics/severity-distribution")
async def get_severity_distribution():
    """Get severity score distribution"""
    try:
        conn = get_db_connection()
        
        cursor = conn.execute("""
            SELECT 
                CASE 
                    WHEN severity_score >= 9 THEN 'Critical (9-10)'
                    WHEN severity_score >= 7 THEN 'High (7-8)'
                    WHEN severity_score >= 5 THEN 'Medium (5-6)'
                    WHEN severity_score >= 3 THEN 'Low (3-4)'
                    ELSE 'Minimal (1-2)'
                END as severity_range,
                COUNT(*) as count
            FROM insights 
            WHERE date_time >= datetime('now', '-7 days')
            GROUP BY severity_range
            ORDER BY MIN(severity_score) DESC
        """)
        
        distribution = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return {"severity_distribution": distribution}
    except Exception as e:
        logger.error(f"Error getting severity distribution: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# New endpoints for advanced analytics
@app.get("/analytics/choropleth")
async def get_choropleth_data():
    """Get choropleth map data"""
    try:
        data = await generate_choropleth_data()
        return {"choropleth_data": data}
    except Exception as e:
        logger.error(f"Error getting choropleth data: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/analytics/radar")
async def get_radar_data():
    """Get radar chart data"""
    try:
        data = await generate_radar_data()
        return {"radar_data": data}
    except Exception as e:
        logger.error(f"Error getting radar data: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/analytics/wordcloud")
async def get_word_cloud_data():
    """Get word cloud data"""
    try:
        data = await generate_word_cloud_data()
        return {"word_cloud_data": data}
    except Exception as e:
        logger.error(f"Error getting word cloud data: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/analytics/stream")
async def get_stream_data():
    """Get stream graph data"""
    try:
        data = await generate_stream_data()
        return {"stream_data": data}
    except Exception as e:
        logger.error(f"Error getting stream data: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/system-status")
async def system_status():
    """Get system health and status"""
    try:
        conn = get_db_connection()
        
        # Check database health
        cursor = conn.execute("SELECT COUNT(*) as post_count FROM posts")
        post_count = cursor.fetchone()['post_count']
        
        cursor = conn.execute("SELECT COUNT(*) as insight_count FROM insights")
        insight_count = cursor.fetchone()['insight_count']
        
        # Check recent activity
        one_hour_ago = (datetime.now() - timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S')
        cursor = conn.execute("SELECT COUNT(*) as recent_insights FROM insights WHERE date_time >= ?", (one_hour_ago,))
        recent_activity = cursor.fetchone()['recent_insights']
        
        conn.close()
        
        return {
            "system_healthy": True,
            "database_posts": post_count,
            "database_insights": insight_count,
            "recent_activity": recent_activity,
            "websocket_connections": len(manager.active_connections),
            "last_check": datetime.now().isoformat(),
            "advanced_analytics_enabled": True
        }
    except Exception as e:
        logger.error(f"System status check failed: {e}")
        return {
            "system_healthy": False,
            "error": str(e),
            "last_check": datetime.now().isoformat(),
            "advanced_analytics_enabled": False
        }

@app.delete("/cleanup")
async def manual_cleanup():
    """Manually trigger database cleanup"""
    try:
        conn = get_db_connection()
        cutoff_date = (datetime.now() - timedelta(days=50)).strftime('%Y-%m-%d %H:%M:%S')
        
        # Count records to be deleted
        cursor = conn.execute("SELECT COUNT(*) as count FROM posts WHERE timestamp < ?", (cutoff_date,))
        old_posts = cursor.fetchone()['count']
        
        # Delete old records
        conn.execute("DELETE FROM insights WHERE post_id IN (SELECT id FROM posts WHERE timestamp < ?)", (cutoff_date,))
        conn.execute("DELETE FROM posts WHERE timestamp < ?", (cutoff_date,))
        conn.execute("DELETE FROM live_stats WHERE timestamp < ?", (cutoff_date,))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Cleanup completed: removed {old_posts} old records")
        return {"message": f"Cleaned {old_posts} old records", "cutoff_date": cutoff_date}
    
    except Exception as e:
        logger.error(f"Error in manual cleanup: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Background task to send periodic updates
async def periodic_dashboard_broadcast():
    """Send dashboard updates every 30 seconds"""
    while True:
        try:
            if manager.active_connections:
                await broadcast_dashboard_update()
            await asyncio.sleep(30)  # Update every 30 seconds
        except Exception as e:
            logger.error(f"Error in periodic broadcast: {e}")
            await asyncio.sleep(60)  # Wait longer if error occurs

@app.on_event("startup")
async def startup_event():
    """Start background tasks"""
    logger.info("Starting API server background tasks...")
    logger.info("Advanced analytics features enabled")
    asyncio.create_task(periodic_dashboard_broadcast())

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        conn = get_db_connection()
        cursor = conn.execute("SELECT COUNT(*) as count FROM posts")
        post_count = cursor.fetchone()['count']
        conn.close()
        
        return {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "database_posts": post_count,
            "active_websockets": len(manager.active_connections),
            "version": "2.1.0",
            "features": {
                "advanced_analytics": True,
                "choropleth_map": True,
                "radar_chart": True,
                "word_cloud": True,
                "stream_graph": True
            }
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail=f"Health check failed: {e}")

if __name__ == "__main__":
    logger.info("Starting Global Disaster Management API Server with Advanced Analytics...")
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=8000, 
        reload=False,
        log_level="info",
        access_log=True
    )