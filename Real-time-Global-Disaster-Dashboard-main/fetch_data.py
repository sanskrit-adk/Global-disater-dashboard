import sqlite3
import praw
import spacy
from textblob import TextBlob
from datetime import datetime, timedelta
import os
import httpx
import asyncio
import logging
import threading
import time
import json
from collections import Counter
import schedule
from typing import Optional, Dict, Any
import random

# Enhanced logging setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('disaster_monitor.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ImprovedDisasterMonitor:
    def __init__(self):
        # Initialize Reddit client
        self.reddit = praw.Reddit(
            client_id='VHX9LpJ314x4BflYHHVBwQ',
            client_secret='gcmZtzix7fjB7f2Cv8G-hLjfVHS8MQ',
            user_agent='DisasterMonitor2025 by u/Popular-Sense8148'
        )
        
        # Test Reddit connection
        try:
            self.reddit.user.me()
            logger.info("✅ Reddit authentication successful")
        except Exception as e:
            logger.error(f"❌ Reddit authentication failed: {e}")
            # Continue anyway, might work for read-only access
        
        # Load spaCy model
        try:
            self.nlp = spacy.load("en_core_web_sm")
            logger.info("✅ spaCy model loaded")
        except OSError:
            logger.error("spaCy model not found. Install with: python -m spacy download en_core_web_sm")
            raise
        
        # Database setup
        self.db_path = "disaster_data.db"
        self.api_url = "http://127.0.0.1:8000"
        
        # MASSIVELY EXPANDED disaster keywords - much more inclusive
        self.disaster_keywords = {
            # Natural Disasters - Severe
            "earthquake": {"type": "Earthquake", "severity": 9},
            "tsunami": {"type": "Tsunami", "severity": 10},
            "volcano": {"type": "Volcanic Eruption", "severity": 8},
            "volcanic eruption": {"type": "Volcanic Eruption", "severity": 9},
            "hurricane": {"type": "Hurricane", "severity": 9},
            "typhoon": {"type": "Typhoon", "severity": 9},
            "cyclone": {"type": "Cyclone", "severity": 8},
            "tornado": {"type": "Tornado", "severity": 7},
            "twister": {"type": "Tornado", "severity": 7},
            
            # Weather Disasters
            "flood": {"type": "Flood", "severity": 6},
            "flooding": {"type": "Flood", "severity": 6},
            "flash flood": {"type": "Flash Flood", "severity": 7},
            "storm surge": {"type": "Storm Surge", "severity": 8},
            "wildfire": {"type": "Wildfire", "severity": 7},
            "forest fire": {"type": "Wildfire", "severity": 7},
            "brush fire": {"type": "Wildfire", "severity": 6},
            "bushfire": {"type": "Wildfire", "severity": 7},
            "landslide": {"type": "Landslide", "severity": 6},
            "mudslide": {"type": "Landslide", "severity": 6},
            "avalanche": {"type": "Avalanche", "severity": 7},
            "blizzard": {"type": "Blizzard", "severity": 5},
            "snowstorm": {"type": "Blizzard", "severity": 4},
            "ice storm": {"type": "Ice Storm", "severity": 5},
            "heatwave": {"type": "Heatwave", "severity": 4},
            "heat wave": {"type": "Heatwave", "severity": 4},
            "extreme heat": {"type": "Heatwave", "severity": 5},
            "drought": {"type": "Drought", "severity": 4},
            "severe drought": {"type": "Drought", "severity": 6},
            "storm": {"type": "Storm", "severity": 5},
            "severe weather": {"type": "Severe Weather", "severity": 5},
            "thunderstorm": {"type": "Thunderstorm", "severity": 4},
            "hailstorm": {"type": "Hailstorm", "severity": 4},
            
            # Man-made Disasters - Industrial
            "explosion": {"type": "Industrial Accident", "severity": 8},
            "industrial accident": {"type": "Industrial Accident", "severity": 7},
            "chemical explosion": {"type": "Chemical Accident", "severity": 9},
            "gas explosion": {"type": "Gas Explosion", "severity": 8},
            "factory explosion": {"type": "Industrial Accident", "severity": 8},
            "plant explosion": {"type": "Industrial Accident", "severity": 8},
            "refinery fire": {"type": "Industrial Fire", "severity": 7},
            "chemical spill": {"type": "Chemical Accident", "severity": 7},
            "toxic spill": {"type": "Chemical Accident", "severity": 7},
            "hazmat spill": {"type": "Chemical Accident", "severity": 7},
            "chemical leak": {"type": "Chemical Accident", "severity": 6},
            "gas leak": {"type": "Gas Leak", "severity": 6},
            "nuclear": {"type": "Nuclear Accident", "severity": 10},
            "nuclear accident": {"type": "Nuclear Accident", "severity": 10},
            "radiation leak": {"type": "Nuclear Accident", "severity": 9},
            "meltdown": {"type": "Nuclear Accident", "severity": 10},
            
            # Environmental Disasters
            "oil spill": {"type": "Environmental Disaster", "severity": 5},
            "environmental disaster": {"type": "Environmental Disaster", "severity": 6},
            "toxic waste": {"type": "Environmental Disaster", "severity": 5},
            "contamination": {"type": "Environmental Contamination", "severity": 5},
            "pollution incident": {"type": "Environmental Disaster", "severity": 4},
            
            # Infrastructure Failures
            "building collapse": {"type": "Building Collapse", "severity": 8},
            "bridge collapse": {"type": "Infrastructure Failure", "severity": 7},
            "dam failure": {"type": "Dam Failure", "severity": 9},
            "dam breach": {"type": "Dam Failure", "severity": 9},
            "levee failure": {"type": "Levee Failure", "severity": 7},
            "power outage": {"type": "Power Outage", "severity": 3},
            "blackout": {"type": "Power Outage", "severity": 4},
            "infrastructure failure": {"type": "Infrastructure Failure", "severity": 5},
            
            # Transportation Disasters
            "plane crash": {"type": "Aviation Accident", "severity": 9},
            "air crash": {"type": "Aviation Accident", "severity": 9},
            "train derailment": {"type": "Train Accident", "severity": 6},
            "train crash": {"type": "Train Accident", "severity": 7},
            "ship accident": {"type": "Maritime Accident", "severity": 6},
            "maritime accident": {"type": "Maritime Accident", "severity": 6},
            "oil tanker": {"type": "Maritime Accident", "severity": 5},
            
            # Fire Disasters
            "fire": {"type": "Fire", "severity": 5},
            "house fire": {"type": "Structure Fire", "severity": 5},
            "building fire": {"type": "Structure Fire", "severity": 6},
            "apartment fire": {"type": "Structure Fire", "severity": 6},
            "warehouse fire": {"type": "Industrial Fire", "severity": 6},
            "massive fire": {"type": "Major Fire", "severity": 7},
            
            # Violence and Security
            "terrorism": {"type": "Terrorism", "severity": 9},
            "terrorist": {"type": "Terrorism", "severity": 9},
            "terrorist attack": {"type": "Terrorism", "severity": 10},
            "bombing": {"type": "Bombing", "severity": 9},
            "bomb": {"type": "Bombing", "severity": 8},
            "shooting": {"type": "Mass Violence", "severity": 8},
            "mass shooting": {"type": "Mass Violence", "severity": 9},
            "active shooter": {"type": "Mass Violence", "severity": 9},
            "attack": {"type": "Violence", "severity": 7},
            "hostage": {"type": "Hostage Situation", "severity": 7},
            "kidnapping": {"type": "Kidnapping", "severity": 6},
            
            # Health Disasters
            "pandemic": {"type": "Pandemic", "severity": 9},
            "epidemic": {"type": "Epidemic", "severity": 7},
            "outbreak": {"type": "Disease Outbreak", "severity": 6},
            "virus outbreak": {"type": "Disease Outbreak", "severity": 6},
            "disease outbreak": {"type": "Disease Outbreak", "severity": 6},
            "health crisis": {"type": "Health Emergency", "severity": 6},
            "contaminated water": {"type": "Water Contamination", "severity": 5},
            "food poisoning": {"type": "Food Contamination", "severity": 4},
            "toxic": {"type": "Toxic Exposure", "severity": 5},
            
            # Cyber Disasters
            "cyber attack": {"type": "Cyber Attack", "severity": 6},
            "cyberattack": {"type": "Cyber Attack", "severity": 6},
            "data breach": {"type": "Data Breach", "severity": 5},
            "ransomware": {"type": "Ransomware Attack", "severity": 6},
            "hack": {"type": "Cyber Attack", "severity": 5},
            "malware": {"type": "Malware Attack", "severity": 5},
            
            # General Emergency Terms
            "emergency": {"type": "Emergency", "severity": 5},
            "crisis": {"type": "Crisis", "severity": 6},
            "disaster": {"type": "Disaster", "severity": 7},
            "catastrophe": {"type": "Catastrophe", "severity": 8},
            "calamity": {"type": "Calamity", "severity": 7},
            "evacuation": {"type": "Emergency Evacuation", "severity": 6},
            "evacuate": {"type": "Emergency Evacuation", "severity": 6},
            "rescue": {"type": "Emergency Response", "severity": 5},
            "search and rescue": {"type": "Search and Rescue", "severity": 6},
            "casualties": {"type": "Mass Casualty Event", "severity": 7},
            "fatalities": {"type": "Mass Casualty Event", "severity": 8},
            "deaths": {"type": "Mass Casualty Event", "severity": 7},
            "injuries": {"type": "Mass Injury Event", "severity": 5},
            "wounded": {"type": "Mass Injury Event", "severity": 5},
            "damage": {"type": "Property Damage", "severity": 4},
            "destroyed": {"type": "Destruction", "severity": 6},
            "devastation": {"type": "Devastation", "severity": 7},
            "collapse": {"type": "Structural Collapse", "severity": 7},
            "urgent": {"type": "Urgent Situation", "severity": 5},
            "alert": {"type": "Alert", "severity": 4},
            "warning": {"type": "Warning", "severity": 4},
            "breaking": {"type": "Breaking News", "severity": 4},
            "developing": {"type": "Developing Situation", "severity": 4}
        }
        
        # MASSIVELY EXPANDED subreddits - including local, regional, and specialized
        self.subreddits = [
            # Major News
            "news", "worldnews", "breakingnews", "inthenews",
            
            # Disaster Specific
            "disasters", "naturaldisasters", "catastrophicfailure", 
            "emergencymanagement", "TropicalWeather", "Wildfire", 
            "earthquake", "FlashFlood", "Tornado", "Hurricane",
            
            # Environmental
            "environment", "climate", "climatechange", "weather",
            "environmentalthreats", "pollution",
            
            # Health
            "globalhealth", "medicine", "publichealth", "coronavirus",
            
            # Technology/Security
            "technology", "cybersecurity", "privacy", "security",
            "hacking", "NetSec",
            
            # Regional/Country Subreddits (Major English-speaking)
            "unitedstates", "usa", "California", "texas", "florida",
            "newyork", "chicago", "losangeles", "houston", "phoenix",
            "philadelphia", "sanantonio", "sandiego", "dallas",
            "canada", "toronto", "vancouver", "montreal",
            "unitedkingdom", "london", "scotland", "ireland",
            "australia", "sydney", "melbourne", "brisbane", "perth",
            "newzealand", "auckland", "wellington",
            "india", "mumbai", "delhi", "bangalore", "hyderabad",
            "europe", "germany", "france", "italy", "spain",
            "japan", "tokyo", "china", "southafrica", "brasil",
            
            # City-specific (disaster-prone areas)
            "LosAngeles", "bayarea", "Miami", "NewOrleans", "Houston",
            "Denver", "Seattle", "Portland", "Vegas", "Tampa",
            "Jacksonville", "Memphis", "Nashville", "Atlanta",
            "Detroit", "Cleveland", "Pittsburgh", "Boston",
            
            # International regions
            "asia", "europe", "africa", "southamerica", "middleeast",
            
            # Specialized Emergency/Crisis
            "firstresponders", "firefighting", "ems", "police",
            "military", "coastguard", "redcross",
            
            # Infrastructure/Urban
            "urbanplanning", "infrastructure", "transportation",
            "aviation", "trains", "maritime",
            
            # Science/Monitoring
            "science", "geology", "meteorology", "seismology",
            "volcanology", "climatescience",
            
            # General high-traffic that might have disaster news
            "politics", "worldpolitics", "todayilearned", "ask",
            "askreddit", "pics", "videos", "gifs", "nottheonion"
        ]
        
        # Add processing counters
        self.posts_checked = 0
        self.disasters_found = 0
        self.last_log_time = time.time()
        
        self.init_database()
        logger.info(f"Improved DisasterMonitor initialized successfully")
        logger.info(f"Monitoring {len(self.subreddits)} subreddits for {len(self.disaster_keywords)} disaster types")

    def init_database(self):
        """Initialize database with enhanced schema"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Posts table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS posts (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    text TEXT,
                    timestamp DATETIME NOT NULL,
                    location TEXT,
                    source_subreddit TEXT,
                    score INTEGER DEFAULT 0,
                    num_comments INTEGER DEFAULT 0,
                    created_utc INTEGER,
                    url TEXT
                )
            """)
            
            # Enhanced insights table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS insights (
                    post_id TEXT PRIMARY KEY,
                    disaster_type TEXT,
                    severity_score INTEGER,
                    sentiment REAL,
                    location TEXT,
                    date_time TEXT,
                    request_offer TEXT,
                    trending_keywords TEXT,
                    urgency_level TEXT,
                    confidence_score REAL DEFAULT 0.0,
                    affected_population TEXT,
                    damage_estimate TEXT,
                    FOREIGN KEY (post_id) REFERENCES posts(id)
                )
            """)
            
            # Real-time statistics table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS live_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    total_incidents INTEGER,
                    urgent_incidents INTEGER,
                    avg_sentiment REAL,
                    top_disaster_type TEXT,
                    top_location TEXT,
                    hourly_count INTEGER
                )
            """)
            
            # Performance indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON posts(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_disaster_type ON insights(disaster_type)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_location ON insights(location)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_urgency ON insights(urgency_level)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_severity ON insights(severity_score)")
            
            # Enable WAL mode for better concurrent access
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA cache_size=10000")
            
            conn.commit()
            logger.info("Database initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing database: {e}")
            raise
        finally:
            conn.close()

    def extract_locations(self, text: str) -> list:
        """Enhanced location extraction using spaCy NER"""
        doc = self.nlp(text)
        locations = []
        
        for ent in doc.ents:
            if ent.label_ in ["GPE", "LOC"]:  # Geopolitical entities and locations
                clean_location = ent.text.strip()
                if len(clean_location) > 1 and clean_location not in locations:
                    locations.append(clean_location)
        
        return locations

    def analyze_disaster_content(self, title: str, text: str) -> Dict[str, Any]:
        """Enhanced disaster analysis with better matching and confidence scoring"""
        content = f"{title} {text}".lower()
        
        # Find disaster type and severity
        disaster_info = None
        max_severity = 0
        confidence = 0.0
        matched_keywords = []
        
        # Score based on keyword matches
        for keyword, info in self.disaster_keywords.items():
            if keyword.lower() in content:
                matched_keywords.append(keyword)
                if info["severity"] > max_severity:
                    disaster_info = info
                    max_severity = info["severity"]
                confidence += 0.1  # Increase confidence for each keyword match
        
        # Additional context scoring
        emergency_words = ["breaking", "urgent", "alert", "warning", "emergency", "crisis"]
        severity_words = ["major", "massive", "severe", "catastrophic", "devastating", "critical"]
        location_words = ["city", "county", "state", "country", "region", "area"]
        
        for word_list, bonus in [(emergency_words, 0.2), (severity_words, 0.15), (location_words, 0.1)]:
            if any(word in content for word in word_list):
                confidence += bonus
        
        # If no specific disaster type found but has emergency indicators
        if not disaster_info:
            if any(term in content for term in emergency_words):
                disaster_info = {"type": "Emergency Alert", "severity": 3}
                confidence = max(confidence, 0.3)
            else:
                return {"disaster_type": None}  # Not disaster-related
        
        # Extract locations
        locations = self.extract_locations(f"{title} {text}")
        primary_location = locations[0] if locations else None
        
        # Sentiment analysis
        sentiment = TextBlob(f"{title} {text}").sentiment.polarity
        
        # Determine urgency based on multiple factors
        urgency_level = "Low"
        if disaster_info["severity"] >= 9 or "critical" in content or "catastrophic" in content:
            urgency_level = "Critical"
        elif disaster_info["severity"] >= 7 or any(word in content for word in ["severe", "major", "emergency"]):
            urgency_level = "High"
        elif disaster_info["severity"] >= 5 or sentiment < -0.5:
            urgency_level = "Medium"
        
        # Request/offer detection
        request_offer = None
        if any(phrase in content for phrase in ["need help", "seeking aid", "donations", "volunteer", "assistance needed"]):
            request_offer = "Request"
        elif any(phrase in content for phrase in ["offering help", "providing aid", "relief effort", "sending help"]):
            request_offer = "Offer"
        
        # Population impact estimation
        population_keywords = {
            "millions": "1M+", "million": "1M+",
            "thousands": "1K-10K", "thousand": "1K-10K",
            "hundreds": "100-1K", "hundred": "100-1K",
            "mass": "10K+", "massive": "50K+",
            "widespread": "50K+", "entire city": "100K+",
            "county": "10K+", "state": "1M+"
        }
        
        affected_population = None
        for keyword, estimate in population_keywords.items():
            if keyword in content:
                affected_population = estimate
                break
        
        return {
            "disaster_type": disaster_info["type"],
            "severity_score": max_severity,
            "sentiment": sentiment,
            "location": primary_location,
            "urgency_level": urgency_level,
            "confidence_score": min(confidence, 1.0),
            "request_offer": request_offer,
            "affected_population": affected_population,
            "all_locations": locations,
            "matched_keywords": matched_keywords
        }

    async def send_to_api(self, data: Dict[str, Any], endpoint: str):
        """Send data to API with enhanced retry logic"""
        async with httpx.AsyncClient(timeout=30.0) as client:
            for attempt in range(3):
                try:
                    response = await client.post(f"{self.api_url}/{endpoint}", json=data)
                    if response.status_code == 200:
                        logger.debug(f"Successfully sent data to {endpoint}")
                        return True
                except Exception as e:
                    if attempt == 2:  # Last attempt
                        logger.warning(f"Failed to send to API after 3 attempts: {e}")
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
        return False

    def process_post(self, post, conn, cursor):
        """Process individual Reddit post with comprehensive logging"""
        try:
            self.posts_checked += 1
            
            # Skip if already processed
            cursor.execute("SELECT id FROM posts WHERE id = ?", (post.id,))
            if cursor.fetchone():
                return False
            
            # Analyze content for disaster relevance
            post_text = getattr(post, 'selftext', '') or ''
            analysis = self.analyze_disaster_content(post.title, post_text)
            
            # Log progress every 50 posts
            if self.posts_checked % 50 == 0:
                current_time = time.time()
                time_elapsed = current_time - self.last_log_time
                rate = 50 / time_elapsed if time_elapsed > 0 else 0
                logger.info(f"📊 Progress: Checked {self.posts_checked} posts, found {self.disasters_found} disasters ({rate:.1f} posts/sec)")
                self.last_log_time = current_time
            
            # Only process if disaster-related
            if not analysis["disaster_type"]:
                return False
            
            self.disasters_found += 1
            
            # Log disaster found
            logger.info(f"🚨 DISASTER DETECTED #{self.disasters_found}")
            logger.info(f"  Type: {analysis['disaster_type']}")
            logger.info(f"  Title: {post.title[:80]}...")
            logger.info(f"  Subreddit: r/{post.subreddit.display_name}")
            logger.info(f"  Location: {analysis['location'] or 'Unknown'}")
            logger.info(f"  Severity: {analysis['severity_score']}/10")
            logger.info(f"  Confidence: {analysis['confidence_score']:.2f}")
            logger.info(f"  Keywords: {analysis.get('matched_keywords', [])}")
            
            timestamp = datetime.fromtimestamp(post.created_utc).strftime('%Y-%m-%d %H:%M:%S')
            
            # Insert post
            cursor.execute("""
                INSERT OR IGNORE INTO posts 
                (id, title, text, timestamp, location, source_subreddit, score, num_comments, created_utc, url)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                post.id, post.title, post_text, timestamp,
                analysis["location"], post.subreddit.display_name,
                post.score, post.num_comments, post.created_utc, post.url
            ))
            
            # Insert insight
            insight_data = {
                "post_id": post.id,
                "disaster_type": analysis["disaster_type"],
                "severity_score": analysis["severity_score"],
                "sentiment": analysis["sentiment"],
                "location": analysis["location"],
                "date_time": timestamp,
                "request_offer": analysis["request_offer"],
                "trending_keywords": ", ".join(analysis["all_locations"]),
                "urgency_level": analysis["urgency_level"],
                "confidence_score": analysis["confidence_score"],
                "affected_population": analysis["affected_population"]
            }
            
            cursor.execute("""
                INSERT OR REPLACE INTO insights 
                (post_id, disaster_type, severity_score, sentiment, location, date_time, 
                 request_offer, trending_keywords, urgency_level, confidence_score, affected_population)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, tuple(insight_data.values()))
            
            conn.commit()
            
            # Send to API asynchronously
            try:
                # Try to send to API if it's running
                asyncio.run(self.send_to_api(insight_data, "new_insight"))
            except Exception as api_error:
                logger.debug(f"API not available: {api_error}")
                # Continue processing even if API is down
            
            return True
            
        except Exception as e:
            logger.error(f"Error processing post {post.id}: {e}")
            return False

    def update_live_stats(self):
        """Update real-time statistics"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get current hour stats
            one_hour_ago = (datetime.now() - timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S')
            
            # Calculate statistics
            cursor.execute("SELECT COUNT(*) FROM insights WHERE date_time >= ?", (one_hour_ago,))
            total_incidents = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM insights WHERE urgency_level = 'Critical' AND date_time >= ?", (one_hour_ago,))
            urgent_incidents = cursor.fetchone()[0]
            
            cursor.execute("SELECT AVG(sentiment) FROM insights WHERE date_time >= ?", (one_hour_ago,))
            avg_sentiment = cursor.fetchone()[0] or 0.0
            
            cursor.execute("""
                SELECT disaster_type, COUNT(*) as count 
                FROM insights WHERE date_time >= ? 
                GROUP BY disaster_type ORDER BY count DESC LIMIT 1
            """, (one_hour_ago,))
            top_disaster = cursor.fetchone()
            top_disaster_type = top_disaster[0] if top_disaster else "None"
            
            cursor.execute("""
                SELECT location, COUNT(*) as count 
                FROM insights WHERE location IS NOT NULL AND date_time >= ? 
                GROUP BY location ORDER BY count DESC LIMIT 1
            """, (one_hour_ago,))
            top_location_data = cursor.fetchone()
            top_location = top_location_data[0] if top_location_data else "Unknown"
            
            # Insert stats
            cursor.execute("""
                INSERT INTO live_stats 
                (total_incidents, urgent_incidents, avg_sentiment, top_disaster_type, top_location, hourly_count)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (total_incidents, urgent_incidents, avg_sentiment, top_disaster_type, top_location, total_incidents))
            
            conn.commit()
            
            if total_incidents > 0:
                logger.info(f"📊 Stats Update: {total_incidents} incidents, {urgent_incidents} critical")
            
        except Exception as e:
            logger.error(f"Error updating live stats: {e}")
        finally:
            conn.close()

    def start_monitoring(self):
        """Start the monitoring process with enhanced reliability"""
        logger.info("🌍 Starting ENHANCED disaster monitoring system...")
        logger.info(f"📡 Monitoring {len(self.subreddits)} subreddits")
        logger.info(f"🔍 Searching for {len(self.disaster_keywords)} disaster keywords")
        logger.info("🎯 System will be more aggressive in finding disaster-related content")
        
        # Schedule stats updates every 5 minutes
        schedule.every(5).minutes.do(self.update_live_stats)
        
        # Start scheduler thread
        def run_scheduler():
            while True:
                schedule.run_pending()
                time.sleep(30)
        
        scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
        scheduler_thread.start()
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Create subreddit multireddit for better coverage
            subreddit_list = "+".join(self.subreddits[:100])  # Reddit has limits
            logger.info(f"🔄 Creating stream from: {len(self.subreddits)} subreddits")
            
            # Multiple monitoring strategies
            strategies = [
                ("new", "new posts"),
                ("hot", "hot posts"), 
                ("rising", "rising posts")
            ]
            
            strategy_index = 0
            posts_without_disaster = 0
            max_posts_without_disaster = 100  # Switch strategy if no disasters found
            
            while True:
                try:
                    # Switch strategy if not finding disasters
                    current_strategy, strategy_name = strategies[strategy_index]
                    
                    if posts_without_disaster >= max_posts_without_disaster:
                        strategy_index = (strategy_index + 1) % len(strategies)
                        current_strategy, strategy_name = strategies[strategy_index]
                        posts_without_disaster = 0
                        logger.info(f"🔄 Switching to {strategy_name} strategy")
                    
                    # Get subreddit stream
                    subreddit = self.reddit.subreddit(subreddit_list)
                    
                    if current_strategy == "new":
                        stream = subreddit.new(limit=None)
                    elif current_strategy == "hot":
                        stream = subreddit.hot(limit=None)
                    else:  # rising
                        stream = subreddit.rising(limit=None)
                    
                    logger.info(f"Starting {strategy_name} monitoring...")
                    
                    post_batch = 0
                    for post in stream:
                        try:
                            post_batch += 1
                            
                            # Process post
                            if self.process_post(post, conn, cursor):
                                posts_without_disaster = 0  # Reset counter
                            else:
                                posts_without_disaster += 1
                            
                            # Update stats periodically
                            if post_batch % 25 == 0:
                                self.update_live_stats()
                            
                            # Small delay to avoid overwhelming Reddit API
                            time.sleep(0.5)
                            
                            # Break after processing some posts to try different strategy
                            if post_batch >= 200:
                                break
                                
                        except KeyboardInterrupt:
                            logger.info("Monitoring stopped by user")
                            return
                        except Exception as e:
                            logger.error(f"Error processing post in stream: {e}")
                            time.sleep(2)
                            continue
                    
                    # Brief pause before switching strategies
                    time.sleep(5)
                    
                except praw.exceptions.RedditAPIException as e:
                    logger.error(f"Reddit API error: {e}")
                    logger.info("Waiting 60 seconds before retry...")
                    time.sleep(60)
                except Exception as e:
                    logger.error(f"Error in monitoring loop: {e}")
                    time.sleep(10)
                    
        except Exception as e:
            logger.error(f"Fatal error in monitoring: {e}")
        finally:
            conn.close()
            logger.info(f"Final stats: Checked {self.posts_checked} posts, found {self.disasters_found} disasters")

if __name__ == "__main__":
    monitor = ImprovedDisasterMonitor()
    try:
        monitor.start_monitoring()
    except KeyboardInterrupt:
        logger.info("Disaster monitoring stopped by user")
    except Exception as e:
        logger.error(f"Monitor crashed: {e}")