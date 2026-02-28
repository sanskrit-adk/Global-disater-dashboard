# Reddit API Configuration Template
# Copy this file to config.py and fill in your credentials

REDDIT_CONFIG = {
    "client_id": "VHX9LpJ314x4BflYHHVBwQ",
    "client_secret": "gcmZtzix7fjB7f2Cv8G-hLjfVHS8MQ",
    "user_agent": "DisasterMonitor2025 by u/Popular-Sense8148"
}

# API Configuration
API_CONFIG = {
    "host": "127.0.0.1",
    "port": 8000,
    "reload": False
}

# Dashboard Configuration  
DASHBOARD_CONFIG = {
    "update_interval": 30,  # seconds
    "max_notifications": 5,
    "auto_cleanup_days": 50
}

# Monitoring Configuration
MONITORING_CONFIG = {
    "subreddits": [
        "news", "worldnews", "disasters", "environment", 
        "naturaldisasters", "emergencymanagement", "climate", 
        "weather", "globalhealth", "conflict", "technology",
        "environmentalthreats", "breakingnews", "catastrophicfailure"
    ],
    "processing_delay": 2,  # seconds between posts
    "stats_update_interval": 5  # minutes
}
