#!/usr/bin/env python
"""
Script para ejecutar la API REST
Ejecutar desde la raíz del proyecto: python run_api.py
"""

import sys
import os
from pathlib import Path

# Asegurar que estamos en el directorio correcto
PROJECT_ROOT = Path(__file__).resolve().parent
os.chdir(PROJECT_ROOT)

# Agregar raíz al path (por si acaso)
sys.path.insert(0, str(PROJECT_ROOT))

print("=" * 60)
print("🚀 INICIANDO API DE BILLETERA DIGITAL")
print("=" * 60)
print(f"\n📁 Directorio: {PROJECT_ROOT}")
print(f"🐍 Python: {sys.version.split()[0]}")

# Importar y ejecutar
try:
    from api.wallet_api import app
    import uvicorn
    
    print("\n📝 Documentación disponible en:")
    print("   http://localhost:8000/docs  (Swagger UI)")
    print("   http://localhost:8000/redoc (ReDoc)")
    print("\n✅ Health check:")
    print("   http://localhost:8000/health")
    print("\n" + "=" * 60 + "\n")
    
    uvicorn.run(
        "api.wallet_api:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
    
except ImportError as e:
    print(f"\n❌ Error de importación: {e}")
    print("\n💡 Soluciones:")
    print("   1. Verifica que existan los archivos __init__.py:")
    print("      - Core/__init__.py")
    print("      - Api/__init__.py")
    print("   2. Instala dependencias:")
    print("      pip install fastapi uvicorn")
    print("   3. Verifica estructura de carpetas")
    sys.exit(1)
except Exception as e:
    print(f"\n❌ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)