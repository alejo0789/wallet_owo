"""
PRUEBAS DE CONCURRENCIA DE LA API (FastAPI)
Valida que el sistema maneje correctamente:
- Race conditions
- Deadlocks 
- Transacciones concurrentes vía HTTP
"""

import threading
import time
import random
import requests
import uuid
import json
from decimal import Decimal
import logging

# =====================================================
# CONFIGURACIÓN
# =====================================================

BASE_URL = "http://localhost:8000"

logging.basicConfig(
    level=logging.WARNING,  # Solo warnings y errores
    format='%(asctime)s - [Thread-%(thread)d] - %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


# =====================================================
# HERRAMIENTAS DE PRUEBA
# =====================================================

class ConcurrencyAPITester:
    """Clase para pruebas de concurrencia contra la API"""
    
    def __init__(self):
        self.results = {'success': 0, 'failed': 0, 'errors': []}
        self.lock = threading.Lock()
    
    def reset_results(self):
        with self.lock:
            self.results = {'success': 0, 'failed': 0, 'errors': []}
    
    def add_success(self):
        with self.lock:
            self.results['success'] += 1
    
    def add_failure(self):
        with self.lock:
            self.results['failed'] += 1
    
    def add_error(self, error):
        with self.lock:
            self.results['errors'].append(str(error))
    
    def get_results(self):
        with self.lock:
            return self.results.copy()

def get_balance_api(account_id):
    """Obtiene el balance de la cuenta directamente de la API"""
    response = requests.get(f"{BASE_URL}/accounts/{account_id}/balance")
    response.raise_for_status()
    # Usamos Decimal para manejar la precisión
    return Decimal(response.json()['available_balance'])

def create_user_api(email, full_name):
    """Crea un usuario y devuelve los IDs"""
    data = {"email": email, "full_name": full_name}
    response = requests.post(f"{BASE_URL}/users", json=data)
    response.raise_for_status()
    result = response.json()
    return result['user_id'], result['account_id'], result['account_number']

def deposit_api(account_id, amount):
    """Realiza un depósito simple"""
    key = str(uuid.uuid4())
    data = {
        "account_id": account_id,
        "amount": float(amount),
        "description": "Fondo inicial",
        "idempotency_key": key
    }
    response = requests.post(f"{BASE_URL}/transactions/deposit", json=data)
    response.raise_for_status()
    return response.json()


# =====================================================
# TEST 1: RACE CONDITION (API)
# =====================================================

def test_race_condition_api():
    """5 threads intentan retirar $30k, solo hay $100k - Prueba API"""
    print("\n" + "="*80)
    print("TEST 1: PREVENCIÓN DE RACE CONDITION (API)")
    print("="*80)
    
    tester = ConcurrencyAPITester()
    
    # 1. Preparar cuenta
    print("Preparando cuenta...")
    timestamp = int(time.time())
    _, account_id, account_num = create_user_api(
        f'race_api_{timestamp}@test.com', 'Test Race API'
    )
    deposit_api(account_id, Decimal('100000.00'))
    
    print(f"✓ Cuenta: {account_num} - Balance inicial: $100,000.00\n")
    print("Lanzando 5 threads concurrentes (retiros de $30,000)...\n")
    
    start_time = time.time()
    
    def attempt_withdrawal(thread_id):
        key = str(uuid.uuid4())
        data = {
            "account_id": account_id,
            "amount": 30000.00,
            "description": f'Retiro #{thread_id}',
            "idempotency_key": key
        }
        
        try:
            # 🆕 Llamada a la API
            response = requests.post(f"{BASE_URL}/transactions/withdraw", json=data)
            
            if response.status_code == 201:
                logger.info(f"Thread {thread_id}: ✓ EXITOSO")
                tester.add_success()
            elif response.status_code == 400 and "insuficiente" in response.json().get('detail', ''):
                logger.warning(f"Thread {thread_id}: ✗ RECHAZADO (Saldo insuficiente)")
                tester.add_failure()
            else:
                raise Exception(f"Falla inesperada: {response.status_code} {response.text}")
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Thread {thread_id}: ERROR DE CONEXIÓN - {e}")
            tester.add_error(e)
            tester.add_failure()
        except Exception as e:
            logger.error(f"Thread {thread_id}: ERROR DE LÓGICA - {e}")
            tester.add_error(e)
            tester.add_failure()

    # 2. Lanzar threads
    threads = [threading.Thread(target=attempt_withdrawal, args=(i+1,)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    elapsed = time.time() - start_time
    results = tester.get_results()
    final_balance = get_balance_api(account_id)
    expected_balance = Decimal('100000.00') - (Decimal(results['success']) * Decimal('30000.00'))
    
    # 3. Resultados
    print("\n" + "-"*80)
    print("VALIDACIÓN:")
    print(f"Exitosos:     {results['success']} | Rechazados:   {results['failed']}")
    print(f"Balance esperado: ${expected_balance:,.2f} COP")
    print(f"Balance actual:   ${final_balance:,.2f} COP")
    
    balance_ok = abs(final_balance - expected_balance) < Decimal('0.01')
    
    if balance_ok and results['success'] == 3:
        print("\n✅ TEST EXITOSO: Locks de DB previnieron Race Condition.")
    else:
        print("\n❌ TEST FALLIDO")
    
    return balance_ok and results['success'] == 3


# =====================================================
# TEST 2: DEADLOCK PREVENTION (API)
# =====================================================

def test_deadlock_prevention_api():
    """Transferencias cruzadas simultáneas - Prueba API"""
    print("\n" + "="*80)
    print("TEST 2: PREVENCIÓN DE DEADLOCK (API)")
    print("="*80)
    
    tester = ConcurrencyAPITester()
    
    # 1. Preparar cuentas
    timestamp = int(time.time())
    _, alice_acc, _ = create_user_api(f'alice_api_{timestamp}@test.com', 'Alice API')
    _, bob_acc, _ = create_user_api(f'bob_api_{timestamp}@test.com', 'Bob API')
    
    deposit_api(alice_acc, Decimal('200000.00'))
    deposit_api(bob_acc, Decimal('150000.00'))
    
    print(f"✓ Alice (ID: {alice_acc}): $200,000 | Bob (ID: {bob_acc}): $150,000\n")
    print("Lanzando transferencias cruzadas simultáneas...\n")
    
    start_time = time.time()
    
    def attempt_transfer(from_acc, to_acc, amount, name):
        key = str(uuid.uuid4())
        data = {
            "from_account_id": from_acc,
            "to_account_id": to_acc,
            "amount": float(amount),
            "description": f'{name} Transfer',
            "idempotency_key": key
        }
        
        try:
            # 🆕 Llamada a la API
            response = requests.post(f"{BASE_URL}/transactions/transfer", json=data)
            
            if response.status_code == 201:
                logger.info(f"Thread {name}: ✓ COMPLETADO")
                tester.add_success()
            else:
                # El retry en Python debe manejar deadlocks internamente. 
                # Si falla aquí, es un error no recuperable (saldo insuficiente, cuenta inválida o timeout persistente).
                raise Exception(f"Falla de transferencia: {response.status_code} {response.text}")
                
        except Exception as e:
            logger.error(f"Thread {name}: ERROR - {e}")
            tester.add_error(e)
            tester.add_failure()

    # 2. Lanzar threads
    t1 = threading.Thread(target=attempt_transfer, args=(alice_acc, bob_acc, Decimal('50000.00'), 'A→B'))
    t2 = threading.Thread(target=attempt_transfer, args=(bob_acc, alice_acc, Decimal('30000.00'), 'B→A'))
    
    t1.start()
    time.sleep(0.01) # Desincronizar ligeramente
    t2.start()
    
    t1.join(timeout=10)
    t2.join(timeout=10)
    
    elapsed = time.time() - start_time
    results = tester.get_results()
    
    # 3. Verificar balances
    alice_bal = get_balance_api(alice_acc)
    bob_bal = get_balance_api(bob_acc)
    
    expected_alice = Decimal('200000.00') - Decimal('50000.00') + Decimal('30000.00') # 180,000
    expected_bob = Decimal('150000.00') + Decimal('50000.00') - Decimal('30000.00') # 170,000
    
    print("\n" + "-"*80)
    print("VALIDACIÓN:")
    print(f"Exitosas: {results['success']} | Fallidas: {results['failed']}")
    print(f"Alice: ${alice_bal:,.2f} (esperado: ${expected_alice:,.2f})")
    print(f"Bob:   ${bob_bal:,.2f} (esperado: ${expected_bob:,.2f})")
    
    alice_ok = abs(alice_bal - expected_alice) < Decimal('0.01')
    bob_ok = abs(bob_bal - expected_bob) < Decimal('0.01')
    
    if alice_ok and bob_ok and results['success'] == 2 and results['failed'] == 0:
        print("\n✅ TEST EXITOSO: El orden de bloqueo y el retry previnieron Deadlock.")
    else:
        print("\n❌ TEST FALLIDO")
    
    return alice_ok and bob_ok and results['success'] == 2 and results['failed'] == 0

def test_high_concurrency_api(num_accounts=10, ops_per_account=3):
    """
    Simula alta carga de transferencias y verifica la integridad del Ledger.
    """
    print("\n" + "="*80)
    print(f"TEST 3: ALTA CARGA Y BALANCE INTEGRAL (API) - {num_accounts*ops_per_account} operaciones")
    print("="*80)
    
    tester = ConcurrencyAPITester()
    
    # 1. Preparar cuentas
    print(f"Preparando {num_accounts} cuentas...")
    accounts = []
    timestamp = int(time.time())
    
    for i in range(num_accounts):
        _, acc_id, _ = create_user_api(
            f'user_api_{timestamp}_{i}@test.com', f'User {i}'
        )
        # Cada depósito asegura que el sistema está doblemente balanceado desde el inicio
        deposit_api(acc_id, Decimal('50000.00'))
        accounts.append(acc_id)
    
    total_initial_user_balance = num_accounts * 50000
    print(f"✓ {len(accounts)} cuentas con saldo inicial de ${total_initial_user_balance:,} COP.\n")
    
    print(f"Iniciando {num_accounts * ops_per_account} transferencias concurrentes...\n")
    
    start_time = time.time()
    
    def perform_operations(thread_id, account_id):
        for i in range(ops_per_account):
            key = str(uuid.uuid4())
            try:
                # Seleccionar una cuenta destino aleatoria
                dest = random.choice([a for a in accounts if a != account_id])
                # Monto aleatorio entre 1000 y 5000
                amount = Decimal(str(random.randint(1000, 5000))) 
                
                data = {
                    "from_account_id": account_id,
                    "to_account_id": dest,
                    "amount": float(amount),
                    "description": f'Op {thread_id}-{i}',
                    "idempotency_key": key
                }
                
                # 🆕 Llamada a la API
                response = requests.post(f"{BASE_URL}/transactions/transfer", json=data)
                
                if response.status_code == 201:
                    tester.add_success()
                elif response.status_code == 400 and "insuficiente" in response.json().get('detail', ''):
                    tester.add_failure()
                else:
                    raise Exception(f"Falla inesperada: {response.status_code} {response.text}")

            except Exception as e:
                logger.error(f"Thread {thread_id}: Error - {e}")
                tester.add_error(e)
                tester.add_failure()

    # 2. Lanzar threads
    threads = []
    for i, acc_id in enumerate(accounts):
        t = threading.Thread(target=perform_operations, args=(i, acc_id))
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    elapsed = time.time() - start_time
    results = tester.get_results()
    
    # 3. Verificar Integridad
    
    # Verificar balance total de usuarios (no debe cambiar)
    total_final_user_balance = sum(get_balance_api(acc) for acc in accounts)
    
    # Verificar balance del sistema (Débitos vs Créditos)
    system_balance_response = requests.get(f"{BASE_URL}/admin/system-balance")
    system_balance_response.raise_for_status()
    system_check = system_balance_response.json()

    # 4. Resultados
    print("\n" + "-"*80)
    print("VERIFICACIÓN DE CARGA:")
    print(f"Tiempo:     {elapsed:.2f}s")
    print(f"Exitosas:   {results['success']} | Fallidas:   {results['failed']}")
    
    # Integridad de Usuarios
    integrity_users_ok = abs(total_final_user_balance - Decimal(total_initial_user_balance)) < Decimal('0.01')
    print("-" * 80)
    print("INTEGRIDAD DEL SALDO DE USUARIOS (Transfers):")
    print(f"Final vs. Inicial: {'✅ OK' if integrity_users_ok else '❌ FALLÓ'} (Diferencia: ${abs(total_final_user_balance - Decimal(total_initial_user_balance)):.2f})")

    # Integridad del Ledger (Partida Doble)
    integrity_ledger_ok = system_check['is_balanced']
    print("-" * 80)
    print("INTEGRIDAD DEL LIBRO MAYOR (LEDGER):")
    print(f"Débitos:   ${system_check['total_debits']:,.2f} | Créditos:  ${system_check['total_credits']:,.2f}")
    print(f"Libro Balanceado: {'✅ SÍ' if integrity_ledger_ok else '❌ NO'} (Diferencia: ${system_check['difference']:.2f})")
    print("-" * 80)

    overall_ok = integrity_users_ok and integrity_ledger_ok and len(results['errors']) == 0
    
    if overall_ok:
        print("\n✅ TEST EXITOSO: Estabilidad y consistencia mantenida bajo carga concurrente.")
    else:
        print("\n❌ TEST FALLIDO")
    
    return overall_ok

# =====================================================
# EJECUTAR TODAS LAS PRUEBAS (ACTUALIZADO)
# =====================================================

def run_all_api_concurrency_tests():
    """Ejecutar todas las pruebas de concurrencia de la API"""
    try:
        # Check API connection first
        requests.get(f"{BASE_URL}/health").raise_for_status()
    except requests.exceptions.RequestException:
        print(f"\n❌ ERROR: No se pudo conectar a la API en {BASE_URL}")
        print("Asegúrate de que 'api_simple.py' esté corriendo.")
        return

    test_results = {}
    
    print("\n" + "╔" + "═"*78 + "╗")
    print("║" + " "*10 + "PRUEBAS DE CONCURRENCIA CONTRA API (FASTAPI)" + " "*19 + "║")
    print("╚" + "═"*78 + "╝")
    
    print("\n⚠️  Se requiere que la DB esté limpia y la Cuenta de Control exista (ID=1).")
    input("Presiona ENTER para comenzar...")
    
    test_results['race'] = test_race_condition_api()
    time.sleep(1)
    
    test_results['deadlock'] = test_deadlock_prevention_api()
    time.sleep(1)
    
    # 🆕 Nuevo Test de Alta Concurrencia (reducido para ser rápido)
    test_results['high_concurrency'] = test_high_concurrency_api(num_accounts=10, ops_per_account=5)
    
    # Resumen
    print("\n" + "="*80)
    print("RESUMEN DE PRUEBAS DE CONCURRENCIA DE LA API")
    print("="*80)
    print(f"1. Race Condition:      {'✅ APROBADO' if test_results['race'] else '❌ FALLIDO'}")
    print(f"2. Deadlock Prevention: {'✅ APROBADO' if test_results['deadlock'] else '❌ FALLIDO'}")
    print(f"3. Alta Carga Integral: {'✅ APROBADO' if test_results['high_concurrency'] else '❌ FALLIDO'}")
    print("="*80)
    
    if all(test_results.values()):
        print("\n🎉 ¡TODOS LOS TESTS DE API APROBADOS! El sistema es seguro ante concurrencia.")
    else:
        print("\n⚠️  ALGUNOS TESTS FALLARON\n")
    
if __name__ == "__main__":
    run_all_api_concurrency_tests()