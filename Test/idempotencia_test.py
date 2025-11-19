"""
TEST SIMPLE DE IDEMPOTENCIA (VERSIÓN CORREGIDA)
Genera emails verdaderamente únicos
"""

import sys
from decimal import Decimal
from core.wallet_digital import BilleteraDigital
import time
import random
import uuid

def create_test_account(wallet, balance=Decimal('1000.00')):
    """Helper para crear cuenta de prueba con email único"""
    # Usar UUID para garantizar unicidad
    unique_id = str(uuid.uuid4())[:8]
    email = f'test_{unique_id}@test.com'
    
    _, account_id, account_num = wallet.crear_usuario_con_cuenta(
        email,
        f'Test User {unique_id}',
        f'+5730012{random.randint(10000, 99999)}'
    )
    
    if balance > 0:
        wallet.deposito(account_id, balance, 'Balance inicial')
    
    return account_id, account_num


def test_deposito_idempotente():
    """Test 1: Depósito idempotente"""
    print("\n" + "="*60)
    print("TEST 1: DEPÓSITO IDEMPOTENTE")
    print("="*60)
    
    wallet = BilleteraDigital()
    account_id, account_num = create_test_account(wallet, Decimal('0'))
    
    print(f"\n✓ Cuenta creada: {account_num}")
    print(f"  Balance inicial: $0.00 COP")
    
    # Primera llamada
    print("\n1️⃣  Primera llamada (debe ejecutarse)...")
    tx1_id, tx1_uuid, is_dup1 = wallet.deposito(
        account_id,
        Decimal('500.00'),
        'Depósito de prueba',
        idempotency_key='test-deposit-123'
    )
    
    print(f"   ✓ Transaction ID: {tx1_id}")
    print(f"   ✓ UUID: {tx1_uuid}")
    print(f"   ✓ Duplicado: {is_dup1}")
    
    balance1 = wallet.obtener_balance(account_id)
    print(f"   ✓ Balance después: ${balance1['available_balance']}")
    
    # Segunda llamada (duplicada)
    print("\n2️⃣  Segunda llamada con MISMO key (debe detectar duplicado)...")
    tx2_id, tx2_uuid, is_dup2 = wallet.deposito(
        account_id,
        Decimal('500.00'),
        'Depósito de prueba',
        idempotency_key='test-deposit-123'  # MISMO KEY
    )
    
    print(f"   ✓ Transaction ID: {tx2_id}")
    print(f"   ✓ UUID: {tx2_uuid}")
    print(f"   ✓ Duplicado: {is_dup2}")
    
    balance2 = wallet.obtener_balance(account_id)
    print(f"   ✓ Balance después: ${balance2['available_balance']}")
    
    # Verificaciones
    print("\n" + "-"*60)
    print("VERIFICACIÓN:")
    print("-"*60)
    
    assert not is_dup1, "Primera llamada NO debe ser duplicado"
    assert is_dup2, "Segunda llamada SÍ debe ser duplicado"
    assert tx1_id == tx2_id, "Debe devolver el mismo transaction_id"
    assert balance2['available_balance'] == Decimal('500.00'), "Balance debe ser $500, NO $1000"
    
    print("✅ TODOS LOS CHECKS PASARON")
    print("   ✓ Primera llamada ejecutada")
    print("   ✓ Segunda llamada detectada como duplicado")
    print("   ✓ Balance correcto ($500, no $1000)")
    print("   ✓ Mismo transaction_id devuelto")


