"""
Atomic daily budget control with SQLite
Sistema de control de presupuesto diario thread-safe
"""
import sqlite3
import os
import time
from datetime import date, datetime
import streamlit as st

# OBSERVACIÓN: Configuración de presupuesto - ajustar según tus necesidades económicas
# ACCIÓN REQUERIDA: Configurar estos valores en tu .env o Streamlit secrets
DB = os.getenv("DATABASE_PATH", "data/agent.db")
DAILY_BUDGET = float(os.getenv("DAILY_BUDGET", st.secrets.get("DAILY_BUDGET", "25.0")))  # USD
ALERT_THRESHOLD_80 = DAILY_BUDGET * 0.8  # Alerta al 80%
ALERT_THRESHOLD_90 = DAILY_BUDGET * 0.9  # Alerta crítica al 90%

# OBSERVACIÓN: Precios por modelo - actualizar según OpenAI pricing
# ACCIÓN REQUERIDA: Revisar precios en https://openai.com/api/pricing/ cada 3-6 meses
MODEL_COSTS = {
    "gpt-3.5-turbo": {
        "input": 0.0005,   # $0.50 per 1K input tokens
        "output": 0.0015,  # $1.50 per 1K output tokens
    },
    "gpt-4o-mini": {
        "input": 0.00015,  # $0.15 per 1K input tokens  
        "output": 0.0006,  # $0.60 per 1K output tokens
    },
    "gpt-4": {
        "input": 0.03,     # $30 per 1K input tokens
        "output": 0.06,    # $60 per 1K output tokens
    }
}

def _db():
    """
    Get database connection with proper isolation
    OBSERVACIÓN: isolation_level=None activa autocommit para transacciones atómicas
    """
    return sqlite3.connect(DB, isolation_level=None, check_same_thread=False)

def init_budget_db():
    """Initialize budget tracking database tables"""
    with _db() as con:
        # Tabla de gastos diarios
        con.execute("""
            CREATE TABLE IF NOT EXISTS daily_spend(
                day TEXT PRIMARY KEY,
                total_usd REAL DEFAULT 0,
                query_count INTEGER DEFAULT 0,
                last_updated INTEGER DEFAULT 0
            )
        """)
        
        # Tabla de transacciones individuales para auditoria
        con.execute("""
            CREATE TABLE IF NOT EXISTS spend_transactions(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                day TEXT,
                timestamp INTEGER,
                model_used TEXT,
                input_tokens INTEGER,
                output_tokens INTEGER,
                cost_usd REAL,
                query_text TEXT,
                session_id TEXT
            )
        """)
        
        # OBSERVACIÓN: Índices para performance - importante para consultas rápidas
        con.execute("CREATE INDEX IF NOT EXISTS idx_daily_spend_day ON daily_spend(day)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_transactions_day ON spend_transactions(day)")

def calculate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """
    Calculate cost for OpenAI API usage
    OBSERVACIÓN: Esta función debe actualizarse si OpenAI cambia sus precios
    """
    if model not in MODEL_COSTS:
        # OBSERVACIÓN: Fallback a modelo más caro para evitar sorpresas
        # TODO FUTURO: Loguear modelos desconocidos para actualizar la tabla
        model = "gpt-4"  # Fallback to most expensive
    
    costs = MODEL_COSTS[model]
    input_cost = (input_tokens / 1000) * costs["input"]
    output_cost = (output_tokens / 1000) * costs["output"]
    
    return round(input_cost + output_cost, 6)  # 6 decimales para precisión

def get_today_spend() -> dict:
    """Get today's spending information"""
    today = date.today().isoformat()
    
    with _db() as con:
        row = con.execute(
            "SELECT total_usd, query_count FROM daily_spend WHERE day=?", 
            (today,)
        ).fetchone()
        
        if row:
            total_usd, query_count = row
        else:
            total_usd, query_count = 0.0, 0
        
        return {
            'date': today,
            'total_spent': total_usd,
            'query_count': query_count,
            'remaining_budget': DAILY_BUDGET - total_usd,
            'percentage_used': (total_usd / DAILY_BUDGET) * 100 if DAILY_BUDGET > 0 else 0,
            'daily_limit': DAILY_BUDGET
        }

