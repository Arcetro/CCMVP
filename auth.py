"""
Authentication system with password hashing and rate limiting
"""
import streamlit as st
import time
import hashlib
import sqlite3
import os
from datetime import datetime

# OBSERVACIÓN: Configuración de seguridad - ajustar según necesidades
DB = os.getenv("DATABASE_PATH", "data/agent.db")
LOCK_WINDOW_S = 300  # 5 minutos - OBSERVACIÓN: aumentar a 900 (15min) en producción
MAX_ATTEMPTS = 5     # OBSERVACIÓN: reducir a 3 para mayor seguridad
SESSION_TIMEOUT = 3600  # 1 hora - OBSERVACIÓN: reducir a 1800 (30min) para mayor seguridad

def _db():
    """Get database connection"""
    return sqlite3.connect(DB, check_same_thread=False)

def _get_client_identifier():
    """Get client identifier (IP not available in Streamlit Cloud)"""
    # OBSERVACIÓN: En Streamlit Cloud no hay IP real, usamos session ID
    # TODO FUTURO: Si migras a servidor propio, usar IP real para mejor tracking
    if 'client_id' not in st.session_state:
        st.session_state.client_id = hashlib.md5(
            f"{time.time()}_{id(st.session_state)}".encode()
        ).hexdigest()[:12]
    return st.session_state.client_id

def hash_password(password: str) -> str:
    """Hash password with SHA256"""
    # OBSERVACIÓN: SHA256 es suficiente para MVP, pero considera bcrypt en v2
    # TODO FUTURO: pip install bcrypt y usar bcrypt.hashpw() para mayor seguridad
    return hashlib.sha256(password.encode()).hexdigest()