def test_transferencia_idempotente():
    """Test 2: Transferencia idempotente"""
    print("\n" + "="*60)
    print("TEST 2: TRANSFERENCIA IDEMPOTENTE")
    print("="*60)
    
    wallet = BilleteraDigital()
    
    # Crear dos cuentas con UUIDs únicos
    print("\nCreando cuentas...")
    alice_id, alice_num = create_test_account(wallet, Decimal('1000.00'))
    bob_id, bob_num = create_test_account(wallet, Decimal('0.00'))
    
    print(f"\n✓ Alice: {alice_num} - Balance: $1000.00")
    print(f"✓ Bob:   {bob_num} - Balance: $0.00")
    
    # Generar key único para este test
    test_key = f'test-transfer-{uuid.uuid4()}'
    
    # Primera transferencia
    print("\n1️⃣  Primera transferencia (debe ejecutarse)...")
    tx1_id, tx1_uuid, is_dup1 = wallet.transferencia(
        alice_id,
        bob_id,
        Decimal('300.00'),
        'Pago de prueba',
        idempotency_key=test_key
    )
    
    alice_bal1 = wallet.obtener_balance(alice_id)
    bob_bal1 = wallet.obtener_balance(bob_id)
    
    print(f"   ✓ Transaction ID: {tx1_id}")
    print(f"   ✓ Duplicado: {is_dup1}")
    print(f"   ✓ Alice: ${alice_bal1['available_balance']}")
    print(f"   ✓ Bob:   ${bob_bal1['available_balance']}")
    
    # Segunda transferencia (duplicada)
    print("\n2️⃣  Segunda transferencia con MISMO key...")
    tx2_id, tx2_uuid, is_dup2 = wallet.transferencia(
        alice_id,
        bob_id,
        Decimal('300.00'),
        'Pago de prueba',
        idempotency_key=test_key  # MISMO KEY
    )
    
    alice_bal2 = wallet.obtener_balance(alice_id)
    bob_bal2 = wallet.obtener_balance(bob_id)
    
    print(f"   ✓ Transaction ID: {tx2_id}")
    print(f"   ✓ Duplicado: {is_dup2}")
    print(f"   ✓ Alice: ${alice_bal2['available_balance']}")
    print(f"   ✓ Bob:   ${bob_bal2['available_balance']}")
    
    # Verificaciones
    print("\n" + "-"*60)
    print("VERIFICACIÓN:")
    print("-"*60)
    
    assert not is_dup1, "Primera transferencia NO debe ser duplicado"
    assert is_dup2, "Segunda transferencia SÍ debe ser duplicado"
    assert tx1_id == tx2_id, "Debe devolver el mismo transaction_id"
    assert alice_bal2['available_balance'] == Decimal('700.00'), "Alice debe tener $700"
    assert bob_bal2['available_balance'] == Decimal('300.00'), "Bob debe tener $300"
    
    print("✅ TODOS LOS CHECKS PASARON")
    print("   ✓ Primera transferencia ejecutada")
    print("   ✓ Segunda transferencia detectada como duplicado")
    print("   ✓ Balances correctos (Alice: $700, Bob: $300)")
    print("   ✓ Dinero NO se movió 2 veces")


def test_sin_idempotency_key():
    """Test 3: Sin idempotency_key (auto-generado)"""
    print("\n" + "="*60)
    print("TEST 3: SIN IDEMPOTENCY KEY (auto-generado)")
    print("="*60)
    
    wallet = BilleteraDigital()
    account_id, account_num = create_test_account(wallet, Decimal('0'))
    
    print(f"\n✓ Cuenta creada: {account_num}")
    
    # Sin key → debe ejecutarse ambas veces
    print("\n1️⃣  Primera llamada sin key...")
    tx1_id, _, is_dup1 = wallet.deposito(
        account_id,
        Decimal('100.00'),
        'Sin key'
        # No pasamos idempotency_key
    )
    
    print(f"   ✓ Transaction ID: {tx1_id}")
    print(f"   ✓ Duplicado: {is_dup1}")
    
    print("\n2️⃣  Segunda llamada sin key...")
    tx2_id, _, is_dup2 = wallet.deposito(
        account_id,
        Decimal('100.00'),
        'Sin key'
        # Tampoco pasamos idempotency_key
    )
    
    print(f"   ✓ Transaction ID: {tx2_id}")
    print(f"   ✓ Duplicado: {is_dup2}")
    
    balance = wallet.obtener_balance(account_id)
    
    print("\n" + "-"*60)
    print("VERIFICACIÓN:")
    print("-"*60)
    
    assert not is_dup1, "Primera llamada no duplicado"
    assert not is_dup2, "Segunda llamada tampoco duplicado"
    assert tx1_id != tx2_id, "IDs diferentes"
    assert balance['available_balance'] == Decimal('200.00'), "Balance debe ser $200"
    
    print("✅ TODOS LOS CHECKS PASARON")
    print("   ✓ Ambas llamadas ejecutadas (IDs diferentes)")
    print("   ✓ Balance correcto ($200)")
    print("   ✓ Sin key → cada request es único")


def run_all_tests():
    """Ejecutar todos los tests"""
    print("\n" + "╔" + "═"*58 + "╗")
    print("║" + " "*15 + "TESTS DE IDEMPOTENCIA" + " "*22 + "║")
    print("╚" + "═"*58 + "╝")
    
    try:
        test_deposito_idempotente()
        test_transferencia_idempotente()
        test_sin_idempotency_key()
        
        print("\n" + "="*60)
        print("🎉 ¡TODOS LOS TESTS PASARON!")
        print("="*60)
        print("\n✅ Idempotencia implementada correctamente")
        print("✅ Requests duplicados son detectados")
        print("✅ Dinero no se mueve 2 veces")
        print("✅ Mismo resultado devuelto en duplicados")
        print()
        
    except AssertionError as e:
        print(f"\n❌ TEST FALLÓ: {e}\n")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ ERROR: {e}\n")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    run_all_tests()