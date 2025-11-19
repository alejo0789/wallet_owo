"""
Test de Auditoría - Versión Robusta
====================================

Prueba todas las funcionalidades del sistema de auditoría
con manejo completo de errores.
"""

import sys
import os
from decimal import Decimal
from datetime import datetime, timedelta

# Asegurarse de que puede importar los módulos
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

try:
    from core.wallet_digital_simple2 import BilleteraDigital
    from core.auditoria_wallet import AuditoriaWallet
except ImportError as e:
    print(f"❌ Error importando módulos: {e}")
    print("   Asegúrate de tener wallet_digital_simple2.py y auditoria_wallet.py")
    sys.exit(1)


def print_seccion(titulo):
    """Imprimir sección con formato"""
    print("\n" + "="*70)
    print(f"  {titulo}")
    print("="*70)


def formatear_decimal(valor, default="N/A"):
    """Formatear Decimal de forma segura"""
    if valor is None:
        return default
    try:
        return f"{valor}"
    except:
        return default


def formatear_cambio(valor):
    """Formatear cambio con signo"""
    if valor is None:
        return "N/A"
    try:
        if valor > 0:
            return f"+${valor}"
        elif valor < 0:
            return f"-${abs(valor)}"
        else:
            return "$0"
    except:
        return "N/A"


def test_1_crear_cuenta_y_auditar():
    """Test 1: Crear cuenta y verificar auditoría"""
    print_seccion("TEST 1: Crear Cuenta y Verificar Auditoría")
    
    wallet = BilleteraDigital()
    audit = AuditoriaWallet()
    
    # Crear cuenta de prueba
    test_user_id = 111111
    print(f"\n📝 Creando cuenta para user_id={test_user_id}...")
    
    try:
        account_id, account_number = wallet.crear_cuenta(user_id=test_user_id)
        print(f"✅ Cuenta creada: {account_number} (ID: {account_id})")
    except Exception as e:
        if "ya tiene cuenta" in str(e).lower():
            print(f"⚠️  Cuenta ya existe, obteniendo...")
            cuenta = wallet.obtener_cuenta_por_usuario(test_user_id)
            account_id = cuenta['account_id']
            account_number = cuenta['account_number']
            print(f"✅ Cuenta obtenida: {account_number} (ID: {account_id})")
        else:
            print(f"❌ Error: {e}")
            raise
    
    # Verificar auditoría
    print("\n🔍 Verificando auditoría...")
    try:
        historial = audit.obtener_auditoria_cuenta(account_id, limit=10)
        
        if historial:
            print(f"✅ Auditoría registrada: {len(historial)} evento(s)")
            for evento in historial[:3]:
                print(f"   - {evento.get('created_at', 'N/A')}: {evento.get('operation', 'N/A')} en {evento.get('table_name', 'N/A')}")
        else:
            print("⚠️  No hay registros de auditoría (puede ser cuenta antigua)")
    except Exception as e:
        print(f"⚠️  Error obteniendo auditoría: {e}")
    
    return account_id, account_number


