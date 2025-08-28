"""
Secure file upload validation and handling
Sistema seguro para manejo de archivos con validación completa
"""
import os
import mimetypes
import hashlib
import tempfile
from pathlib import Path
from typing import Optional, List, Dict, Any
import streamlit as st

# OBSERVACIÓN: Configuración de seguridad de archivos - ajustar según necesidades
# ACCIÓN REQUERIDA: Configurar estos valores en tu .env o Streamlit secrets
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", st.secrets.get("MAX_FILE_SIZE", "2097152")))  # 2MB default
ALLOWED_DIRECTORY = os.getenv("ALLOWED_DIRECTORY", st.secrets.get("ALLOWED_DIRECTORY", "data/files"))
QUARANTINE_DIRECTORY = os.getenv("QUARANTINE_DIRECTORY", "data/quarantine")  # Para archivos sospechosos

# OBSERVACIÓN: MIME types permitidos - muy restrictivo por seguridad
# ACCIÓN REQUERIDA: Ampliar según tus necesidades específicas
ALLOWED_MIME_TYPES = {
    # Texto plano
    "text/plain": [".txt", ".md", ".log", ".csv"],
    "text/markdown": [".md", ".markdown"],
    "text/csv": [".csv"],
    
    # JSON y configuración
    "application/json": [".json"],
    "application/x-yaml": [".yml", ".yaml"],
    "text/x-yaml": [".yml", ".yaml"],
    
    # Documentos básicos (CUIDADO: pueden contener macros)
    "application/pdf": [".pdf"],
    
    # OBSERVACIÓN: Descomenta solo si necesitas estos tipos
    # "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
    # "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
}

# OBSERVACIÓN: Extensiones completamente prohibidas - alta peligrosidad
FORBIDDEN_EXTENSIONS = {
    # Ejecutables
    ".exe", ".bat", ".cmd", ".com", ".pif", ".scr", ".vbs", ".vbe", ".js", ".jar",
    # Scripts
    ".sh", ".bash", ".ps1", ".py", ".pl", ".php", ".asp", ".aspx", ".jsp",
    # Documentos con macros
    ".doc", ".xls", ".ppt", ".docm", ".xlsm", ".pptm",
    # Archivos comprimidos (pueden contener malware)
    ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2",
    # Otros peligrosos
    ".dll", ".sys", ".reg", ".lnk"
}

# OBSERVACIÓN: Palabras clave sospechosas en nombres de archivo
SUSPICIOUS_KEYWORDS = [
    "malware", "virus", "trojan", "backdoor", "keylog", "exploit", 
    "payload", "shell", "reverse", "bind", "crack", "keygen",
    "password", "admin", "root", "system", "config", "secret"
]

def _ensure_directories():
    """
    Ensure required directories exist
    OBSERVACIÓN: Crear directorios con permisos restrictivos
    """
    os.makedirs(ALLOWED_DIRECTORY, mode=0o755, exist_ok=True)
    os.makedirs(QUARANTINE_DIRECTORY, mode=0o700, exist_ok=True)  # Solo propietario
    
    # OBSERVACIÓN: Agregar .gitkeep para mantener directorios en git
    for directory in [ALLOWED_DIRECTORY, QUARANTINE_DIRECTORY]:
        gitkeep_path = os.path.join(directory, ".gitkeep")
        if not os.path.exists(gitkeep_path):
            with open(gitkeep_path, "w") as f:
                f.write("# Keep directory in git\n")

def get_file_hash(file_content: bytes) -> str:
    """
    Get SHA256 hash of file content
    OBSERVACIÓN: Para detectar archivos duplicados y crear fingerprints únicos
    """
    return hashlib.sha256(file_content).hexdigest()

def analyze_filename(filename: str) -> Dict[str, Any]:
    """
    Analyze filename for security risks
    OBSERVACIÓN: Detecta nombres sospechosos y patrones peligrosos
    """
    filename_lower = filename.lower()
    extension = Path(filename).suffix.lower()
    
    risks = []
    risk_level = "LOW"
    
    # Check forbidden extensions
    if extension in FORBIDDEN_EXTENSIONS:
        risks.append(f"Extensión prohibida: {extension}")
        risk_level = "CRITICAL"
    
    # Check suspicious keywords
    for keyword in SUSPICIOUS_KEYWORDS:
        if keyword in filename_lower:
            risks.append(f"Palabra clave sospechosa: {keyword}")
            if risk_level == "LOW":
                risk_level = "MEDIUM"
    
    # Check for multiple extensions (ej: file.txt.exe)
    if filename.count('.') > 2:
        risks.append("Múltiples extensiones detectadas")
        if risk_level == "LOW":
            risk_level = "MEDIUM"
    
    # Check for hidden files
    if filename.startswith('.') and len(filename) > 1:
        risks.append("Archivo oculto detectado")
        if risk_level == "LOW":
            risk_level = "MEDIUM"
    
    # Check for very long filenames (DoS potential)
    if len(filename) > 255:
        risks.append("Nombre de archivo demasiado largo")
        risk_level = "HIGH"
    
    # Check for special characters that could cause path traversal
    dangerous_chars = ['..', '/', '\\', ':', '*', '?', '"', '<', '>', '|']
    for char in dangerous_chars:
        if char in filename:
            risks.append(f"Caracter peligroso detectado: {char}")
            if risk_level in ["LOW", "MEDIUM"]:
                risk_level = "HIGH"
    
    return {
        "filename": filename,
        "extension": extension,
        "risks": risks,
        "risk_level": risk_level,
        "is_safe": risk_level == "LOW" and len(risks) == 0
    }

