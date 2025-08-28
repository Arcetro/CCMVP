import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List
from dataclasses import dataclass
from config import DAILY_BUDGET, MODELS

@dataclass
class CostMetrics:
    tokens_used: int
    cost: float
    model_used: str
    success: bool
    timestamp: datetime

class CostTracker:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.daily_budget = DAILY_BUDGET
    
    def estimate_cost(self, text: str, model_type: str) -> float:
        """Estimate cost based on text length and model"""
        estimated_tokens = len(text) // 4  # Rough estimation
        return (estimated_tokens / 1000) * MODELS[model_type]["cost_per_1k"]
    
    def calculate_actual_cost(self, tokens: int, model_type: str) -> float:
        """Calculate actual cost based on tokens used"""
        return (tokens / 1000) * MODELS[model_type]["cost_per_1k"]
    
    def get_today_spending(self) -> float:
        """Get total spending for today"""
        today = datetime.now().strftime("%Y-%m-%d")
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            "SELECT SUM(cost) FROM queries WHERE date(timestamp) = ? AND success = 1",
            (today,)
        )
        result = cursor.fetchone()[0] or 0.0
        conn.close()
        return result
    
    def get_remaining_budget(self) -> float:
        """Get remaining budget for today"""
        return max(0, self.daily_budget - self.get_today_spending())
    
    def can_afford_query(self, estimated_cost: float) -> bool:
        """Check if we can afford a query"""
        return self.get_today_spending() + estimated_cost <= self.daily_budget
    
    def get_budget_status(self) -> Dict:
        """Get comprehensive budget status"""
        today_spending = self.get_today_spending()
        remaining = self.get_remaining_budget()
        percentage_used = (today_spending / self.daily_budget) * 100
        
        return {
            "daily_budget": self.daily_budget,
            "today_spending": today_spending,
            "remaining_budget": remaining,
            "percentage_used": percentage_used,
            "status": self._get_status_level(percentage_used)
        }
    
    def _get_status_level(self, percentage: float) -> str:
        """Get status level based on percentage used"""
        if percentage >= 100:
            return "EXCEEDED"
        elif percentage >= 90:
            return "CRITICAL"
        elif percentage >= 80:
            return "WARNING" 
        elif percentage >= 60:
            return "CAUTION"
        else:
            return "NORMAL"
    
    def log_cost_metrics(self, metrics: CostMetrics):
        """Log cost metrics to database"""
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            INSERT INTO cost_metrics 
            (timestamp, tokens_used, cost, model_used, success)
            VALUES (?, ?, ?, ?, ?)
        """, (
            metrics.timestamp.isoformat(),
            metrics.tokens_used,
            metrics.cost,
            metrics.model_used,
            metrics.success
        ))
        conn.commit()
        conn.close()