#!/usr/bin/env python3
"""
Complete setup script for Global Disaster Management Dashboard
This script installs dependencies and sets up the entire system
"""

import subprocess
import sys
import os
import sqlite3
from datetime import datetime

def run_command(command, description=""):
    """Run a shell command and handle errors"""
    print(f"\n{'='*50}")
    print(f"Running: {description or command}")
    print(f"{'='*50}")
    
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error running command: {command}")
        print(f"Error: {e.stderr}")
        return False

def check_python_version():
    """Check if Python version is compatible"""
    if sys.version_info < (3, 7):
        print("Error: Python 3.7 or higher is required")
        sys.exit(1)
    print(f"✓ Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro} detected")

def install_requirements():
    """Install all required Python packages"""
    requirements = [
        "fastapi>=0.104.0",
        "uvicorn[standard]>=0.24.0",
        "praw>=7.7.0",
        "spacy>=3.7.0",
        "textblob>=0.17.1",
        "httpx>=0.25.0",
        "schedule>=1.2.0",
        "pydantic>=2.0.0",
        "python-multipart>=0.0.6",
        "websockets>=11.0"
    ]
    
    print("Installing Python dependencies...")
    for req in requirements:
        if not run_command(f"pip install {req}", f"Installing {req}"):
            print(f"Failed to install {req}")
            return False
    
    # Download spaCy model
    if not run_command("python -m spacy download en_core_web_sm", "Downloading spaCy English model"):
        print("Failed to download spaCy model")
        return False
    
    # Download NLTK data for TextBlob
    if not run_command("python -c \"import textblob; textblob.download_corpora()\"", "Downloading TextBlob corpora"):
        print("Note: TextBlob corpora download failed, but this is not critical")
    
    return True

def setup_database():
    """Initialize the database with proper schema"""
    print("Setting up database...")
    
    try:
        conn = sqlite3.connect("disaster_data.db")
        cursor = conn.cursor()
        
        # Create tables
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
        
        # Create indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON posts(timestamp)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_disaster_type ON insights(disaster_type)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_location ON insights(location)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_urgency ON insights(urgency_level)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_severity ON insights(severity_score)")
        
        # Enable WAL mode
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA cache_size=10000")
        
        conn.commit()
        print("✓ Database initialized successfully")
        return True
        
    except Exception as e:
        print(f"Error setting up database: {e}")
        return False
    finally:
        conn.close()

def create_project_files():
    """Create necessary project files and directories"""
    
    # Create requirements.txt
    requirements_content = """fastapi>=0.104.0
uvicorn[standard]>=0.24.0
praw>=7.7.0
spacy>=3.7.0
textblob>=0.17.1
httpx>=0.25.0
schedule>=1.2.0
pydantic>=2.0.0
python-multipart>=0.0.6
websockets>=11.0
"""
    
    with open("requirements.txt", "w") as f:
        f.write(requirements_content)
    print("✓ Created requirements.txt")
    
    # Create README.md
    readme_content = """# Global Disaster Management Dashboard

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
"""
    
    with open("README.md", "w") as f:
        f.write(readme_content)
    print("✓ Created README.md")
    
    # Create .gitignore
    gitignore_content = """# Database
*.db
*.db-journal
*.db-wal
*.db-shm

# Logs
*.log

# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Environment
.env
.venv
env/
venv/
ENV/

# IDE
.vscode/
.idea/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db
"""
    
    with open(".gitignore", "w") as f:
        f.write(gitignore_content)
    print("✓ Created .gitignore")

