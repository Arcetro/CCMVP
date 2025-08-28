import sqlite3
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass

@dataclass
class QueryRecord:
    timestamp: datetime
    user_session: str
    query_text: str
    response_text: str
    tokens_used: int
    cost: float
    model_used: str
    tools_used: List[str]
    success: bool
    error_message: Optional[str] = None

class DatabaseManager:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize database tables"""
        conn = sqlite3.connect(self.db_path)
        
        # Queries table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS queries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                user_session TEXT,
                query_text TEXT NOT NULL,
                response_text TEXT NOT NULL,
                tokens_used INTEGER,
                cost REAL,
                model_used TEXT,
                tools_used TEXT,
                success BOOLEAN,
                error_message TEXT
            )
        """)
        
        # User sessions table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_sessions (
                session_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                last_active TEXT NOT NULL,
                total_queries INTEGER DEFAULT 0,
                total_cost REAL DEFAULT 0.0
            )
        """)
        
        # Daily costs table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS daily_costs (
                date TEXT PRIMARY KEY,
                total_cost REAL DEFAULT 0.0,
                query_count INTEGER DEFAULT 0,
                avg_cost_per_query REAL DEFAULT 0.0
            )
        """)
        
        conn.commit()
        conn.close()
    
    def save_query(self, record: QueryRecord):
        """Save query record to database"""
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            INSERT INTO queries 
            (timestamp, user_session, query_text, response_text, tokens_used, 
             cost, model_used, tools_used, success, error_message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            record.timestamp.isoformat(),
            record.user_session,
            record.query_text,
            record.response_text,
            record.tokens_used,
            record.cost,
            record.model_used,
            ",".join(record.tools_used),
            record.success,
            record.error_message
        ))
        conn.commit()
        conn.close()
    
    def get_conversation_history(self, session_id: str, limit: int = 10) -> List[Dict]:
        """Get conversation history for a session"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute("""
            SELECT query_text, response_text, timestamp, tokens_used, cost
            FROM queries 
            WHERE user_session = ? AND success = 1
            ORDER BY timestamp DESC 
            LIMIT ?
        """, (session_id, limit))
        
        results = cursor.fetchall()
        conn.close()
        
        return [
            {
                "query": row[0],
                "response": row[1], 
                "timestamp": row[2],
                "tokens": row[3],
                "cost": row[4]
            }
            for row in reversed(results)
        ]
    
    def get_daily_cost(self, date: str = None) -> float:
        """Get total cost for a specific date"""
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
            
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute("""
            SELECT SUM(cost) FROM queries 
            WHERE date(timestamp) = ? AND success = 1
        """, (date,))
        
        result = cursor.fetchone()[0] or 0.0
        conn.close()
        return result
    
    def get_usage_statistics(self, days: int = 7) -> Dict:
        """Get usage statistics for the last N days"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute("""
            SELECT 
                COUNT(*) as total_queries,
                SUM(cost) as total_cost,
                AVG(cost) as avg_cost,
                AVG(tokens_used) as avg_tokens,
                COUNT(DISTINCT user_session) as unique_users
            FROM queries 
            WHERE date(timestamp) >= date('now', '-{} days')
            AND success = 1
        """.format(days))
        
        row = cursor.fetchone()
        conn.close()
        
        return {
            "total_queries": row[0] or 0,
            "total_cost": row[1] or 0.0,
            "avg_cost": row[2] or 0.0,
            "avg_tokens": row[3] or 0,
            "unique_users": row[4] or 0
        }