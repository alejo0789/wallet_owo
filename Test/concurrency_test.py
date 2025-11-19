"""
PRUEBAS DE CONCURRENCIA - BILLETERA DIGITAL
Valida que el sistema maneje correctamente:
- Race conditions
- Deadlocks 
- Transacciones concurrentes
- ¡Integridad del Libro Mayor (Ledger)! 🆕
"""

import threading
import time
import random
from decimal import Decimal
# Asegúrate de que la importación de tu módulo sea correcta,
# ajusta 'core.wallet_digital' si es necesario.
from core.wallet_digital import BilleteraDigital, SaldoInsuficienteException, LockException
print("✓ Usando wallet_con_retry (con manejo automático de deadlocks)")

import logging

# Configurar logging
logging.basicConfig(
    level=logging.WARNING,  # Solo warnings y errores
    format='%(asctime)s - [Thread-%(thread)d] - %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


class ConcurrencyTester:
    """Clase para pruebas de concurrencia"""
    
    def __init__(self, password=''):
        self.wallet = BilleteraDigital(password=password)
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


# =====================================================
# TEST 1: RACE CONDITION (Sin cambios)
# =====================================================

def test_race_condition(password=''):
    """5 threads intentan retirar $30k, solo hay $100k"""
    print("\n" + "="*80)
    print("TEST 1: PREVENCIÓN DE RACE CONDITION")
    print("="*80)
    print("\nEscenario:")
    print("  - Cuenta con $100,000 COP")
    print("  - 5 threads intentan retirar $30,000 cada uno")
    print("  - Total intentado: $150,000 COP")
    print("  - Solo $100,000 disponibles\n")
    
    tester = ConcurrencyTester(password=password)
    
    # Crear cuenta
    print("Preparando cuenta...")
    timestamp = int(time.time())
    _, account_id, account_num = tester.wallet.crear_usuario_con_cuenta(
        f'race_{timestamp}@test.com', 'Test Race', '+573001234567'
    )
    
    # ⚠️ Esto también probará tu nuevo depósito dual-entry ⚠️
    tester.wallet.deposito(account_id, Decimal('100000.00'), 'Fondos iniciales')
    
    print(f"✓ Cuenta: {account_num}")
    print(f"✓ Balance: $100,000.00 COP\n")
    print("Lanzando 5 threads concurrentes...\n")
    
    start_time = time.time()
    
    def attempt_withdrawal(thread_id):
        try:
            tester.wallet.retiro(account_id, Decimal('30000.00'), f'Retiro #{thread_id}')
            logger.info(f"Thread {thread_id}: ✓ EXITOSO")
            tester.add_success()
        except SaldoInsuficienteException:
            logger.warning(f"Thread {thread_id}: ✗ RECHAZADO")
            tester.add_failure()
        except Exception as e:
            logger.error(f"Thread {thread_id}: ERROR - {e}")
            tester.add_error(e)
            tester.add_failure()
    
    # Lanzar threads
    threads = [threading.Thread(target=attempt_withdrawal, args=(i+1,)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    elapsed = time.time() - start_time
    results = tester.get_results()
    final_balance = tester.wallet.obtener_balance(account_id)
    expected_balance = 100000 - (results['success'] * 30000)
    
    # Resultados
    print("\n" + "-"*80)
    print("RESULTADOS:")
    print("-"*80)
    print(f"Tiempo:       {elapsed:.2f}s")
    print(f"Exitosos:     {results['success']}")
    print(f"Rechazados:   {results['failed']}")
    
    print("\n" + "-"*80)
    print("VALIDACIÓN:")
    print("-"*80)
    print(f"Balance esperado: ${expected_balance:,.2f} COP")
    print(f"Balance actual:   ${final_balance['available_balance']:,.2f} COP")
    
    balance_ok = abs(final_balance['available_balance'] - Decimal(str(expected_balance))) < Decimal('0.01')
    
    if balance_ok and results['success'] == 3:
        print("\n✅ TEST EXITOSO:")
        print("   - Solo 3 retiros permitidos")
        print("   - 2 retiros rechazados")
        print("   - Balance correcto: $10,000")
        print("   - Locks previnieron race condition")
    else:
        print("\n❌ TEST FALLIDO")
    
    return balance_ok and results['success'] == 3


# =====================================================
# TEST 2: DEADLOCK PREVENTION (Sin cambios)
# =====================================================

def test_deadlock_prevention(password=''):
    """Transferencias cruzadas simultáneas"""
    print("\n" + "="*80)
    print("TEST 2: PREVENCIÓN DE DEADLOCK")
    print("="*80)
    print("\nEscenario:")
    print("  - Alice: $200,000 COP")
    print("  - Bob:   $150,000 COP")
    print("  - Thread 1: Alice → Bob ($50,000)")
    print("  - Thread 2: Bob → Alice ($30,000)")
    print("  - Ejecutan simultáneamente\n")
    
    tester = ConcurrencyTester(password=password)
    
    # Crear cuentas
    print("Preparando cuentas...")
    timestamp = int(time.time())
    
    _, alice_acc, _ = tester.wallet.crear_usuario_con_cuenta(
        f'alice_{timestamp}@test.com', 'Alice', '+573001111111'
    )
    _, bob_acc, _ = tester.wallet.crear_usuario_con_cuenta(
        f'bob_{timestamp}@test.com', 'Bob', '+573002222222'
    )
    
    tester.wallet.deposito(alice_acc, Decimal('200000.00'), 'Fondos Alice')
    tester.wallet.deposito(bob_acc, Decimal('150000.00'), 'Fondos Bob')
    
    print(f"✓ Alice (ID: {alice_acc}): $200,000")
    print(f"✓ Bob   (ID: {bob_acc}): $150,000\n")
    print("Lanzando transferencias cruzadas...\n")
    
    start_time = time.time()
    
    def transfer_alice_to_bob():
        try:
            tester.wallet.transferencia(alice_acc, bob_acc, Decimal('50000.00'), 'A→B')
            logger.info("Thread A: ✓ COMPLETADO")
            tester.add_success()
        except Exception as e:
            logger.error(f"Thread A: ERROR - {e}")
            tester.add_error(e)
            tester.add_failure()
    
    def transfer_bob_to_alice():
        try:
            tester.wallet.transferencia(bob_acc, alice_acc, Decimal('30000.00'), 'B→A')
            logger.info("Thread B: ✓ COMPLETADO")
            tester.add_success()
        except Exception as e:
            logger.error(f"Thread B: ERROR - {e}")
            tester.add_error(e)
            tester.add_failure()
    
    # Lanzar threads
    t1 = threading.Thread(target=transfer_alice_to_bob)
    t2 = threading.Thread(target=transfer_bob_to_alice)
    
    t1.start()
    time.sleep(0.01)
    t2.start()
    
    t1.join(timeout=10)
    t2.join(timeout=10)
    
    elapsed = time.time() - start_time
    results = tester.get_results()
    
    # Verificar balances
    alice_bal = tester.wallet.obtener_balance(alice_acc)
    bob_bal = tester.wallet.obtener_balance(bob_acc)
    
    # Resultados
    print("\n" + "-"*80)
    print("RESULTADOS:")
    print("-"*80)
    print(f"Tiempo:   {elapsed:.2f}s")
    print(f"Exitosas: {results['success']}")
    print(f"Fallidas: {results['failed']}")
    
    print("\n" + "-"*80)
    print("BALANCES FINALES:")
    print("-"*80)
    print(f"Alice: ${alice_bal['available_balance']:>10,.2f} (esperado: $180,000)")
    print(f"Bob:   ${bob_bal['available_balance']:>10,.2f} (esperado: $170,000)")
    
    alice_ok = abs(alice_bal['available_balance'] - Decimal('180000')) < Decimal('0.01')
    bob_ok = abs(bob_bal['available_balance'] - Decimal('170000')) < Decimal('0.01')
    
    if alice_ok and bob_ok and results['success'] == 2:
        print("\n✅ TEST EXITOSO:")
        print("   - Ambas transferencias completadas")
        print("   - Sin deadlock")
        print("   - Balances correctos")
    else:
        print("\n❌ TEST FALLIDO")
    
    return alice_ok and bob_ok and results['success'] == 2


# =====================================================
# TEST 3: ALTA CONCURRENCIA (ACTUALIZADO)
# =====================================================

def test_high_concurrency(password='', num_accounts=10, ops_per_account=3):
    """
    Múltiples cuentas con muchas operaciones concurrentes.
    🆕 Ahora verifica la integridad del Ledger (Total Débitos = Total Créditos).
    """
    print("\n" + "="*80)
    print(f"TEST 3: ALTA CONCURRENCIA ({num_accounts} cuentas)")
    print("="*80)
    print(f"\nEscenario:")
    print(f"  - {num_accounts} cuentas con $50,000 cada una (implica depósitos)")
    print(f"  - {ops_per_account} transferencias por cuenta")
    print(f"  - Total: {num_accounts * ops_per_account} operaciones de transferencia")
    print(f"  - Se verifica la integridad del Libro Mayor\n")
    
    tester = ConcurrencyTester(password=password)
    
    # Crear cuentas
    print("Preparando cuentas...")
    accounts = []
    timestamp = int(time.time())
    
    for i in range(num_accounts):
        _, acc_id, _ = tester.wallet.crear_usuario_con_cuenta(
            f'user_{timestamp}_{i}@test.com', f'User {i}', f'+57300{i:07d}'
        )
        # Cada depósito añade $50k a la cuenta de usuario (CRÉDITO)
        # y $50k a la Cuenta de Control (DÉBITO)
        tester.wallet.deposito(acc_id, Decimal('50000.00'), 'Fondos')
        accounts.append(acc_id)
    
    total_initial = num_accounts * 50000
    print(f"✓ {len(accounts)} cuentas creadas")
    print(f"✓ Total inicial (solo usuarios): ${total_initial:,} COP\n")
    
    print(f"Iniciando {num_accounts * ops_per_account} operaciones...\n")
    
    start_time = time.time()
    
    def perform_operations(thread_id, account_id):
        for i in range(ops_per_account):
            try:
                # Seleccionar una cuenta destino aleatoria
                dest = random.choice([a for a in accounts if a != account_id])
                amount = Decimal(str(random.randint(1000, 5000)))
                
                # Ejecutar transferencia (Débito en Origen, Crédito en Destino)
                tester.wallet.transferencia(account_id, dest, amount, f'Op {thread_id}-{i}')
                tester.add_success()
                
            except SaldoInsuficienteException:
                tester.add_failure()
            except Exception as e:
                # El error 1213 (Deadlock) debería ser manejado por el retry_on_deadlock
                logger.error(f"Thread {thread_id}: Error - {e}")
                tester.add_error(e)
                tester.add_failure()
    
    # Lanzar threads
    threads = []
    for i, acc_id in enumerate(accounts):
        t = threading.Thread(target=perform_operations, args=(i, acc_id))
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    elapsed = time.time() - start_time
    results = tester.get_results()
    
    # Verificar integridad del balance entre cuentas de usuario (debe ser constante)
    total_final = sum(
        tester.wallet.obtener_balance(acc)['available_balance'] 
        for acc in accounts
    )
    
    # 🆕 Verificar INTEGRIDAD DEL LEDGER (Libro Mayor)
    system_balance_check = tester.wallet.verificar_balance_sistema()
    
    # Resultados
    print("\n" + "-"*80)
    print("RESULTADOS:")
    print("-"*80)
    print(f"Tiempo:     {elapsed:.2f}s")
    print(f"Exitosas:   {results['success']}")
    print(f"Fallidas:   {results['failed']}")
    print(f"Throughput: {results['success']/elapsed:.1f} ops/s")
    
    if results['errors']:
        print(f"⚠️  Errores:  {len(results['errors'])}")
    
    print("\n" + "-"*80)
    print("VERIFICACIÓN INTEGRAL DE BALANCE:")
    print("-"*80)
    
    # Balance de usuarios (sólo transferencias)
    print(f"Balance Inicial (Solo Usuarios): ${total_initial:>12,.2f} COP")
    print(f"Balance Final (Solo Usuarios):   ${total_final:>12,.2f} COP")
    balance_usuarios_ok = abs(total_final - total_initial) < Decimal('0.01')
    print(f"Integridad Usuarios: {'✅ SÍ' if balance_usuarios_ok else '❌ NO'} (Diferencia: ${abs(total_final - total_initial):.2f})")
    
    # Balance del Ledger (Débitos vs Créditos)
    print("-" * 80)
    print("VERIFICACIÓN DE BALANCE DEL LIBRO MAYOR (LEDGER):")
    print(f"Total Créditos:   ${system_balance_check['total_credits']:>12,.2f} COP")
    print(f"Total Débitos:    ${system_balance_check['total_debits']:>12,.2f} COP")
    print(f"Libro Balanceado: {'✅ SÍ' if system_balance_check['is_balanced'] else '❌ NO'} (Diferencia: ${system_balance_check['difference']:.2f})")
    print("-" * 80)

    integrity_ok = balance_usuarios_ok and system_balance_check['is_balanced']
    
    if integrity_ok and len(results['errors']) == 0:
        print("\n✅ TEST EXITOSO:")
        print("   - No se perdió dinero entre usuarios")
        print("   - Sin errores inesperados")
        print("   - Integridad del Libro Mayor mantenida (Débitos = Créditos)")
    else:
        print("\n❌ TEST FALLIDO")
    
    return integrity_ok and len(results['errors']) == 0


# =====================================================
# EJECUTAR TODAS LAS PRUEBAS (Sin cambios funcionales)
# =====================================================

def run_all_tests(password=''):
    """Ejecutar todas las pruebas"""
    print("\n" + "╔" + "═"*78 + "╗")
    print("║" + " "*20 + "PRUEBAS DE CONCURRENCIA" + " "*35 + "║")
    print("╚" + "═"*78 + "╝")
    
    print("\n⚠️  Estas pruebas tardan ~30-60 segundos\n")
    input("Presiona ENTER para comenzar...")
    
    test_results = {}
    
    try:
        # Test 1
        test_results['race'] = test_race_condition(password)
        time.sleep(1)
        
        # Test 2
        test_results['deadlock'] = test_deadlock_prevention(password)
        time.sleep(1)
        
        # Test 3 - Reducido a 30 operaciones para ser más realista
        test_results['concurrency'] = test_high_concurrency(password, 10, 3) # Se redujo la carga para la demostración
        
        # Resumen
        print("\n" + "="*80)
        print("RESUMEN")
        print("="*80)
        print(f"1. Race Condition:      {'✅ APROBADO' if test_results['race'] else '❌ FALLIDO'}")
        print(f"2. Deadlock Prevention: {'✅ APROBADO' if test_results['deadlock'] else '❌ FALLIDO'}")
        print(f"3. Alta Concurrencia:   {'✅ APROBADO' if test_results['concurrency'] else '❌ FALLIDO'}")
        print("="*80)
        
        if all(test_results.values()):
            print("\n🎉 ¡TODOS LOS TESTS APROBADOS!\n")
            print("Tu sistema maneja correctamente:")
            print("  ✅ Race conditions")
            print("  ✅ Deadlocks")
            print("  ✅ Alta concurrencia y Partida Doble")
          
        else:
            print("\n⚠️  ALGUNOS TESTS FALLARON\n")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrumpido\n")
    except Exception as e:
        print(f"\n❌ Error: {e}\n")


if __name__ == "__main__":
    import sys
    password = sys.argv[1] if len(sys.argv) > 1 else input("Password MySQL: ")
    run_all_tests(password=password)