def validate_mime_type(file_content: bytes, filename: str) -> Dict[str, Any]:
    """
    Validate MIME type against file content and extension
    OBSERVACIÓN: Detecta archivos con extensiones falsas (ej: .txt que es realmente .exe)
    """
    # Get MIME type from content (more reliable than extension)
    try:
        # OBSERVACIÓN: Necesitarías instalar python-magic: pip install python-magic
        # Para MVP, usamos mimetypes (menos preciso pero sin dependencias extra)
        guessed_mime, _ = mimetypes.guess_type(filename)
        
        # Simple content-based detection for common types
        if file_content.startswith(b'%PDF'):
            detected_mime = 'application/pdf'
        elif file_content.startswith(b'{') or file_content.startswith(b'['):
            detected_mime = 'application/json'
        elif file_content.startswith(b'MZ'):  # Windows executable
            detected_mime = 'application/x-executable'
        elif file_content.startswith(b'\x7fELF'):  # Linux executable
            detected_mime = 'application/x-executable'
        else:
            # Assume text if printable ASCII
            try:
                file_content[:1024].decode('utf-8')
                detected_mime = 'text/plain'
            except UnicodeDecodeError:
                detected_mime = 'application/octet-stream'  # Binary
        
    except Exception as e:
        detected_mime = 'unknown'
        guessed_mime = 'unknown'
    
    extension = Path(filename).suffix.lower()
    
    # Check if MIME type is allowed
    is_mime_allowed = detected_mime in ALLOWED_MIME_TYPES
    
    # Check if extension matches MIME type
    extension_matches = False
    if detected_mime in ALLOWED_MIME_TYPES:
        extension_matches = extension in ALLOWED_MIME_TYPES[detected_mime]
    
    # Detect potential spoofing
    is_spoofed = (guessed_mime and detected_mime != guessed_mime and 
                  detected_mime == 'application/x-executable')
    
    return {
        "guessed_mime": guessed_mime,
        "detected_mime": detected_mime,
        "is_mime_allowed": is_mime_allowed,
        "extension_matches": extension_matches,
        "is_spoofed": is_spoofed,
        "is_valid": is_mime_allowed and extension_matches and not is_spoofed
    }

def scan_file_content(file_content: bytes, filename: str) -> Dict[str, Any]:
    """
    Basic content scanning for malicious patterns
    OBSERVACIÓN: Detección básica de patrones sospechosos en contenido
    """
    content_str = ""
    risks = []
    risk_level = "LOW"
    
    try:
        # Try to decode as text for analysis
        content_str = file_content.decode('utf-8', errors='ignore')
        
        # OBSERVACIÓN: Patrones sospechosos comunes en scripts maliciosos
        malicious_patterns = [
            # Scripts peligrosos
            b'eval(', b'exec(', b'system(', b'shell_exec(',
            # Comandos de sistema
            b'rm -rf', b'del /f', b'format c:', b'shutdown',
            # Reverse shells
            b'/bin/bash', b'nc -l', b'netcat', b'bind_tcp',
            # SQL injection patterns
            b'union select', b'drop table', b'delete from',
            # Web shells
            b'<?php', b'<%', b'<script>',
        ]
        
        for pattern in malicious_patterns:
            if pattern.lower() in file_content.lower():
                risks.append(f"Patrón sospechoso detectado: {pattern.decode('utf-8', errors='ignore')}")
                risk_level = "HIGH"
        
        # Check for excessive special characters (potential binary disguised as text)
        if len(content_str) > 100:  # Only for files with substantial content
            special_chars = sum(1 for c in content_str if ord(c) < 32 and c not in '\n\r\t')
            if special_chars / len(content_str) > 0.1:  # >10% special chars
                risks.append("Contenido binario sospechoso en archivo de texto")
                if risk_level == "LOW":
                    risk_level = "MEDIUM"
        
        # OBSERVACIÓN: Detectar URLs sospechosas
        suspicious_domains = [
            'bit.ly', 'tinyurl.com', 'pastebin.com', 'hastebin.com',
            'temp-mail.org', '10minutemail.com'
        ]
        
        for domain in suspicious_domains:
            if domain in content_str.lower():
                risks.append(f"Dominio sospechoso detectado: {domain}")
                if risk_level == "LOW":
                    risk_level = "MEDIUM"
        
    except Exception as e:
        # If we can't decode it, it's binary
        if len(file_content) > 0:
            risks.append("Archivo binario no identificado")
            risk_level = "MEDIUM"
    
    return {
        "risks": risks,
        "risk_level": risk_level,
        "is_safe": risk_level == "LOW" and len(risks) == 0,
        "content_length": len(file_content),
        "text_content": content_str[:500] if content_str else None  # First 500 chars for preview
    }

