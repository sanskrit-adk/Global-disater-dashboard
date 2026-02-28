#!/usr/bin/env python3
"""
Database debugging script to check if data is being stored
Run this to see what's in your database
"""

import sqlite3
from datetime import datetime, timedelta
import os

def check_database():
    """Check database contents and structure"""
    db_path = "disaster_data.db"
    
    if not os.path.exists(db_path):
        print("❌ Database file does not exist!")
        print("Run setup.py first to create the database")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print("🔍 DATABASE ANALYSIS")
        print("=" * 50)
        
        # Check tables exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [table[0] for table in cursor.fetchall()]
        print(f"Tables found: {tables}")
        
        if not tables:
            print("❌ No tables found in database")
            return False
        
        # Check posts table
        if 'posts' in tables:
            cursor.execute("SELECT COUNT(*) FROM posts")
            post_count = cursor.fetchone()[0]
            print(f"\n📝 POSTS TABLE: {post_count} records")
            
            if post_count > 0:
                cursor.execute("SELECT title, timestamp, source_subreddit FROM posts ORDER BY timestamp DESC LIMIT 5")
                recent_posts = cursor.fetchall()
                print("Recent posts:")
                for post in recent_posts:
                    print(f"  - {post[1]}: {post[0][:60]}... (r/{post[2]})")
            else:
                print("  No posts found - data collection may not be working")
        
        # Check insights table  
        if 'insights' in tables:
            cursor.execute("SELECT COUNT(*) FROM insights")
            insight_count = cursor.fetchone()[0]
            print(f"\n🧠 INSIGHTS TABLE: {insight_count} records")
            
            if insight_count > 0:
                cursor.execute("SELECT disaster_type, location, date_time, severity_score FROM insights ORDER BY date_time DESC LIMIT 5")
                recent_insights = cursor.fetchall()
                print("Recent insights:")
                for insight in recent_insights:
                    print(f"  - {insight[2]}: {insight[0]} in {insight[1]} (severity: {insight[3]})")
            else:
                print("  No insights found - NLP processing may not be working")
        
        # Check live_stats table
        if 'live_stats' in tables:
            cursor.execute("SELECT COUNT(*) FROM live_stats")
            stats_count = cursor.fetchone()[0]
            print(f"\n📊 LIVE STATS TABLE: {stats_count} records")
            
            if stats_count > 0:
                cursor.execute("SELECT timestamp, total_incidents, urgent_incidents FROM live_stats ORDER BY timestamp DESC LIMIT 3")
                recent_stats = cursor.fetchall()
                print("Recent stats:")
                for stat in recent_stats:
                    print(f"  - {stat[0]}: {stat[1]} total, {stat[2]} urgent")
        
        # Check data freshness
        print(f"\n⏰ DATA FRESHNESS CHECK")
        one_hour_ago = (datetime.now() - timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S')
        
        if 'posts' in tables:
            cursor.execute("SELECT COUNT(*) FROM posts WHERE timestamp > ?", (one_hour_ago,))
            recent_posts = cursor.fetchone()[0]
            print(f"Posts in last hour: {recent_posts}")
        
        if 'insights' in tables:
            cursor.execute("SELECT COUNT(*) FROM insights WHERE date_time > ?", (one_hour_ago,))
            recent_insights = cursor.fetchone()[0]
            print(f"Insights in last hour: {recent_insights}")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Error checking database: {e}")
        return False

def test_reddit_connection():
    """Test if Reddit API credentials work"""
    print(f"\n🔗 REDDIT CONNECTION TEST")
    print("=" * 30)
    
    try:
        import praw
        
        # Try to import credentials from fetch_data.py
        reddit = praw.Reddit(
            client_id='VHX9LpJ314x4BflYHHVBwQ',
            client_secret='gcmZtzix7fjB7f2Cv8G-hLjfVHS8MQ',
            user_agent='DisasterMonitor2025 by u/Popular-Sense8148'
        )
        
        # Test connection
        print("Testing Reddit API connection...")
        subreddit = reddit.subreddit('news')
        
        # Try to get one post
        for submission in subreddit.new(limit=1):
            print(f"✅ Successfully connected to Reddit")
            print(f"Test post: {submission.title[:60]}...")
            return True
            
    except Exception as e:
        print(f"❌ Reddit connection failed: {e}")
        print("\nPossible issues:")
        print("1. Invalid Reddit API credentials")
        print("2. Network connectivity issues")
        print("3. Reddit API rate limiting")
        print("\nTo fix:")
        print("1. Check your Reddit app credentials at https://www.reddit.com/prefs/apps")
        print("2. Update credentials in fetch_data.py")
        return False

def test_nlp_processing():
    """Test NLP components"""
    print(f"\n🧠 NLP PROCESSING TEST") 
    print("=" * 25)
    
    try:
        import spacy
        nlp = spacy.load("en_core_web_sm")
        print("✅ spaCy model loaded successfully")
        
        # Test text processing
        test_text = "Earthquake hits California causing major damage"
        doc = nlp(test_text)
        locations = [ent.text for ent in doc.ents if ent.label_ in ["GPE", "LOC"]]
        print(f"Test location extraction: {locations}")
        
        from textblob import TextBlob
        sentiment = TextBlob(test_text).sentiment.polarity
        print(f"Test sentiment analysis: {sentiment}")
        
        return True
        
    except Exception as e:
        print(f"❌ NLP test failed: {e}")
        print("\nTo fix:")
        print("1. pip install spacy")
        print("2. python -m spacy download en_core_web_sm")
        print("3. pip install textblob")
        return False

def check_processes():
    """Check if required processes are running"""
    print(f"\n⚙️  PROCESS CHECK")
    print("=" * 20)
    
    import psutil
    
    # Check for Python processes that might be our scripts
    python_processes = []
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            if proc.info['name'] and 'python' in proc.info['name'].lower():
                if proc.info['cmdline']:
                    cmdline = ' '.join(proc.info['cmdline'])
                    if 'fetch_data.py' in cmdline or 'main.py' in cmdline:
                        python_processes.append(f"PID {proc.info['pid']}: {cmdline}")
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    
    if python_processes:
        print("Running disaster monitoring processes:")
        for proc in python_processes:
            print(f"  - {proc}")
    else:
        print("❌ No disaster monitoring processes found")
        print("You need to start:")
        print("1. python main.py (API server)")
        print("2. python fetch_data.py (data collection)")
    
    return len(python_processes) > 0

def main():
    """Run all diagnostic tests"""
    print("🌍 DISASTER MONITORING SYSTEM DIAGNOSTICS")
    print("=" * 60)
    
    # Run all tests
    db_ok = check_database()
    reddit_ok = test_reddit_connection()
    nlp_ok = test_nlp_processing()
    processes_ok = check_processes()
    
    print(f"\n📋 DIAGNOSTIC SUMMARY")
    print("=" * 25)
    print(f"Database: {'✅' if db_ok else '❌'}")
    print(f"Reddit API: {'✅' if reddit_ok else '❌'}")
    print(f"NLP Processing: {'✅' if nlp_ok else '❌'}")
    print(f"Processes Running: {'✅' if processes_ok else '❌'}")
    
    if all([db_ok, reddit_ok, nlp_ok]):
        if not processes_ok:
            print("\n🚀 SOLUTION: Start the monitoring processes")
            print("1. In terminal 1: python main.py")
            print("2. In terminal 2: python fetch_data.py")
            print("3. Wait 5-10 minutes for data collection")
            print("4. Check dashboard at http://localhost:9000")
        else:
            print("\n✅ All systems appear to be working!")
            print("If dashboard still shows no data, wait 5-10 minutes for data collection")
    else:
        print("\n❌ Fix the failed components above before starting the system")

if __name__ == "__main__":
    main()