def init_auth_db():
    """Initialize authentication database tables"""
    with _db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS auth_attempts(
                client_id TEXT PRIMARY KEY,
                attempts INTEGER DEFAULT 0,
                last_attempt INTEGER DEFAULT 0,
                locked_until INTEGER DEFAULT 0
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS auth_sessions(
                client_id TEXT PRIMARY KEY,
                authenticated_at INTEGER,
                expires_at INTEGER
            )
        """)

def is_locked(client_id: str) -> bool:
    """Check if client is currently locked out"""
    with _db() as con:
        row = con.execute(
            "SELECT attempts, locked_until FROM auth_attempts WHERE client_id=?", 
            (client_id,)
        ).fetchone()
        
        if not row:
            return False
        
        attempts, locked_until = row
        current_time = int(time.time())
        
        if attempts >= MAX_ATTEMPTS and current_time < locked_until:
            return True
        
        # Reset if lock period has expired
        if current_time >= locked_until:
            con.execute(
                "UPDATE auth_attempts SET attempts=0, locked_until=0 WHERE client_id=?",
                (client_id,)
            )
        
        return False

def record_failed_attempt(client_id: str):
    """Record a failed authentication attempt"""
    current_time = int(time.time())
    locked_until = current_time + LOCK_WINDOW_S
    
    with _db() as con:
        # Get current attempts
        row = con.execute(
            "SELECT attempts FROM auth_attempts WHERE client_id=?", 
            (client_id,)
        ).fetchone()
        
        attempts = (row[0] + 1) if row else 1
        
        con.execute("""
            INSERT OR REPLACE INTO auth_attempts(client_id, attempts, last_attempt, locked_until)
            VALUES(?, ?, ?, ?)
        """, (client_id, attempts, current_time, locked_until if attempts >= MAX_ATTEMPTS else 0))

def record_successful_auth(client_id: str):
    """Record successful authentication"""
    current_time = int(time.time())
    expires_at = current_time + SESSION_TIMEOUT
    
    with _db() as con:
        # Reset failed attempts
        con.execute(
            "UPDATE auth_attempts SET attempts=0, locked_until=0 WHERE client_id=?",
            (client_id,)
        )
        
        # Create session
        con.execute("""
            INSERT OR REPLACE INTO auth_sessions(client_id, authenticated_at, expires_at)
            VALUES(?, ?, ?)
        """, (client_id, current_time, expires_at))

def is_session_valid(client_id: str) -> bool:
    """Check if current session is valid"""
    with _db() as con:
        row = con.execute(
            "SELECT expires_at FROM auth_sessions WHERE client_id=?", 
            (client_id,)
        ).fetchone()
        
        if not row:
            return False
        
        expires_at = row[0]
        current_time = int(time.time())
        
        if current_time < expires_at:
            return True
        
        # Clean expired session
        con.execute("DELETE FROM auth_sessions WHERE client_id=?", (client_id,))
        return False

def check_authentication():
    """
    Main authentication check function
    OBSERVACIÓN: Esta función debe llamarse al inicio de app.py, antes de initialize_session()
    """
    # Initialize database
    init_auth_db()
    
    client_id = _get_client_identifier()
    
    # Check if already authenticated with valid session
    if is_session_valid(client_id):
        st.session_state.authenticated = True
        return True
    
    # Reset authentication state if session expired
    st.session_state.authenticated = False
    
    # Check if client is locked out
    if is_locked(client_id):
        st.error("🔒 **Demasiados intentos fallidos**")
        st.error(f"Tu acceso está bloqueado por {LOCK_WINDOW_S // 60} minutos.")
        st.info("Contacta al administrador si necesitas acceso urgente.")
        st.stop()
    
    # Show login form
    st.title("🔐 AI Agent - Acceso Seguro")
    st.markdown("---")
    
    with st.container():
        st.subheader("Ingresa tus credenciales")
        
        with st.form("auth_form", clear_on_submit=True):
            username = st.text_input("Usuario:", value="admin", disabled=True)
            password = st.text_input("Contraseña:", type="password")
            submit = st.form_submit_button("🔓 Ingresar", type="primary", use_container_width=True)
            
            if submit and password:
                # OBSERVACIÓN: El hash debe configurarse en Streamlit Cloud secrets
                # ACCIÓN REQUERIDA: 
                # 1. Generar hash: python -c "import hashlib; print(hashlib.sha256(b'tu_password_seguro').hexdigest())"
                # 2. Agregar APP_PASSWORD_HASH al secrets de Streamlit Cloud
                # 3. O agregar APP_PASSWORD_HASH a tu .env local
                try:
                    correct_hash = st.secrets.get("APP_PASSWORD_HASH")
                    if not correct_hash:
                        correct_hash = os.getenv("APP_PASSWORD_HASH")
                    
                    if not correct_hash:
                        st.error("⚠️ Sistema de autenticación no configurado correctamente")
                        st.error("ACCIÓN REQUERIDA: Configurar APP_PASSWORD_HASH en secrets")
                        st.stop()
                    
                    # Verify password
                    if hash_password(password) == correct_hash:
                        record_successful_auth(client_id)
                        st.session_state.authenticated = True
                        st.success("✅ **Acceso autorizado**")
                        st.info("Redirigiendo...")
                        time.sleep(1)
                        st.rerun()
                    else:
                        record_failed_attempt(client_id)
                        
                        # Get remaining attempts
                        with _db() as con:
                            row = con.execute(
                                "SELECT attempts FROM auth_attempts WHERE client_id=?", 
                                (client_id,)
                            ).fetchone()
                            attempts = row[0] if row else 0
                        
                        remaining = MAX_ATTEMPTS - attempts
                        if remaining > 0:
                            st.error(f"❌ **Credenciales incorrectas**")
                            st.warning(f"⚠️ Te quedan {remaining} intentos antes del bloqueo")
                        else:
                            st.error("🔒 **Cuenta bloqueada por múltiples intentos fallidos**")
                
                except Exception as e:
                    st.error(f"Error en autenticación: {str(e)}")
                    # OBSERVACIÓN: En producción, loguear este error en archivo de log
                    # TODO FUTURO: Agregar logging.error(f"Auth error: {str(e)}")
    
    # Show system info while not authenticated
    st.markdown("---")
    st.info("🤖 **AI Agent MVP** - Sistema de agentes inteligentes con control de costos")
    
    with st.expander("ℹ️ Información del Sistema"):
        st.write("**Características:**")
        st.write("• Agente conversacional con IA")
        st.write("• Herramientas integradas (web, archivos, cálculos)")
        st.write("• Control de costos en tiempo real")
        st.write("• Autenticación y seguridad avanzada")
    
    st.stop()

def logout():
    """
    Logout current user
    OBSERVACIÓN: Llamar esta función cuando agregues botón de logout en sidebar
    """
    client_id = _get_client_identifier()
    
    with _db() as con:
        con.execute("DELETE FROM auth_sessions WHERE client_id=?", (client_id,))
    
    st.session_state.authenticated = False
    if 'client_id' in st.session_state:
        del st.session_state.client_id
    st.rerun()

def get_session_info():
    """
    Get current session information
    OBSERVACIÓN: Útil para mostrar tiempo restante de sesión en sidebar
    """
    if not st.session_state.get('authenticated'):
        return None
    
    client_id = _get_client_identifier()
    
    with _db() as con:
        row = con.execute(
            "SELECT authenticated_at, expires_at FROM auth_sessions WHERE client_id=?", 
            (client_id,)
        ).fetchone()
        
        if row:
            auth_time, expires_at = row
            return {
                'client_id': client_id,
                'authenticated_at': datetime.fromtimestamp(auth_time),
                'expires_at': datetime.fromtimestamp(expires_at),
                'remaining_seconds': expires_at - int(time.time())
            }
    
    return None

# OBSERVACIONES IMPORTANTES PARA IMPLEMENTACIÓN:
"""
PASOS PARA ACTIVAR LA AUTENTICACIÓN:

1. GENERAR HASH DE PASSWORD:
   python -c "import hashlib; print(hashlib.sha256(b'tu_password_muy_seguro').hexdigest())"

2. CONFIGURAR EN STREAMLIT CLOUD:
   - Ir a App Settings → Advanced settings → Secrets
   - Agregar: APP_PASSWORD_HASH = "el_hash_generado_arriba"

3. CONFIGURAR EN .env LOCAL:
   - Agregar línea: APP_PASSWORD_HASH=el_hash_generado_arriba

4. MODIFICAR app.py:
   - Importar: from auth import check_authentication
   - Agregar al inicio de main(): check_authentication()

5. OPCIONAL - BOTÓN DE LOGOUT EN SIDEBAR:
   - Importar: from auth import logout, get_session_info
   - En sidebar: if st.button("🚪 Cerrar Sesión"): logout()

CONFIGURACIONES RECOMENDADAS PARA PRODUCCIÓN:
- LOCK_WINDOW_S = 900 (15 minutos)
- MAX_ATTEMPTS = 3
- SESSION_TIMEOUT = 1800 (30 minutos)
- Usar HTTPS en deployment
- Considerar 2FA en futuras versiones

MONITOREO Y LOGS:
- Los intentos fallidos se guardan en la tabla auth_attempts
- Revisar periódicamente para detectar ataques de fuerza bruta
- En futuras versiones, agregar alertas por email/Slack
"""