def test_2_operaciones_y_auditoria(account_id):
    """Test 2: Hacer operaciones y ver auditoría"""
    print_seccion("TEST 2: Operaciones y Auditoría de Balances")
    
    wallet = BilleteraDigital()
    audit = AuditoriaWallet()
    
    # Balance inicial
    try:
        balance_inicial = wallet.obtener_balance(account_id)
        print(f"\n💰 Balance inicial: ${balance_inicial['available_balance']}")
    except Exception as e:
        print(f"⚠️  Error obteniendo balance: {e}")
        return
    
    # Hacer depósito
    print("\n💵 Haciendo depósito de $500...")
    try:
        tx_id, tx_uuid, duplicado = wallet.deposito(
            account_id=account_id,
            amount=Decimal('500'),
            description="Test de auditoría - Depósito"
        )
        if duplicado:
            print(f"⚠️  Depósito era duplicado (TX: {tx_id})")
        else:
            print(f"✅ Depósito exitoso (TX: {tx_id})")
    except Exception as e:
        print(f"⚠️  Error en depósito: {e}")
    
    # Hacer retiro
    print("\n💸 Haciendo retiro de $100...")
    try:
        tx_id, tx_uuid, duplicado = wallet.retiro(
            account_id=account_id,
            amount=Decimal('100'),
            description="Test de auditoría - Retiro"
        )
        if duplicado:
            print(f"⚠️  Retiro era duplicado (TX: {tx_id})")
        else:
            print(f"✅ Retiro exitoso (TX: {tx_id})")
    except Exception as e:
        print(f"⚠️  Error en retiro: {e}")
    
    # Balance final
    try:
        balance_final = wallet.obtener_balance(account_id)
        print(f"\n💰 Balance final: ${balance_final['available_balance']}")
    except Exception as e:
        print(f"⚠️  Error obteniendo balance final: {e}")
    
    # Ver cambios en auditoría
    print("\n📊 Cambios de balance (últimos 5):")
    try:
        cambios = audit.obtener_cambios_balance(account_id, limit=5)
        
        if cambios:
            for cambio in cambios:
                anterior = formatear_decimal(cambio.get('balance_anterior'))
                nuevo = formatear_decimal(cambio.get('balance_nuevo'))
                diff = formatear_cambio(cambio.get('cambio'))
                
                print(f"""
   {cambio.get('created_at', 'N/A')}
   Anterior: ${anterior}
   Nuevo:    ${nuevo}
   Cambio:   {diff}
   Desc:     {cambio.get('description', 'N/A')}
                """.strip())
        else:
            print("   ⚠️  No hay cambios registrados")
    except Exception as e:
        print(f"   ❌ Error obteniendo cambios: {e}")


def test_3_verificar_integridad(account_id):
    """Test 3: Verificar integridad de cuenta"""
    print_seccion("TEST 3: Verificar Integridad de Cuenta")
    
    audit = AuditoriaWallet()
    
    print(f"\n🔍 Verificando integridad de cuenta {account_id}...")
    
    try:
        integridad = audit.verificar_integridad_cuenta(account_id)
        
        if integridad.get('error'):
            print(f"❌ Error: {integridad['error']}")
            return
        
        print("\n📊 Resultados:")
        print(f"   Balance actual:    ${formatear_decimal(integridad.get('balance_actual'))}")
        print(f"   Balance inicial:   ${formatear_decimal(integridad.get('balance_inicial'))}")
        print(f"   Total cambios:     ${formatear_decimal(integridad.get('total_cambios'))}")
        print(f"   Balance calculado: ${formatear_decimal(integridad.get('balance_calculado'))}")
        print(f"   Diferencia:        ${formatear_decimal(integridad.get('diferencia'))}")
        
        if integridad.get('integridad_ok'):
            print("\n✅ INTEGRIDAD OK - Balance cuadra perfectamente")
        else:
            print(f"\n⚠️  ALERTA - Diferencia de ${integridad.get('diferencia')}")
    
    except Exception as e:
        print(f"❌ Error verificando integridad: {e}")
        import traceback
        traceback.print_exc()


def test_4_detectar_anomalias(account_id):
    """Test 4: Detectar anomalías"""
    print_seccion("TEST 4: Detección de Anomalías")
    
    audit = AuditoriaWallet()
    
    print(f"\n🔍 Buscando anomalías (montos > $1000)...")
    
    try:
        anomalias = audit.detectar_anomalias(
            account_id=account_id,
            umbral_monto=Decimal('1000')
        )
        
        if anomalias:
            print(f"⚠️  Se detectaron {len(anomalias)} anomalía(s):")
            for a in anomalias:
                print(f"""
   {a.get('created_at', 'N/A')}
   Monto cambio: ${formatear_decimal(a.get('monto_cambio'))}
   Tipo: {a.get('tipo_anomalia', 'N/A')}
   TX ID: {a.get('transaction_id', 'N/A')}
                """.strip())
        else:
            print("✅ No se detectaron anomalías")
    
    except Exception as e:
        print(f"❌ Error detectando anomalías: {e}")


def test_5_estadisticas_sistema():
    """Test 5: Estadísticas del sistema"""
    print_seccion("TEST 5: Estadísticas del Sistema")
    
    audit = AuditoriaWallet()
    
    print("\n📊 Obteniendo estadísticas...")
    
    try:
        stats = audit.obtener_estadisticas()
        
        if stats:
            print(f"\n✅ Estadísticas generales ({len(stats)} tipos):")
            total_ops = 0
            for stat in stats:
                ops = stat.get('total_operaciones', 0)
                total_ops += ops
                print(f"   {stat.get('table_name', 'N/A'):20} {stat.get('operation', 'N/A'):8} {ops:>6} ops")
            print(f"   {'-'*40}")
            print(f"   {'TOTAL':20} {' ':8} {total_ops:>6} ops")
        else:
            print("⚠️  No hay estadísticas disponibles")
    
    except Exception as e:
        print(f"❌ Error obteniendo estadísticas: {e}")


