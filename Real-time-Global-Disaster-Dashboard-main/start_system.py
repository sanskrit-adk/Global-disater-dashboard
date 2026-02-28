#!/usr/bin/env python3
"""
Complete system launcher for Global Disaster Management Dashboard
This script will start all components and monitor their health
"""

import subprocess
import time
import os
import sys
import signal
import threading
import sqlite3
from datetime import datetime
import requests

class SystemLauncher:
    def __init__(self):
        self.processes = []
        self.running = True
        
    def check_dependencies(self):
        """Check if all required components are available"""
        print("🔍 Checking system dependencies...")
        
        # Check if database exists
        if not os.path.exists("disaster_data.db"):
            print("❌ Database not found. Creating...")
            self.init_database()
        
        # Check required files
        required_files = ["fetch_data.py", "main.py", "index.html"]
        for file in required_files:
            if not os.path.exists(file):
                print(f"❌ Required file missing: {file}")
                return False
        
        # Check Python packages
        try:
            import praw, fastapi, spacy, textblob
            print("✅ Python dependencies OK")
        except ImportError as e:
            print(f"❌ Missing Python package: {e}")
            print("Run: pip install fastapi uvicorn praw spacy textblob httpx schedule")
            return False
        
        # Check spaCy model
        try:
            import spacy
            nlp = spacy.load("en_core_web_sm")
            print("✅ spaCy model OK")
        except OSError:
            print("❌ spaCy model missing. Run: python -m spacy download en_core_web_sm")
            return False
        
        return True
    
    def init_database(self):
        """Initialize database if it doesn't exist"""
        try:
            conn = sqlite3.connect("disaster_data.db")
            cursor = conn.cursor()
            
            # Create tables (from your schema)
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
            
            conn.commit()
            conn.close()
            print("✅ Database initialized")
            
        except Exception as e:
            print(f"❌ Database initialization failed: {e}")
            return False
        
        return True
    
    def start_api_server(self):
        """Start the FastAPI server"""
        print("🚀 Starting API server...")
        try:
            process = subprocess.Popen(
                [sys.executable, "main.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True
            )
            self.processes.append(("API Server", process))
            
            # Wait a moment for server to start
            time.sleep(3)
            
            # Check if server is responding
            try:
                response = requests.get("http://127.0.0.1:8000/health", timeout=5)
                if response.status_code == 200:
                    print("✅ API server started successfully")
                    return True
            except:
                pass
            
            print("⚠️ API server started but health check failed")
            return True
            
        except Exception as e:
            print(f"❌ Failed to start API server: {e}")
            return False
    
    def start_data_collector(self):
        """Start the data collection process"""
        print("📡 Starting data collection...")
        try:
            process = subprocess.Popen(
                [sys.executable, "fetch_data.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True
            )
            self.processes.append(("Data Collector", process))
            print("✅ Data collector started")
            return True
            
        except Exception as e:
            print(f"❌ Failed to start data collector: {e}")
            return False
    
    def start_web_server(self):
        """Start simple web server for dashboard"""
        print("Starting web server for dashboard...")
        try:
            process = subprocess.Popen(
                [sys.executable, "-m", "http.server", "9000"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True
            )
            self.processes.append(("Web Server", process))
            time.sleep(2)
            print("Dashboard server started on http://localhost:9000")
            return True
            
        except Exception as e:
            print(f"Failed to start web server: {e}")
            return False
    
    def monitor_processes(self):
        """Monitor all processes and restart if they crash"""
        print("Starting process monitor...")
        while self.running:
            for name, process in self.processes:
                if process.poll() is not None:  # Process has terminated
                    print(f"WARNING: {name} has stopped. Exit code: {process.returncode}")
                    # You could add restart logic here
            
            time.sleep(10)  # Check every 10 seconds
    
    def check_system_health(self):
        """Check system health and data flow"""
        print("\nRunning system health check...")
        
        # Check API server
        try:
            response = requests.get("http://127.0.0.1:8000/health", timeout=5)
            if response.status_code == 200:
                data = response.json()
                print(f"API Server: Healthy (Posts: {data.get('database_posts', 0)})")
            else:
                print("API Server: Unhealthy")
        except:
            print("API Server: Not responding")
        
        # Check database
        try:
            conn = sqlite3.connect("disaster_data.db")
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) FROM posts")
            post_count = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM insights")
            insight_count = cursor.fetchone()[0]
            
            # Check recent data
            one_hour_ago = (datetime.now() - timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S')
            cursor.execute("SELECT COUNT(*) FROM insights WHERE date_time >= ?", (one_hour_ago,))
            recent_insights = cursor.fetchone()[0]
            
            conn.close()
            
            print(f"Database: {post_count} posts, {insight_count} insights")
            print(f"Recent Activity: {recent_insights} insights in last hour")
            
            if recent_insights == 0 and insight_count == 0:
                print("WARNING: No disaster data found. This could indicate:")
                print("  1. Data collector is not finding disaster-related posts")
                print("  2. Reddit API issues")
                print("  3. Keywords too restrictive")
                
        except Exception as e:
            print(f"Database check failed: {e}")
        
        # Check dashboard
        try:
            response = requests.get("http://localhost:9000", timeout=5)
            if response.status_code == 200:
                print("Dashboard: Accessible at http://localhost:9000")
            else:
                print("Dashboard: Error loading")
        except:
            print("Dashboard: Not accessible")
    
    def signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        print("\nReceived shutdown signal. Stopping all processes...")
        self.running = False
        
        for name, process in self.processes:
            print(f"Stopping {name}...")
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        
        print("All processes stopped. Goodbye!")
        sys.exit(0)
    
    def run(self):
        """Main execution function"""
        print("="*60)
        print("Global Disaster Management System Launcher")
        print("="*60)
        
        # Set up signal handlers
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
        # Check dependencies
        if not self.check_dependencies():
            print("Dependency check failed. Please fix the issues above.")
            sys.exit(1)
        
        print("\nStarting system components...")
        
        # Start API server first
        if not self.start_api_server():
            print("Failed to start API server. Cannot continue.")
            sys.exit(1)
        
        # Start data collector
        if not self.start_data_collector():
            print("Warning: Data collector failed to start")
        
        # Start web server
        if not self.start_web_server():
            print("Warning: Web server failed to start")
        
        # Start monitoring thread
        monitor_thread = threading.Thread(target=self.monitor_processes, daemon=True)
        monitor_thread.start()
        
        print("\n" + "="*60)
        print("SYSTEM STARTUP COMPLETE!")
        print("="*60)
        print("\nAccess points:")
        print("  Dashboard:    http://localhost:9000")
        print("  API Docs:     http://localhost:8000/docs")
        print("  API Health:   http://localhost:8000/health")
        print("\nWait 2-5 minutes for data to start appearing...")
        print("Press Ctrl+C to stop all services")
        print("="*60)
        
        # Run health check after startup
        time.sleep(5)
        self.check_system_health()
        
        # Keep main thread alive
        try:
            while self.running:
                time.sleep(60)  # Run health check every minute
                if self.running:
                    self.check_system_health()
        except KeyboardInterrupt:
            self.signal_handler(signal.SIGINT, None)

def main():
    launcher = SystemLauncher()
    launcher.run()

if __name__ == "__main__":
    # Add required import for datetime
    from datetime import datetime, timedelta
    main()