def safe_save_file(uploaded_file, custom_filename: Optional[str] = None) -> Dict[str, Any]:
    """
    Safely save uploaded file with comprehensive validation
    OBSERVACIÓN: Función principal para guardar archivos de forma segura
    """
    _ensure_directories()
    
    # Read file content
    file_content = uploaded_file.read()
    uploaded_file.seek(0)  # Reset file pointer
    
    filename = custom_filename or uploaded_file.name
    file_hash = get_file_hash(file_content)
    
    result = {
        "success": False,
        "filename": filename,
        "file_hash": file_hash,
        "file_size": len(file_content),
        "saved_path": None,
        "quarantine_path": None,
        "risks": [],
        "risk_level": "LOW"
    }
    
    # Size validation
    if len(file_content) > MAX_FILE_SIZE:
        result["risks"].append(f"Archivo demasiado grande: {len(file_content)} bytes (máximo: {MAX_FILE_SIZE})")
        result["risk_level"] = "HIGH"
        return result
    
    if len(file_content) == 0:
        result["risks"].append("Archivo vacío")
        result["risk_level"] = "MEDIUM"
        return result
    
    # Filename analysis
    filename_analysis = analyze_filename(filename)
    result["risks"].extend(filename_analysis["risks"])
    if filename_analysis["risk_level"] != "LOW":
        result["risk_level"] = filename_analysis["risk_level"]
    
    # MIME type validation
    mime_analysis = validate_mime_type(file_content, filename)
    if not mime_analysis["is_valid"]:
        result["risks"].append(f"Tipo de archivo no válido: {mime_analysis['detected_mime']}")
        result["risk_level"] = "HIGH"
    
    if mime_analysis["is_spoofed"]:
        result["risks"].append("Archivo con extensión falsa detectado (posible malware)")
        result["risk_level"] = "CRITICAL"
    
    # Content scanning
    content_analysis = scan_file_content(file_content, filename)
    result["risks"].extend(content_analysis["risks"])
    if content_analysis["risk_level"] != "LOW":
        result["risk_level"] = max(result["risk_level"], content_analysis["risk_level"], 
                                  key=["LOW", "MEDIUM", "HIGH", "CRITICAL"].index)
    
    # Decision: save, quarantine, or reject
    safe_filename = os.path.basename(filename)  # Remove any path components
    safe_filename = "".join(c for c in safe_filename if c.isalnum() or c in ".-_")[:100]  # Sanitize
    
    if result["risk_level"] == "CRITICAL":
        # Reject completely
        result["message"] = "❌ Archivo rechazado por riesgos críticos de seguridad"
        return result
    
    elif result["risk_level"] in ["HIGH", "MEDIUM"]:
        # Quarantine for manual review
        quarantine_path = os.path.join(QUARANTINE_DIRECTORY, f"{file_hash}_{safe_filename}")
        try:
            with open(quarantine_path, "wb") as f:
                f.write(file_content)
            result["quarantine_path"] = quarantine_path
            result["message"] = f"⚠️ Archivo enviado a cuarentena por riesgos de seguridad: {quarantine_path}"
        except Exception as e:
            result["message"] = f"❌ Error al quarentinar archivo: {str(e)}"
        return result
    
    else:
        # Safe to save
        try:
            # Create unique filename to avoid conflicts
            safe_path = os.path.join(ALLOWED_DIRECTORY, f"{file_hash[:8]}_{safe_filename}")
            
            # Double-check we're not escaping the allowed directory
            absolute_safe_path = os.path.abspath(safe_path)
            absolute_allowed_dir = os.path.abspath(ALLOWED_DIRECTORY)
            
            if not absolute_safe_path.startswith(absolute_allowed_dir):
                result["risks"].append("Intento de path traversal detectado")
                result["risk_level"] = "CRITICAL"
                result["message"] = "❌ Intento de acceso no autorizado detectado"
                return result
            
            with open(safe_path, "wb") as f:
                f.write(file_content)
            
            result["success"] = True
            result["saved_path"] = safe_path
            result["message"] = f"✅ Archivo guardado de forma segura: {os.path.basename(safe_path)}"
            
        except Exception as e:
            result["message"] = f"❌ Error al guardar archivo: {str(e)}"
    
    return result

