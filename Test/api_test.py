"""
SCRIPT DE PRUEBA PARA LA API
Prueba todos los endpoints de forma secuencial
"""

import requests
import json
from decimal import Decimal # Importar Decimal para precisión
import uuid


# URL base de la API
BASE_URL = "http://localhost:8000"


def print_response(title, response):
    """Imprimir respuesta de forma bonita"""
    print("\n" + "="*60)
    print(f"{title}")
    print("="*60)
    print(f"Status: {response.status_code}")
    print(f"Response:")
    print(json.dumps(response.json(), indent=2, ensure_ascii=False))


def test_api():
    """Ejecutar todos los tests de la API"""
    
    print("\n" + "╔" + "═"*58 + "╗")
    print("║" + " "*15 + "TEST DE API - BILLETERA" + " "*19 + "║")
    print("╚" + "═"*58 + "╝")
    
    try:
        # 1. Health Check
        print("\n1️⃣  HEALTH CHECK")
        response = requests.get(f"{BASE_URL}/health")
        print_response("Health Check", response)
        assert response.status_code == 200, "Health check falló"
        
        # 2. Crear Usuario 1 (Alice)
        print("\n2️⃣  CREAR USUARIO (ALICE)")
        alice_data = {
            "email": f"alice_{uuid.uuid4().hex[:8]}@test.com",
            "full_name": "Alice Test",
            "phone": "+573001111111"
        }
        response = requests.post(f"{BASE_URL}/users", json=alice_data)
        print_response("Crear Usuario - Alice", response)
        assert response.status_code == 201, "Error creando Alice"
        
        alice = response.json()
        alice_account_id = alice['account_id']
        
        # 3. Crear Usuario 2 (Bob)
        print("\n3️⃣  CREAR USUARIO (BOB)")
        bob_data = {
            "email": f"bob_{uuid.uuid4().hex[:8]}@test.com",
            "full_name": "Bob Test",
            "phone": "+573002222222"
        }
        response = requests.post(f"{BASE_URL}/users", json=bob_data)
        print_response("Crear Usuario - Bob", response)
        assert response.status_code == 201, "Error creando Bob"
        
        bob = response.json()
        bob_account_id = bob['account_id']
        
        # 4. Verificar balance inicial (debe ser 0)
        print("\n4️⃣  VERIFICAR BALANCE INICIAL")
        response = requests.get(f"{BASE_URL}/accounts/{alice_account_id}/balance")
        print_response(f"Balance de Alice (Cuenta {alice_account_id})", response)
        assert response.status_code == 200, "Error obteniendo balance"
        # Mantener la aserción de cadena precisa:
        assert response.json()['available_balance'] == "0.0000", "Balance inicial debe ser 0.0000"
        
        # 5. Depositar fondos
        print("\n5️⃣  DEPOSITAR FONDOS A ALICE")
        idempotency_key_deposit = f"deposit-{uuid.uuid4()}"
        deposit_data = {
            "account_id": alice_account_id,
            "amount": 1000.00,
            "description": "Depósito inicial de prueba",
            # 🆕 Restaurado: idempotency_key en el cuerpo JSON
            "idempotency_key": idempotency_key_deposit
        }
        # ❌ REMOVIDO: headers = {"X-Idempotency-Key": idempotency_key_deposit}
        response = requests.post(f"{BASE_URL}/transactions/deposit", json=deposit_data)
        print_response("Depósito", response)
        assert response.status_code == 201, "Error en depósito"
        assert not response.json()['is_duplicate'], "No debería ser duplicado"
        
        # 6. Verificar balance después del depósito
        print("\n6️⃣  VERIFICAR BALANCE DESPUÉS DEL DEPÓSITO")
        response = requests.get(f"{BASE_URL}/accounts/{alice_account_id}/balance")
        print_response("Balance actualizado de Alice", response)
        
        # 🆕 Corregido: Usar Decimal para la comparación numérica
        actual_balance = Decimal(response.json()['available_balance'])
        expected_balance = Decimal('1000.0000')
        assert actual_balance == expected_balance, f"Balance debe ser {expected_balance}"
        
        # 7. Probar idempotencia (repetir mismo depósito)
        print("\n7️⃣  PROBAR IDEMPOTENCIA (REPETIR DEPÓSITO)")
        # 🆕 Reusar el mismo JSON data (con el mismo idempotency_key)
        response = requests.post(f"{BASE_URL}/transactions/deposit", json=deposit_data)
        print_response("Depósito Duplicado", response)
        assert response.status_code == 201, "Debe retornar 201 incluso si es duplicado"
        assert response.json()['is_duplicate'], "Debe detectar duplicado"
        
        # Verificar que balance no cambió
        response = requests.get(f"{BASE_URL}/accounts/{alice_account_id}/balance")
        actual_balance = Decimal(response.json()['available_balance'])
        assert actual_balance == expected_balance, f"Balance debe seguir en {expected_balance}"
        print("   ✅ Idempotencia funcionando: balance no cambió")
        
        # 8. Hacer transferencia
        print("\n8️⃣  TRANSFERENCIA DE ALICE A BOB")
        idempotency_key_transfer = f"transfer-{uuid.uuid4()}"
        transfer_data = {
            "from_account_id": alice_account_id,
            "to_account_id": bob_account_id,
            "amount": 300.00,
            "description": "Pago de prueba",
            # 🆕 Restaurado: idempotency_key en el cuerpo JSON
            "idempotency_key": idempotency_key_transfer
        }
        response = requests.post(f"{BASE_URL}/transactions/transfer", json=transfer_data)
        print_response("Transferencia", response)
        assert response.status_code == 201, "Error en transferencia"
        
        # 9. Verificar balances finales
        print("\n9️⃣  VERIFICAR BALANCES FINALES")
        
        # ALICE (1000 - 300 = 700)
        response = requests.get(f"{BASE_URL}/accounts/{alice_account_id}/balance")
        alice_final = Decimal(response.json()['available_balance'])
        expected_alice = Decimal('700.0000')
        print(f"Alice: ${alice_final} (esperado: ${expected_alice})")
        assert alice_final == expected_alice, f"Alice debe tener ${expected_alice}"
        
        # BOB (0 + 300 = 300)
        response = requests.get(f"{BASE_URL}/accounts/{bob_account_id}/balance")
        bob_final = Decimal(response.json()['available_balance'])
        expected_bob = Decimal('300.0000')
        print(f"Bob:   ${bob_final} (esperado: ${expected_bob})")
        assert bob_final == expected_bob, f"Bob debe tener ${expected_bob}"
        
        # 10. Obtener estado de cuenta
        print("\n🔟 OBTENER ESTADO DE CUENTA DE ALICE")
        response = requests.get(
            f"{BASE_URL}/accounts/{alice_account_id}/statement?limit=5"
        )
        print_response("Estado de Cuenta", response)
        assert response.status_code == 200, "Error obteniendo estado de cuenta"
        
        # 11. Intentar retiro con fondos insuficientes
        print("\n1️⃣1️⃣  INTENTAR RETIRO CON FONDOS INSUFICIENTES")
        withdraw_data_fail = {
            "account_id": alice_account_id,
            "amount": 10000.00, # Más de lo que tiene
            "description": "Retiro imposible"
        }
        response = requests.post(f"{BASE_URL}/transactions/withdraw", json=withdraw_data_fail)
        print_response("Retiro con fondos insuficientes (debe fallar)", response)
        assert response.status_code == 400, "Debe fallar con 400"
        assert "insuficiente" in response.json()['detail'].lower(), "Debe indicar saldo insuficiente"
        
        # 12. Retiro exitoso
        print("\n1️⃣2️⃣  RETIRO EXITOSO")
        idempotency_key_withdraw = f"withdraw-{uuid.uuid4()}"
        withdraw_data = {
            "account_id": alice_account_id,
            "amount": 200.00,
            "description": "Retiro válido",
            # 🆕 Restaurado: idempotency_key en el cuerpo JSON
            "idempotency_key": idempotency_key_withdraw
        }
        response = requests.post(f"{BASE_URL}/transactions/withdraw", json=withdraw_data)
        print_response("Retiro", response)
        assert response.status_code == 201, "Error en retiro"
        
        # Verificar balance final (700 - 200 = 500)
        response = requests.get(f"{BASE_URL}/accounts/{alice_account_id}/balance")
        alice_final_post_withdraw = Decimal(response.json()['available_balance'])
        expected_alice_post_withdraw = Decimal('500.0000')
        assert alice_final_post_withdraw == expected_alice_post_withdraw, f"Alice debe tener ${expected_alice_post_withdraw} después del retiro"
        
        # 13. Verificar balance del sistema (La prueba clave de contabilidad)
        print("\n1️⃣3️⃣  VERIFICAR BALANCE DEL SISTEMA")
        response = requests.get(f"{BASE_URL}/admin/system-balance")
        print_response("Balance del Sistema", response)
        assert response.status_code == 200, "Error verificando sistema"
        assert response.json()['is_balanced'], "Sistema debe estar balanceado (Débitos = Créditos)"
        
        # RESUMEN
        print("\n" + "="*60)
        print("🎉 ¡TODOS LOS TESTS PASARON!")
        print("="*60)
        print("\n✅ API funcionando correctamente:")
        print("   ✓ Creación de usuarios")
        print("   ✓ Depósitos con idempotencia (usando cuerpo JSON)")
        print("   ✓ Transferencias")
        print("   ✓ Retiros")
        print("   ✓ Validación de fondos insuficientes")
        print("   ✓ Balance del sistema correcto (Partida Doble)")
        print("\n" + "="*60)
        
    except AssertionError as e:
        print(f"\n❌ TEST FALLÓ: {e}")
        return False
    except requests.exceptions.ConnectionError:
        print("\n❌ ERROR: No se pudo conectar a la API")
        print("   ¿Está la API corriendo en http://localhost:8000?")
        print("   Ejecuta: python api_simple.py")
        return False
    except Exception as e:
        print(f"\n❌ ERROR INESPERADO: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True


if __name__ == "__main__":
    success = test_api()
    exit(0 if success else 1)