def create_start_scripts():
    """Create convenience scripts to start the system"""
    
    # Windows batch file
    batch_content = """@echo off
echo Starting Global Disaster Management Dashboard...
echo.

echo Starting API server...
start "API Server" cmd /k "python main.py"

echo Waiting for API server to start...
timeout /t 5 /nobreak > nul

echo Starting data collection...
start "Data Collection" cmd /k "python fetch_data.py"

echo Starting web server...
start "Web Server" cmd /k "python -m http.server 9000"

echo.
echo All services started!
echo Dashboard available at: http://localhost:9000
echo Press any key to exit...
pause > nul
"""
    
    with open("start_system.bat", "w") as f:
        f.write(batch_content)
    print("✓ Created start_system.bat (Windows)")
    
    # Unix shell script
    shell_content = """#!/bin/bash

echo "Starting Global Disaster Management Dashboard..."
echo

# Function to check if port is in use
check_port() {
    if lsof -Pi :$1 -sTCP:LISTEN -t >/dev/null ; then
        echo "Port $1 is already in use!"
        return 1
    fi
    return 0
}

# Check ports
check_port 8000 || exit 1
check_port 9000 || exit 1

echo "Starting API server..."
python main.py &
API_PID=$!

echo "Waiting for API server to start..."
sleep 5

echo "Starting data collection..."
python fetch_data.py &
DATA_PID=$!

echo "Starting web server..."
python -m http.server 9000 &
WEB_PID=$!

echo
echo "All services started!"
echo "Dashboard available at: http://localhost:9000"
echo "API documentation at: http://localhost:8000/docs"
echo
echo "Press Ctrl+C to stop all services"

# Trap Ctrl+C and stop all processes
trap 'echo "Stopping all services..."; kill $API_PID $DATA_PID $WEB_PID 2>/dev/null; exit 0' INT

# Wait for processes
wait $API_PID $DATA_PID $WEB_PID
"""
    
    with open("start_system.sh", "w") as f:
        f.write(shell_content)
    
    # Make shell script executable
    os.chmod("start_system.sh", 0o755)
    print("✓ Created start_system.sh (Unix/Linux/Mac)")

def create_config_template():
    """Create configuration template"""
    config_content = """# Reddit API Configuration Template
# Copy this file to config.py and fill in your credentials

REDDIT_CONFIG = {
    "client_id": "YOUR_REDDIT_CLIENT_ID_HERE",
    "client_secret": "YOUR_REDDIT_CLIENT_SECRET_HERE", 
    "user_agent": "DisasterMonitor2025 by u/YOUR_USERNAME_HERE"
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
"""
    
    with open("config_template.py", "w") as f:
        f.write(config_content)
    print("✓ Created config_template.py")

def run_system_test():
    """Run basic system tests"""
    print("\nRunning system tests...")
    
    # Test database connection
    try:
        conn = sqlite3.connect("disaster_data.db")
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        expected_tables = ['posts', 'insights', 'live_stats']
        
        for table_name in expected_tables:
            if not any(table_name in table for table in tables):
                print(f"✗ Missing table: {table_name}")
                return False
        
        print("✓ Database tables verified")
        conn.close()
        
    except Exception as e:
        print(f"✗ Database test failed: {e}")
        return False
    
    # Test imports
    test_imports = [
        "fastapi", "uvicorn", "praw", "spacy", 
        "textblob", "httpx", "schedule"
    ]
    
    for module in test_imports:
        try:
            __import__(module)
            print(f"✓ {module} import successful")
        except ImportError as e:
            print(f"✗ {module} import failed: {e}")
            return False
    
    # Test spaCy model
    try:
        import spacy
        nlp = spacy.load("en_core_web_sm")
        print("✓ spaCy model loaded successfully")
    except Exception as e:
        print(f"✗ spaCy model test failed: {e}")
        return False
    
    print("\n✓ All system tests passed!")
    return True

def main():
    """Main setup function"""
    print("🌍 Global Disaster Management Dashboard Setup")
    print("=" * 50)
    
    # Check Python version
    check_python_version()
    
    # Install requirements
    if not install_requirements():
        print("❌ Failed to install requirements")
        sys.exit(1)
    
    # Setup database
    if not setup_database():
        print("❌ Failed to setup database")
        sys.exit(1)
    
    # Create project files
    create_project_files()
    create_start_scripts()
    create_config_template()
    
    # Run tests
    if not run_system_test():
        print("❌ System tests failed")
        sys.exit(1)
    
    print("\n" + "="*50)
    print("🎉 SETUP COMPLETE!")
    print("="*50)
    print("\nNext steps:")
    print("1. Update Reddit API credentials in fetch_data.py or config_template.py")
    print("2. Run the system:")
    print("   Windows: start_system.bat")
    print("   Unix/Linux/Mac: ./start_system.sh")
    print("3. Open http://localhost:9000 for the dashboard")
    print("4. API docs available at http://localhost:8000/docs")
    print("\nSystem Features:")
    print("• Real-time disaster monitoring")
    print("• WebSocket live updates")
    print("• Automatic data cleanup (50 days)")
    print("• Advanced NLP processing")
    print("• Interactive dashboard")
    print("• Critical alert notifications")

if __name__ == "__main__":
    main()