def list_safe_files() -> List[Dict[str, Any]]:
    """
    List files in the safe directory
    OBSERVACIÓN: Para mostrar archivos disponibles en la UI
    """
    _ensure_directories()
    files = []
    
    try:
        for filename in os.listdir(ALLOWED_DIRECTORY):
            if filename == ".gitkeep":
                continue
                
            filepath = os.path.join(ALLOWED_DIRECTORY, filename)
            stat = os.stat(filepath)
            
            files.append({
                "filename": filename,
                "size": stat.st_size,
                "modified": stat.st_mtime,
                "path": filepath
            })
    except Exception as e:
        st.error(f"Error listing files: {str(e)}")
    
    return sorted(files, key=lambda x: x["modified"], reverse=True)

def delete_safe_file(filename: str) -> Dict[str, Any]:
    """
    Safely delete file from allowed directory
    OBSERVACIÓN: Validar que el archivo existe y está en el directorio correcto
    """
    try:
        filepath = os.path.join(ALLOWED_DIRECTORY, os.path.basename(filename))
        
        # Validate path
        absolute_filepath = os.path.abspath(filepath)
        absolute_allowed_dir = os.path.abspath(ALLOWED_DIRECTORY)
        
        if not absolute_filepath.startswith(absolute_allowed_dir):
            return {"success": False, "message": "❌ Intento de acceso no autorizado"}
        
        if os.path.exists(filepath):
            os.remove(filepath)
            return {"success": True, "message": f"✅ Archivo eliminado: {filename}"}
        else:
            return {"success": False, "message": f"❌ Archivo no encontrado: {filename}"}
            
    except Exception as e:
        return {"success": False, "message": f"❌ Error al eliminar archivo: {str(e)}"}

# OBSERVACIONES IMPORTANTES PARA IMPLEMENTACIÓN:
"""
PASOS PARA ACTIVAR LA SEGURIDAD DE ARCHIVOS:

1. CONFIGURAR EN .env LOCAL:
   MAX_FILE_SIZE=2097152
   ALLOWED_DIRECTORY=data/files
   QUARANTINE_DIRECTORY=data/quarantine

2. CONFIGURAR EN STREAMLIT CLOUD:
   - En App Settings → Advanced settings → Secrets
   - Agregar: MAX_FILE_SIZE = "2097152"
   - Agregar: ALLOWED_DIRECTORY = "data/files"

3. CREAR DIRECTORIOS:
   mkdir -p data/files data/quarantine

4. INTEGRAR EN app.py:
   from secure_files import safe_save_file, list_safe_files
   
   # Para upload:
   uploaded_file = st.file_uploader("Subir archivo")
   if uploaded_file:
       result = safe_save_file(uploaded_file)
       if result["success"]:
           st.success(result["message"])
       else:
           st.error(result["message"])

5. OPCIONAL - INSTALAR python-magic PARA MEJOR DETECCIÓN:
   pip install python-magic
   # Luego descomenta las líneas marcadas en validate_mime_type()

CONFIGURACIONES RECOMENDADAS:
- Desarrollo: MAX_FILE_SIZE=1MB, permitir solo .txt y .json
- MVP: MAX_FILE_SIZE=2MB, tipos básicos de texto y PDF
- Producción: MAX_FILE_SIZE=5MB, agregar validaciones adicionales
- Enterprise: Antivirus integration, cloud scanning

MONITOREO Y MANTENIMIENTO:
- Revisar archivos en cuarentena regularmente
- Mantener log de archivos rechazados
- Actualizar SUSPICIOUS_KEYWORDS y malicious_patterns
- Considerar integración con VirusTotal API en v2

TESTING DE SEGURIDAD:
- Testear con archivos .exe renombrados a .txt
- Testear con nombres como "../../etc/passwd"
- Testear con archivos muy grandes
- Testear con contenido binario en archivos .txt
- Verificar que quarantine funciona correctamente

ALERTAS RECOMENDADAS:
- Email/Slack cuando archivo va a cuarentena
- Alerta por múltiples archivos sospechosos del mismo IP/sesión
- Log de todos los rechazos para análisis de patrones
"""