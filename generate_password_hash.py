#!/usr/bin/env python3
"""
Generador de hash de password para el sistema de autenticación
USAR SOLO UNA VEZ para generar el hash, luego ELIMINAR este archivo
"""
import hashlib
import getpass
import os

def generate_password_hash():
    """
    Genera hash SHA256 de password de forma segura
    OBSERVACIÓN: Este script debe ejecutarse localmente y luego borrarse
    """
    print("🔐 Generador de Hash de Password para AI Agent MVP")
    print("=" * 50)
    
    # OBSERVACIÓN: Usar getpass para ocultar la entrada de password
    try:
        password = getpass.getpass("Ingresa tu password seguro: ")
        
        if len(password) < 8:
            print("❌ Error: Password debe tener al menos 8 caracteres")
            return
        
        # Generar hash SHA256
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        print("\n✅ Hash generado exitosamente:")
        print("-" * 50)
        print(f"APP_PASSWORD_HASH={password_hash}")
        print("-" * 50)
        
        print("\n📝 PASOS SIGUIENTES:")
        print("1. COPIA el hash de arriba")
        print("2. AGRÉGALO a tu .env:")
        print("   APP_PASSWORD_HASH=el_hash_copiado")
        print("3. O en Streamlit Cloud Secrets:")
        print("   APP_PASSWORD_HASH = \"el_hash_copiado\"")
        print("4. ELIMINA este archivo generate_password_hash.py")
        print("5. En app.py, descomenta las líneas de autenticación")
        
        # OBSERVACIÓN: Guardar en archivo .env.example para referencia
        env_example_path = ".env.example"
        if os.path.exists(env_example_path):
            with open(env_example_path, "r") as f:
                content = f.read()
            
            if "APP_PASSWORD_HASH=" not in content:
                with open(env_example_path, "a") as f:
                    f.write(f"\n# Authentication\nAPP_PASSWORD_HASH=your_generated_hash_here\n")
                print("6. ✅ Agregado ejemplo a .env.example")
        
        print("\n⚠️  IMPORTANTE:")
        print("- NO compartas este hash en código público")
        print("- USA un password diferente al de otras cuentas")
        print("- ELIMINA este archivo después de usar")
        
    except KeyboardInterrupt:
        print("\n❌ Operación cancelada")
    except Exception as e:
        print(f"❌ Error: {str(e)}")

if __name__ == "__main__":
    # OBSERVACIÓN: Verificar que no estemos en un entorno de producción
    if os.getenv("STREAMLIT_SHARING") or os.getenv("HEROKU"):
        print("❌ ERROR: Este script no debe ejecutarse en producción")
        print("   Ejecuta localmente y agrega el hash a secrets")
        exit(1)
    
    generate_password_hash()
    
    # OBSERVACIÓN: Mostrar advertencia final
    print("\n" + "=" * 60)
    print("🚨 RECORDATORIO: ELIMINA este archivo después de usar")
    print("   rm generate_password_hash.py")
    print("=" * 60)