def check_budget_status() -> dict:
    """
    Check current budget status with alert levels
    OBSERVACIÓN: Esta función retorna el estado del presupuesto para mostrar alertas en UI
    """
    spend_info = get_today_spend()
    percentage = spend_info['percentage_used']
    
    if percentage >= 100:
        status = "EXCEEDED"
        message = "❌ Presupuesto diario AGOTADO"
        color = "red"
    elif percentage >= 90:
        status = "CRITICAL"
        message = "🔴 Presupuesto CRÍTICO (90%+)"
        color = "red"
    elif percentage >= 80:
        status = "WARNING" 
        message = "🟠 Presupuesto en ALERTA (80%+)"
        color = "orange"
    elif percentage >= 50:
        status = "CAUTION"
        message = "🟡 Presupuesto en uso moderado"
        color = "yellow"
    else:
        status = "NORMAL"
        message = "🟢 Presupuesto OK"
        color = "green"
    
    return {
        **spend_info,
        'status': status,
        'message': message,
        'color': color,
        'can_proceed': percentage < 100
    }

def atomic_spend_check(cost_usd: float, model: str, input_tokens: int, 
                      output_tokens: int, query_text: str = "", session_id: str = "") -> dict:
    """
    Atomic check and record spending - thread-safe
    OBSERVACIÓN: Esta es la función más importante - DEBE ser atómica para evitar race conditions
    
    Returns:
        dict: {
            'success': bool,
            'message': str, 
            'remaining_budget': float,
            'percentage_used': float
        }
    """
    today = date.today().isoformat()
    timestamp = int(time.time())
    
    # OBSERVACIÓN: Usar transacción explícita para operación atómica
    with _db() as con:
        try:
            con.execute("BEGIN IMMEDIATE")  # Lock database immediately
            
            # Get current spending
            row = con.execute(
                "SELECT total_usd, query_count FROM daily_spend WHERE day=?", 
                (today,)
            ).fetchone()
            
            if row:
                current_spend, query_count = row
            else:
                current_spend, query_count = 0.0, 0
                # Initialize today's record
                con.execute(
                    "INSERT INTO daily_spend(day, total_usd, query_count, last_updated) VALUES(?, 0, 0, ?)",
                    (today, timestamp)
                )
            
            # Check if this cost would exceed budget
            new_total = current_spend + cost_usd
            
            if new_total > DAILY_BUDGET:
                con.execute("ROLLBACK")
                return {
                    'success': False,
                    'message': f"❌ Esta operación costaría ${cost_usd:.4f} y excedería el presupuesto diario (${DAILY_BUDGET:.2f})",
                    'remaining_budget': DAILY_BUDGET - current_spend,
                    'percentage_used': (current_spend / DAILY_BUDGET) * 100,
                    'would_cost': cost_usd,
                    'would_total': new_total
                }
            
            # Record the spending
            con.execute("""
                UPDATE daily_spend 
                SET total_usd = total_usd + ?, query_count = query_count + 1, last_updated = ?
                WHERE day = ?
            """, (cost_usd, timestamp, today))
            
            # Record transaction for audit
            con.execute("""
                INSERT INTO spend_transactions(day, timestamp, model_used, input_tokens, output_tokens, cost_usd, query_text, session_id)
                VALUES(?, ?, ?, ?, ?, ?, ?, ?)
            """, (today, timestamp, model, input_tokens, output_tokens, cost_usd, 
                  query_text[:200], session_id))  # Limit query text to 200 chars
            
            con.execute("COMMIT")
            
            percentage_used = (new_total / DAILY_BUDGET) * 100
            remaining = DAILY_BUDGET - new_total
            
            # Generate status message
            if percentage_used >= 90:
                message = f"⚠️ Costo: ${cost_usd:.4f} | Presupuesto CRÍTICO: {percentage_used:.1f}% usado"
            elif percentage_used >= 80:
                message = f"🟠 Costo: ${cost_usd:.4f} | Presupuesto ALERTA: {percentage_used:.1f}% usado"
            else:
                message = f"✅ Costo: ${cost_usd:.4f} | Presupuesto OK: {percentage_used:.1f}% usado"
            
            return {
                'success': True,
                'message': message,
                'remaining_budget': remaining,
                'percentage_used': percentage_used,
                'cost_recorded': cost_usd,
                'new_total': new_total
            }
            
        except Exception as e:
            con.execute("ROLLBACK")
            # OBSERVACIÓN: En producción, loguear este error
            # TODO FUTURO: Agregar logging para errores de base de datos
            return {
                'success': False,
                'message': f"❌ Error en control de presupuesto: {str(e)}",
                'remaining_budget': 0,
                'percentage_used': 100
            }

