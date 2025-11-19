"""
SCRIPT: Exportar Stored Procedures de MySQL
Usa la misma configuración de tu wallet_digital.py
"""

import mysql.connector
from datetime import datetime
import sys

# ═══════════════════════════════════════════════════════════════
# CONFIGURACIÓN
# ═══════════════════════════════════════════════════════════════

DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': '',  # Pon tu password aquí o pásalo por argumento
    'database': 'wallet_digital'
}


# ═══════════════════════════════════════════════════════════════
# FUNCIONES
# ═══════════════════════════════════════════════════════════════

def exportar_procedures(password='', output_file=None):
    """
    Exporta todos los stored procedures de la base de datos
    
    Args:
        password: Password de MySQL
        output_file: Nombre del archivo de salida (opcional)
    """
    
    # Configurar password
    config = DB_CONFIG.copy()
    if password:
        config['password'] = password
    
    # Nombre del archivo de salida
    if not output_file:
        fecha = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        output_file = f'procedures_export_{fecha}.sql'
    
    print("═" * 70)
    print("EXPORTANDO STORED PROCEDURES")
    print("═" * 70)
    print(f"Base de datos: {config['database']}")
    print(f"Archivo salida: {output_file}")
    print()
    
    try:
        # Conectar a MySQL
        print("Conectando a MySQL...")
        conn = mysql.connector.connect(**config)
        cursor = conn.cursor()
        
        # Obtener lista de procedures
        print("Obteniendo lista de procedures...")
        cursor.execute("""
            SELECT ROUTINE_NAME 
            FROM information_schema.ROUTINES 
            WHERE ROUTINE_SCHEMA = %s
              AND ROUTINE_TYPE = 'PROCEDURE'
            ORDER BY ROUTINE_NAME
        """, (config['database'],))
        
        procedures = [row[0] for row in cursor.fetchall()]
        
        if not procedures:
            print("❌ No se encontraron procedures en la base de datos")
            return
        
        print(f"✅ Encontrados {len(procedures)} procedures:")
        for proc in procedures:
            print(f"   - {proc}")
        print()
        
        # Construir archivo SQL
        output = []
        output.append("-- " + "═" * 66)
        output.append("-- STORED PROCEDURES - wallet_digital")
        output.append(f"-- Exportado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        output.append("-- " + "═" * 66)
        output.append("")
        output.append("USE wallet_digital;")
        output.append("")
        output.append("DELIMITER //")
        output.append("")
        
        # Exportar cada procedure
        for i, proc_name in enumerate(procedures, 1):
            print(f"[{i}/{len(procedures)}] Exportando: {proc_name}...")
            
            try:
                cursor.execute(f"SHOW CREATE PROCEDURE `{proc_name}`")
                result = cursor.fetchone()
                
                if result:
                    create_statement = result[2]  # CREATE PROCEDURE está en columna 3
                    
                    output.append("")
                    output.append("-- " + "═" * 66)
                    output.append(f"-- PROCEDURE: {proc_name}")
                    output.append("-- " + "═" * 66)
                    output.append(f"DROP PROCEDURE IF EXISTS `{proc_name}`//")
                    output.append("")
                    output.append(create_statement + "//")
                    output.append("")
                else:
                    print(f"   ⚠️  No se pudo obtener el código de {proc_name}")
                    
            except mysql.connector.Error as e:
                print(f"   ❌ Error al exportar {proc_name}: {e}")
        
        output.append("DELIMITER ;")
        output.append("")
        output.append("-- " + "═" * 66)
        output.append(f"-- FIN - {len(procedures)} procedures exportados")
        output.append("-- " + "═" * 66)
        
        # Guardar a archivo
        print()
        print("Guardando archivo...")
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(output))
        
        print()
        print("═" * 70)
        print("✅ EXPORTACIÓN EXITOSA")
        print("═" * 70)
        print(f"📄 Archivo: {output_file}")
        print(f"📊 Procedures: {len(procedures)}")
        print()
        print("Para importar después:")
        print(f"   mysql -u root -p wallet_digital < {output_file}")
        print()
        
        cursor.close()
        conn.close()
        
        return output_file
        
    except mysql.connector.Error as e:
        print()
        print("❌ ERROR DE MYSQL:")
        print(f"   {e}")
        print()
        if e.errno == 1045:
            print("💡 Solución: Verifica tu password")
        elif e.errno == 2003:
            print("💡 Solución: Verifica que MySQL esté corriendo")
        return None
        
    except Exception as e:
        print()
        print("❌ ERROR:")
        print(f"   {e}")
        return None


def exportar_functions(password='', output_file=None):
    """Exporta stored functions (si tienes)"""
    config = DB_CONFIG.copy()
    if password:
        config['password'] = password
    
    if not output_file:
        fecha = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        output_file = f'functions_export_{fecha}.sql'
    
    try:
        conn = mysql.connector.connect(**config)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT ROUTINE_NAME 
            FROM information_schema.ROUTINES 
            WHERE ROUTINE_SCHEMA = %s
              AND ROUTINE_TYPE = 'FUNCTION'
            ORDER BY ROUTINE_NAME
        """, (config['database'],))
        
        functions = [row[0] for row in cursor.fetchall()]
        
        if not functions:
            print("ℹ️  No se encontraron functions")
            return None
        
        print(f"Exportando {len(functions)} functions...")
        
        output = []
        output.append("DELIMITER //\n")
        
        for func_name in functions:
            cursor.execute(f"SHOW CREATE FUNCTION `{func_name}`")
            result = cursor.fetchone()
            if result:
                output.append(f"DROP FUNCTION IF EXISTS `{func_name}`//\n")
                output.append(result[2] + "//\n\n")
        
        output.append("DELIMITER ;")
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(output))
        
        print(f"✅ Functions exportadas a: {output_file}")
        
        cursor.close()
        conn.close()
        
        return output_file
        
    except mysql.connector.Error as e:
        print(f"Error: {e}")
        return None


# ═══════════════════════════════════════════════════════════════
# EJECUCIÓN
# ═══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print()
    
    # Obtener password del usuario
    if len(sys.argv) > 1:
        password = sys.argv[1]
    else:
        password = input("Password de MySQL: ")
    
    print()
    
    # Exportar procedures
    resultado = exportar_procedures(password=password)
    
    if resultado:
        print()
        respuesta = input("¿Exportar también functions? (s/n): ")
        if respuesta.lower() == 's':
            exportar_functions(password=password)
    
    print()
    print("Presiona ENTER para salir...")
    input()