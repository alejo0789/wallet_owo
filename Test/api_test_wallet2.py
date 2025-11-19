"""
SCRIPT DE PRUEBA ACTUALIZADO PARA LA API V2 (INTEGRACIÓN external_user_id)
Prueba los nuevos endpoints de integración y transacciones
usando account_id y external_user_id.
"""

import requests
import json
from decimal import Decimal
import uuid

# URL base de la API
BASE_URL = "http://localhost:8000"

# Datos de prueba fijos para simular usuarios del sistema padre
# Los IDs deben ser convertibles a entero, por ejemplo, "user_12345"
ALICE_EXTERNAL_ID = "parent_user_9001"
BOB_EXTERNAL_ID = "parent_user_9002"

def print_response(title, response):
    """Imprimir respuesta de forma bonita"""
    print("\n" + "="*60)
    print(f"{title}")
    print("="*60)
    print(f"Status: {response.status_code}")
    try:
        print(f"Response:")
        print(json.dumps(response.json(), indent=2, ensure_ascii=False))
    except json.JSONDecodeError:
        print(f"Response Body: {response.text}")


def test_api():
    """Ejecutar todos los tests de la API de Billetera Digital V2"""
    
    print("\n" + "╔" + "═"*58 + "╗")
    print("║" + " "*12 + "TEST DE API - BILLETERA V2" + " "*17 + "║")
    print("╚" + "═"*58 + "╝")
    
    # Variables para almacenar los IDs internos
    alice_account_id = None
    bob_account_id = None
    
    try:
        # 1. Health Check
        print("\n1️⃣  HEALTH CHECK")
        response = requests.get(f"{BASE_URL}/health")
        print_response("Health Check", response)
        assert response.status_code == 200, "Health check falló"
        
        # --- ENDPOINTS DE INTEGRACIÓN (CREACIÓN) ---
        
        # 2. Crear Cuenta 1 (Alice) usando external_user_id
        print(f"\n2️⃣  CREAR CUENTA (ALICE) - POST /wallet/accounts")
        alice_create_data = {
            "external_user_id": ALICE_EXTERNAL_ID,
            "user_email": "alice.v2@test.com"
        }
        response = requests.post(f"{BASE_URL}/wallet/accounts", json=alice_create_data)
        print_response(f"Crear Cuenta - Alice ({ALICE_EXTERNAL_ID})", response)
        assert response.status_code == 201, "Error creando Alice"
        assert response.json()['was_created'] is True, "Alice no se creó como nueva"
        
        alice_account_id = response.json()['account_id']
        print(f"   ✅ Alice creada. account_id: {alice_account_id}")
        
        # 3. Crear Cuenta 2 (Bob) usando obtener-o-crear
        print(f"\n3️⃣  CREAR CUENTA (BOB) - POST /wallet/accounts/get-or-create")
        bob_create_data = {
            "external_user_id": BOB_EXTERNAL_ID,
            "user_email": "bob.v2@test.com"
        }
        response = requests.post(f"{BASE_URL}/wallet/accounts/get-or-create", json=bob_create_data)
        print_response(f"Obtener o Crear Cuenta - Bob ({BOB_EXTERNAL_ID})", response)
        assert response.status_code == 200, "Error obteniendo/creando Bob"
        assert response.json()['was_created'] is True, "Bob no se creó como nueva"
        
        bob_account_id = response.json()['account_id']
        print(f"   ✅ Bob creada. account_id: {bob_account_id}")
        
        # 4. Probar idempotencia de la creación de cuenta (Alice ya existe)
        print(f"\n4️⃣  PROBAR IDEMPOTENCIA (ALICE) - POST /wallet/accounts")
        response = requests.post(f"{BASE_URL}/wallet/accounts", json=alice_create_data)
        print_response("Crear Cuenta - Alice (Duplicada)", response)
        assert response.status_code == 201, "Debe retornar 201 incluso si es duplicada"
        assert response.json()['was_created'] is False, "Debe indicar que ya existía"
        assert response.json()['account_id'] == alice_account_id, "ID de cuenta debe coincidir"
        
        # 5. Obtener información de cuenta por external_user_id
        print(f"\n5️⃣  OBTENER INFO CUENTA POR EXTERNAL ID (ALICE) - GET /wallet/accounts/by-user/...")
        response = requests.get(f"{BASE_URL}/wallet/accounts/by-user/{ALICE_EXTERNAL_ID}")
        print_response("Info Cuenta Alice", response)
        assert response.status_code == 200, "Error obteniendo info de cuenta por external ID"
        assert response.json()['external_user_id'] == ALICE_EXTERNAL_ID
        assert response.json()['account_id'] == alice_account_id

        # 6. Obtener balance inicial por external_user_id (debe ser 0)
        print(f"\n6️⃣  VERIFICAR BALANCE INICIAL POR EXTERNAL ID")
        response = requests.get(f"{BASE_URL}/wallet/balance/{ALICE_EXTERNAL_ID}")
        print_response(f"Balance de Alice ({ALICE_EXTERNAL_ID})", response)
        assert response.status_code == 200, "Error obteniendo balance por external ID"
        assert Decimal(response.json()['available_balance']) == Decimal('0.0000')

        # --- ENDPOINTS DE TRANSACCIONES (DEPOSITAR) ---

        # 7. Depositar fondos a Alice usando external_user_id
        print("\n7️⃣  DEPOSITAR FONDOS A ALICE (USANDO EXTERNAL ID)")
        idempotency_key_deposit = f"deposit-{uuid.uuid4()}"
        deposit_data_alice = {
            "external_user_id": ALICE_EXTERNAL_ID, # Usando external_user_id
            "amount": 1000.00,
            "description": "Depósito inicial de prueba",
            "idempotency_key": idempotency_key_deposit
        }
        response = requests.post(f"{BASE_URL}/transactions/deposit", json=deposit_data_alice)
        print_response("Depósito Alice por External ID", response)
        assert response.status_code == 201, "Error en depósito"
        
        # 8. Verificar balance después del depósito (Usando account_id)
        print("\n8️⃣  VERIFICAR BALANCE DESPUÉS DEL DEPÓSITO (USANDO ACCOUNT ID)")
        response = requests.get(f"{BASE_URL}/accounts/{alice_account_id}/balance")
        alice_balance_post_deposit = Decimal(response.json()['available_balance'])
        expected_balance = Decimal('1000.0000')
        assert alice_balance_post_deposit == expected_balance, f"Balance debe ser {expected_balance}"
        print(f"   ✅ Balance Alice: ${alice_balance_post_deposit}")

        # --- ENDPOINTS DE TRANSACCIONES (TRANSFERENCIA) ---

        # 9. Transferencia de Alice a Bob (Alice usa external_id, Bob usa account_id)
        print("\n9️⃣  TRANSFERENCIA DE ALICE A BOB (Mixto)")
        idempotency_key_transfer = f"transfer-{uuid.uuid4()}"
        transfer_data = {
            "from_external_user_id": ALICE_EXTERNAL_ID, # Alice usa external ID
            "to_account_id": bob_account_id,           # Bob usa account ID
            "amount": 300.00,
            "description": "Pago de prueba mixto",
            "idempotency_key": idempotency_key_transfer
        }
        response = requests.post(f"{BASE_URL}/transactions/transfer", json=transfer_data)
        print_response("Transferencia Mixta", response)
        assert response.status_code == 201, "Error en transferencia"
        
        # 10. Verificar balances después de transferencia
        print("\n🔟 VERIFICAR BALANCES FINALES")
        
        # ALICE (1000 - 300 = 700) - Usando external_user_id
        response = requests.get(f"{BASE_URL}/wallet/balance/{ALICE_EXTERNAL_ID}")
        alice_final = Decimal(response.json()['available_balance'])
        expected_alice = Decimal('700.0000')
        print(f"   Alice: ${alice_final} (esperado: ${expected_alice})")
        assert alice_final == expected_alice, f"Alice debe tener ${expected_alice}"
        
        # BOB (0 + 300 = 300) - Usando account_id
        response = requests.get(f"{BASE_URL}/accounts/{bob_account_id}/balance")
        bob_final = Decimal(response.json()['available_balance'])
        expected_bob = Decimal('300.0000')
        print(f"   Bob:   ${bob_final} (esperado: ${expected_bob})")
        assert bob_final == expected_bob, f"Bob debe tener ${expected_bob}"

        # --- ENDPOINTS DE TRANSACCIONES (RETIRO) ---

        # 11. Intentar retiro con fondos insuficientes (usando account_id)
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
        
        # 12. Retiro exitoso (usando external_user_id)
        print("\n1️⃣2️⃣  RETIRO EXITOSO (USANDO EXTERNAL ID)")
        idempotency_key_withdraw = f"withdraw-{uuid.uuid4()}"
        withdraw_data = {
            "external_user_id": ALICE_EXTERNAL_ID, # Usando external_user_id
            "amount": 200.00,
            "description": "Retiro válido",
            "idempotency_key": idempotency_key_withdraw
        }
        response = requests.post(f"{BASE_URL}/transactions/withdraw", json=withdraw_data)
        print_response("Retiro por External ID", response)
        assert response.status_code == 201, "Error en retiro"
        
        # Verificar balance final (700 - 200 = 500) - Usando account_id
        response = requests.get(f"{BASE_URL}/accounts/{alice_account_id}/balance")
        alice_final_post_withdraw = Decimal(response.json()['available_balance'])
        expected_alice_post_withdraw = Decimal('500.0000')
        assert alice_final_post_withdraw == expected_alice_post_withdraw, f"Alice debe tener ${expected_alice_post_withdraw} después del retiro"
        print(f"   ✅ Balance Alice final: ${alice_final_post_withdraw}")

        # --- ENDPOINTS DE ESTADO Y ADMIN ---
        
        # 13. Obtener estado de cuenta por external_user_id
        
        # 15. Verificar balance del sistema
        print("\n1️⃣5️⃣  VERIFICAR BALANCE DEL SISTEMA (Partida Doble)")
        response = requests.get(f"{BASE_URL}/admin/system-balance")
        print_response("Balance del Sistema", response)
        assert response.status_code == 200, "Error verificando sistema"
        assert response.json()['is_balanced'], "Sistema debe estar balanceado (Débitos = Créditos)"
        assert response.json()['difference'] == 0.0, "La diferencia debe ser cero"
        
        # --- ENDPOINTS DE INTEGRACIÓN (BULK) ---
        
        # 16. Crear cuentas en batch (una nueva, una existente)
        print("\n1️⃣6️⃣  CREAR CUENTAS EN BATCH - POST /wallet/accounts/bulk")
        new_user_external_id = "parent_user_9999"
        bulk_data = {
            "users": [
                {"external_user_id": ALICE_EXTERNAL_ID},         # Existente
                {"external_user_id": new_user_external_id},      # Nueva
                {"external_user_id": "malformed_user_id"}        # Error
            ]
        }
        response = requests.post(f"{BASE_URL}/wallet/accounts/bulk", json=bulk_data)
        print_response("Creación en Batch", response)
        assert response.status_code == 200, "Error en bulk creation"
        assert response.json()['total_requested'] == 3
        assert response.json()['created'] == 1 # El usuario nuevo
        assert response.json()['already_existed'] == 1 # Alice
        assert response.json()['errors'] == 1 # El usuario mal formado
        
        print("\n" + "="*60)
        print("🎉 ¡TODOS LOS TESTS DE LA V2 PASARON!")
        print("="*60)
        
    except AssertionError as e:
        print(f"\n❌ TEST FALLÓ: {e}")
        return False
    except requests.exceptions.ConnectionError:
        print("\n❌ ERROR: No se pudo conectar a la API")
        print("   ¿Está la API corriendo en http://localhost:8000?")
        print("   Ejecuta: python -m uvicorn wallet_api:app --reload")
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