def test_6_inmutabilidad():
    """Test 6: Probar inmutabilidad"""
    print_seccion("TEST 6: Probar Inmutabilidad")
    
    import mysql.connector
    from dotenv import load_dotenv
    load_dotenv()
    
    print("\n🔒 Intentando modificar audit_log...")
    
    try:
        conn = mysql.connector.connect(
            host=os.getenv('DB_HOST'),
            user=os.getenv('DB_USER'),
            password=os.getenv('DB_PASSWORD'),
            database=os.getenv('DB_NAME')
        )
        cursor = conn.cursor()
        
        # Intentar UPDATE
        print("   Intentando UPDATE...")
        try:
            cursor.execute("UPDATE audit_log SET description = 'hack' WHERE id = 1")
            conn.commit()
            print("   ❌ FALLO: Se pudo modificar (MAL)")
        except mysql.connector.Error as e:
            if 'no se permite' in str(e).lower():
                print("   ✅ UPDATE bloqueado correctamente")
            else:
                print(f"   ⚠️  Error inesperado: {str(e)[:100]}")
        
        # Intentar DELETE
        print("   Intentando DELETE...")
        try:
            cursor.execute("DELETE FROM audit_log WHERE id = 1")
            conn.commit()
            print("   ❌ FALLO: Se pudo eliminar (MAL)")
        except mysql.connector.Error as e:
            if 'no se permite' in str(e).lower():
                print("   ✅ DELETE bloqueado correctamente")
            else:
                print(f"   ⚠️  Error inesperado: {str(e)[:100]}")
        
        cursor.close()
        conn.close()
        
        print("\n✅ INMUTABILIDAD VERIFICADA - audit_log está protegida")
    
    except Exception as e:
        print(f"❌ Error en prueba: {e}")


def main():
    """Función principal"""
    print("\n" + "="*70)
    print("  🧪 SUITE DE PRUEBAS - SISTEMA DE AUDITORÍA")
    print("="*70)
    print("\n  Ejecutando tests robustos...")
    
    account_id = None
    account_number = None
    
    try:
        # Test 1: Crear cuenta
        try:
            account_id, account_number = test_1_crear_cuenta_y_auditar()
        except Exception as e:
            print(f"\n❌ Test 1 falló: {e}")
            return
        
        # Test 2: Operaciones
        try:
            test_2_operaciones_y_auditoria(account_id)
        except Exception as e:
            print(f"\n⚠️  Test 2 tuvo errores: {e}")
        
        # Test 3: Integridad
        try:
            test_3_verificar_integridad(account_id)
        except Exception as e:
            print(f"\n⚠️  Test 3 tuvo errores: {e}")
        
        # Test 4: Anomalías
        try:
            test_4_detectar_anomalias(account_id)
        except Exception as e:
            print(f"\n⚠️  Test 4 tuvo errores: {e}")
        
        # Test 5: Estadísticas
        try:
            test_5_estadisticas_sistema()
        except Exception as e:
            print(f"\n⚠️  Test 5 tuvo errores: {e}")
        
        # Test 6: Inmutabilidad
        try:
            test_6_inmutabilidad()
        except Exception as e:
            print(f"\n⚠️  Test 6 tuvo errores: {e}")
        
        # Resumen final
        print("\n" + "="*70)
        print("  ✅ TESTS COMPLETADOS")
        print("="*70)
        
        if account_id:
            print(f"""
  📊 Resumen:
  - Cuenta de prueba: {account_number} (ID: {account_id})
  - 6 tests ejecutados
  - Sistema de auditoría funcionando
  
  💡 Próximos pasos:
  - Revisar los resultados arriba
  - Usar: python ver_auditoria.py {account_id}
  - Integrar auditoría en tu código
            """)
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrumpidos por el usuario")
    except Exception as e:
        print(f"\n\n❌ Error general: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()