def get_spending_history(days: int = 7) -> list:
    """
    Get spending history for analysis
    OBSERVACIÓN: Útil para generar gráficos y reportes en la UI
    """
    with _db() as con:
        rows = con.execute("""
            SELECT day, total_usd, query_count
            FROM daily_spend
            ORDER BY day DESC
            LIMIT ?
        """, (days,)).fetchall()
        
        return [
            {
                'date': row[0],
                'total_spent': row[1],
                'query_count': row[2],
                'percentage': (row[1] / DAILY_BUDGET) * 100 if DAILY_BUDGET > 0 else 0
            }
            for row in rows
        ]

def get_model_usage_stats(days: int = 7) -> dict:
    """
    Get model usage statistics
    OBSERVACIÓN: Para analytics y optimización de costos
    """
    with _db() as con:
        # Últimos N días
        cutoff_date = date.today().isoformat()
        
        rows = con.execute("""
            SELECT model_used, COUNT(*) as count, SUM(cost_usd) as total_cost, 
                   AVG(cost_usd) as avg_cost, SUM(input_tokens) as input_tokens,
                   SUM(output_tokens) as output_tokens
            FROM spend_transactions
            WHERE day >= date(?, '-{} days')
            GROUP BY model_used
            ORDER BY total_cost DESC
        """.format(days - 1), (cutoff_date,)).fetchall()
        
        return {
            row[0]: {
                'query_count': row[1],
                'total_cost': row[2],
                'avg_cost': row[3],
                'input_tokens': row[4],
                'output_tokens': row[5]
            }
            for row in rows
        }

def reset_daily_budget():
    """
    Manual reset for testing or emergency
    OBSERVACIÓN: Solo usar en desarrollo o emergencias
    PELIGRO: Esta función borra el gasto del día actual
    """
    today = date.today().isoformat()
    
    with _db() as con:
        con.execute("DELETE FROM daily_spend WHERE day=?", (today,))
        con.execute("DELETE FROM spend_transactions WHERE day=?", (today,))
    
    return f"✅ Presupuesto del día {today} reiniciado"

# OBSERVACIONES IMPORTANTES PARA IMPLEMENTACIÓN:
"""
PASOS PARA ACTIVAR EL CONTROL DE PRESUPUESTO:

1. CONFIGURAR EN .env LOCAL:
   DAILY_BUDGET=25.0
   DATABASE_PATH=data/agent.db

2. CONFIGURAR EN STREAMLIT CLOUD:
   - En App Settings → Advanced settings → Secrets
   - Agregar: DAILY_BUDGET = "25.0"

3. INTEGRAR EN agent.py O cost_tracker.py:
   from secure_budget import atomic_spend_check, calculate_cost, init_budget_db
   
   # Al inicializar:
   init_budget_db()
   
   # Antes de cada llamada a OpenAI:
   estimated_cost = calculate_cost(model, estimated_input_tokens, estimated_output_tokens)
   budget_check = atomic_spend_check(estimated_cost, model, input_tokens, output_tokens, query, session_id)
   
   if not budget_check['success']:
       raise RuntimeError(budget_check['message'])

4. MOSTRAR STATUS EN SIDEBAR:
   from secure_budget import check_budget_status
   
   status = check_budget_status()
   st.sidebar.metric("Presupuesto Diario", f"${status['total_spent']:.2f}", f"${status['remaining_budget']:.2f}")

5. HARD LIMIT EN OPENAI (RECOMENDADO):
   - Ir a https://platform.openai.com/account/billing/limits
   - Configurar límite mensual (ej: $100/mes)
   - Configurar alertas por email

MONITOREO Y MANTENIMIENTO:
- Revisar gastos diarios en la tabla daily_spend
- Analizar patrones con get_spending_history()
- Optimizar modelos con get_model_usage_stats()
- Actualizar MODEL_COSTS cada 3-6 meses
- Considerar alertas por email/Slack en v2

TESTING:
- Usar reset_daily_budget() solo en desarrollo
- Testear con DAILY_BUDGET=1.0 para verificar límites
- Verificar que atomic_spend_check() rechaza gastos excesivos

CONFIGURACIONES RECOMENDADAS:
- Desarrollo: DAILY_BUDGET=5.0
- MVP: DAILY_BUDGET=25.0  
- Producción: DAILY_BUDGET=50.0+
- Enterprise: Configurar por usuario
"""