"""
Tests completos para BilleteraDigital v2
Con estructura DEBIT/CREDIT y transferencias como 2 transacciones
"""

import unittest
from decimal import Decimal
from wallet_digital_external_v2 import (
    BilleteraDigital,
    SaldoInsuficienteException,
    BilleteraException,
    CuentaInvalidaException,
    CuentaDuplicadaException
)
import time


class TestBilleteraDigitalV2(unittest.TestCase):
    """Tests para el core con DEBIT/CREDIT"""
    
    @classmethod
    def setUpClass(cls):
        """Configuración inicial para todos los tests"""
        cls.wallet = BilleteraDigital()
        print("\n" + "="*70)
        print("INICIANDO TESTS - BILLETERA DIGITAL V2 (DEBIT/CREDIT)")
        print("="*70)
    
    def setUp(self):
        """Setup antes de cada test"""
        # Generar IDs únicos para cada test
        self.test_id = f"test_{int(time.time() * 1000)}"
        self.user1_id = f"{self.test_id}_user1"
        self.user2_id = f"{self.test_id}_user2"
    
    # =====================================================
    # TESTS - CREACIÓN DE CUENTAS
    # =====================================================
    
    def test_01_crear_cuenta_nueva(self):
        """Test: Crear cuenta nueva para usuario externo"""
        print("\n[TEST 01] Crear cuenta nueva")
        
        account_id, account_number = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        self.assertIsNotNone(account_id)
        self.assertIsNotNone(account_number)
        self.assertTrue(account_number.startswith('ACC'))
        
        print(f"  ✓ Cuenta creada: {account_number} (ID: {account_id})")
    
    def test_02_cuenta_duplicada(self):
        """Test: No permitir cuentas duplicadas"""
        print("\n[TEST 02] Prevenir cuentas duplicadas")
        
        # Crear primera cuenta
        self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        # Intentar crear duplicado
        with self.assertRaises(CuentaDuplicadaException):
            self.wallet.crear_cuenta_para_usuario_externo(
                external_user_id=self.user1_id,
                user_email=f"{self.user1_id}@test.com"
            )
        
        print("  ✓ Cuenta duplicada rechazada correctamente")
    
    def test_03_obtener_o_crear_cuenta(self):
        """Test: Obtener existente o crear nueva"""
        print("\n[TEST 03] Obtener o crear cuenta")
        
        # Primera llamada: crea nueva
        acc_id1, acc_num1, was_created1 = self.wallet.obtener_o_crear_cuenta(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        self.assertTrue(was_created1)
        print(f"  ✓ Cuenta nueva creada: {acc_num1}")
        
        # Segunda llamada: retorna existente
        acc_id2, acc_num2, was_created2 = self.wallet.obtener_o_crear_cuenta(
            external_user_id=self.user1_id
        )
        
        self.assertFalse(was_created2)
        self.assertEqual(acc_id1, acc_id2)
        self.assertEqual(acc_num1, acc_num2)
        print(f"  ✓ Cuenta existente retornada: {acc_num2}")
    
    def test_04_obtener_cuenta_por_usuario(self):
        """Test: Obtener información de cuenta"""
        print("\n[TEST 04] Obtener cuenta por usuario externo")
        
        # Crear cuenta
        acc_id, acc_num = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        # Obtener información
        cuenta = self.wallet.obtener_cuenta_por_usuario_externo(self.user1_id)
        
        self.assertIsNotNone(cuenta)
        self.assertEqual(cuenta['account_id'], acc_id)
        self.assertEqual(cuenta['account_number'], acc_num)
        self.assertEqual(cuenta['available_balance'], Decimal('0'))
        
        print(f"  ✓ Cuenta obtenida: {cuenta['account_number']}")
        print(f"    Balance: ${cuenta['available_balance']} {cuenta['currency_code']}")
    
    # =====================================================
    # TESTS - DEPÓSITOS (DEBIT)
    # =====================================================
    
    def test_05_deposito_basico(self):
        """Test: Depósito básico (DEBIT)"""
        print("\n[TEST 05] Depósito básico")
        
        # Crear cuenta
        acc_id, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        # Depositar
        tx_id, tx_uuid, is_dup = self.wallet.deposito(
            account_id=acc_id,
            amount=Decimal('1000'),
            description="Depósito inicial"
        )
        
        self.assertIsNotNone(tx_id)
        self.assertIsNotNone(tx_uuid)
        self.assertFalse(is_dup)
        
        # Verificar balance
        balance = self.wallet.obtener_balance(acc_id)
        self.assertEqual(balance['available_balance'], Decimal('1000'))
        
        print(f"  ✓ Depósito exitoso: $1000 COP")
        print(f"    TX ID: {tx_id}")
        print(f"    Balance: ${balance['available_balance']}")
    
    def test_06_deposito_idempotencia(self):
        """Test: Idempotencia en depósitos"""
        print("\n[TEST 06] Idempotencia en depósitos")
        
        # Crear cuenta
        acc_id, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        idempotency_key = f"deposit_{self.test_id}"
        
        # Primer depósito
        tx_id1, tx_uuid1, is_dup1 = self.wallet.deposito(
            account_id=acc_id,
            amount=Decimal('500'),
            description="Depósito",
            idempotency_key=idempotency_key
        )
        
        self.assertFalse(is_dup1)
        
        # Segundo depósito (duplicado)
        tx_id2, tx_uuid2, is_dup2 = self.wallet.deposito(
            account_id=acc_id,
            amount=Decimal('500'),
            description="Depósito",
            idempotency_key=idempotency_key
        )
        
        self.assertTrue(is_dup2)
        self.assertEqual(tx_id1, tx_id2)
        self.assertEqual(tx_uuid1, tx_uuid2)
        
        # Verificar balance (debe ser 500, no 1000)
        balance = self.wallet.obtener_balance(acc_id)
        self.assertEqual(balance['available_balance'], Decimal('500'))
        
        print(f"  ✓ Depósito duplicado detectado")
        print(f"    Balance correcto: $500 (no $1000)")
    
    def test_07_multiples_depositos(self):
        """Test: Múltiples depósitos acumulativos"""
        print("\n[TEST 07] Múltiples depósitos")
        
        # Crear cuenta
        acc_id, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        deposits = [100, 250, 75.50, 300]
        total = Decimal('0')
        
        for amount in deposits:
            self.wallet.deposito(
                account_id=acc_id,
                amount=Decimal(str(amount)),
                description=f"Depósito ${amount}"
            )
            total += Decimal(str(amount))
        
        # Verificar balance final
        balance = self.wallet.obtener_balance(acc_id)
        self.assertEqual(balance['available_balance'], total)
        
        print(f"  ✓ {len(deposits)} depósitos realizados")
        print(f"    Balance total: ${total}")
    
    # =====================================================
    # TESTS - RETIROS (CREDIT)
    # =====================================================
    
    def test_08_retiro_basico(self):
        """Test: Retiro básico (CREDIT)"""
        print("\n[TEST 08] Retiro básico")
        
        # Crear cuenta y depositar
        acc_id, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        self.wallet.deposito(
            account_id=acc_id,
            amount=Decimal('1000'),
            description="Depósito inicial"
        )
        
        # Retirar
        tx_id, tx_uuid, is_dup = self.wallet.retiro(
            account_id=acc_id,
            amount=Decimal('300'),
            description="Retiro"
        )
        
        self.assertIsNotNone(tx_id)
        self.assertFalse(is_dup)
        
        # Verificar balance
        balance = self.wallet.obtener_balance(acc_id)
        self.assertEqual(balance['available_balance'], Decimal('700'))
        
        print(f"  ✓ Retiro exitoso: $300 COP")
        print(f"    Balance restante: ${balance['available_balance']}")
    
    def test_09_retiro_saldo_insuficiente(self):
        """Test: Rechazar retiro con saldo insuficiente"""
        print("\n[TEST 09] Saldo insuficiente en retiro")
        
        # Crear cuenta con poco saldo
        acc_id, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        self.wallet.deposito(
            account_id=acc_id,
            amount=Decimal('100'),
            description="Depósito"
        )
        
        # Intentar retirar más
        with self.assertRaises(SaldoInsuficienteException):
            self.wallet.retiro(
                account_id=acc_id,
                amount=Decimal('500'),
                description="Retiro excesivo"
            )
        
        # Verificar que el balance no cambió
        balance = self.wallet.obtener_balance(acc_id)
        self.assertEqual(balance['available_balance'], Decimal('100'))
        
        print("  ✓ Retiro rechazado correctamente")
        print(f"    Balance sin cambios: ${balance['available_balance']}")
    
    def test_10_retiro_idempotencia(self):
        """Test: Idempotencia en retiros"""
        print("\n[TEST 10] Idempotencia en retiros")
        
        # Crear cuenta y depositar
        acc_id, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        self.wallet.deposito(
            account_id=acc_id,
            amount=Decimal('1000'),
            description="Depósito"
        )
        
        idempotency_key = f"withdraw_{self.test_id}"
        
        # Primer retiro
        tx_id1, tx_uuid1, is_dup1 = self.wallet.retiro(
            account_id=acc_id,
            amount=Decimal('200'),
            description="Retiro",
            idempotency_key=idempotency_key
        )
        
        self.assertFalse(is_dup1)
        
        # Segundo retiro (duplicado)
        tx_id2, tx_uuid2, is_dup2 = self.wallet.retiro(
            account_id=acc_id,
            amount=Decimal('200'),
            description="Retiro",
            idempotency_key=idempotency_key
        )
        
        self.assertTrue(is_dup2)
        self.assertEqual(tx_id1, tx_id2)
        
        # Verificar balance (debe ser 800, no 600)
        balance = self.wallet.obtener_balance(acc_id)
        self.assertEqual(balance['available_balance'], Decimal('800'))
        
        print("  ✓ Retiro duplicado detectado")
        print(f"    Balance correcto: $800 (no $600)")
    
    # =====================================================
    # TESTS - TRANSFERENCIAS (2 TRANSACCIONES)
    # =====================================================
    
    def test_11_transferencia_basica(self):
        """Test: Transferencia básica entre cuentas"""
        print("\n[TEST 11] Transferencia básica")
        
        # Crear 2 cuentas
        acc_id1, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        acc_id2, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user2_id,
            user_email=f"{self.user2_id}@test.com"
        )
        
        # Depositar en cuenta 1
        self.wallet.deposito(
            account_id=acc_id1,
            amount=Decimal('1000'),
            description="Depósito inicial"
        )
        
        # Transferir de cuenta 1 a cuenta 2
        tx_id_from, tx_id_to, tx_uuid_from, tx_uuid_to, is_dup = self.wallet.transferencia(
            from_account_id=acc_id1,
            to_account_id=acc_id2,
            amount=Decimal('400'),
            description="Transferencia test"
        )
        
        self.assertIsNotNone(tx_id_from)
        self.assertIsNotNone(tx_id_to)
        self.assertNotEqual(tx_id_from, tx_id_to)  # 2 transacciones diferentes
        self.assertFalse(is_dup)
        
        # Verificar balances
        balance1 = self.wallet.obtener_balance(acc_id1)
        balance2 = self.wallet.obtener_balance(acc_id2)
        
        self.assertEqual(balance1['available_balance'], Decimal('600'))
        self.assertEqual(balance2['available_balance'], Decimal('400'))
        
        print(f"  ✓ Transferencia exitosa: $400 COP")
        print(f"    Cuenta origen: ${balance1['available_balance']}")
        print(f"    Cuenta destino: ${balance2['available_balance']}")
        print(f"    2 transacciones creadas: {tx_id_from} (OUT) y {tx_id_to} (IN)")
    
    def test_12_transferencia_saldo_insuficiente(self):
        """Test: Rechazar transferencia con saldo insuficiente"""
        print("\n[TEST 12] Transferencia con saldo insuficiente")
        
        # Crear 2 cuentas
        acc_id1, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        acc_id2, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user2_id,
            user_email=f"{self.user2_id}@test.com"
        )
        
        # Depositar poco en cuenta 1
        self.wallet.deposito(
            account_id=acc_id1,
            amount=Decimal('100'),
            description="Depósito"
        )
        
        # Intentar transferir más
        with self.assertRaises(SaldoInsuficienteException):
            self.wallet.transferencia(
                from_account_id=acc_id1,
                to_account_id=acc_id2,
                amount=Decimal('500'),
                description="Transferencia excesiva"
            )
        
        # Verificar que los balances no cambiaron
        balance1 = self.wallet.obtener_balance(acc_id1)
        balance2 = self.wallet.obtener_balance(acc_id2)
        
        self.assertEqual(balance1['available_balance'], Decimal('100'))
        self.assertEqual(balance2['available_balance'], Decimal('0'))
        
        print("  ✓ Transferencia rechazada correctamente")
        print(f"    Balances sin cambios: ${balance1['available_balance']} y ${balance2['available_balance']}")
    
    def test_13_transferencia_idempotencia(self):
        """Test: Idempotencia en transferencias"""
        print("\n[TEST 13] Idempotencia en transferencias")
        
        # Crear 2 cuentas
        acc_id1, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        acc_id2, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user2_id,
            user_email=f"{self.user2_id}@test.com"
        )
        
        # Depositar
        self.wallet.deposito(
            account_id=acc_id1,
            amount=Decimal('1000'),
            description="Depósito"
        )
        
        idempotency_key = f"transfer_{self.test_id}"
        
        # Primera transferencia
        tx_id_from1, tx_id_to1, _, _, is_dup1 = self.wallet.transferencia(
            from_account_id=acc_id1,
            to_account_id=acc_id2,
            amount=Decimal('300'),
            description="Transferencia",
            idempotency_key=idempotency_key
        )
        
        self.assertFalse(is_dup1)
        
        # Segunda transferencia (duplicada)
        tx_id_from2, tx_id_to2, _, _, is_dup2 = self.wallet.transferencia(
            from_account_id=acc_id1,
            to_account_id=acc_id2,
            amount=Decimal('300'),
            description="Transferencia",
            idempotency_key=idempotency_key
        )
        
        self.assertTrue(is_dup2)
        self.assertEqual(tx_id_from1, tx_id_from2)
        
        # Verificar balances (debe ser 700 y 300, no 400 y 600)
        balance1 = self.wallet.obtener_balance(acc_id1)
        balance2 = self.wallet.obtener_balance(acc_id2)
        
        self.assertEqual(balance1['available_balance'], Decimal('700'))
        self.assertEqual(balance2['available_balance'], Decimal('300'))
        
        print("  ✓ Transferencia duplicada detectada")
        print(f"    Balances correctos: $700 y $300 (no $400 y $600)")
    
    def test_14_transferencia_misma_cuenta(self):
        """Test: Rechazar transferencia a la misma cuenta"""
        print("\n[TEST 14] Transferencia a misma cuenta")
        
        # Crear cuenta
        acc_id, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        # Depositar
        self.wallet.deposito(
            account_id=acc_id,
            amount=Decimal('1000'),
            description="Depósito"
        )
        
        # Intentar transferir a la misma cuenta
        with self.assertRaises(BilleteraException):
            self.wallet.transferencia(
                from_account_id=acc_id,
                to_account_id=acc_id,
                amount=Decimal('100'),
                description="Transferencia inválida"
            )
        
        print("  ✓ Transferencia a misma cuenta rechazada")
    
    # =====================================================
    # TESTS - ESTADO DE CUENTA
    # =====================================================
    
    def test_15_estado_cuenta(self):
        """Test: Obtener estado de cuenta"""
        print("\n[TEST 15] Estado de cuenta")
        
        # Crear cuenta
        acc_id, _ = self.wallet.crear_cuenta_para_usuario_externo(
            external_user_id=self.user1_id,
            user_email=f"{self.user1_id}@test.com"
        )
        
        # Realizar varias operaciones
        self.wallet.deposito(acc_id, Decimal('1000'), "Depósito 1")
        self.wallet.deposito(acc_id, Decimal('500'), "Depósito 2")
        self.wallet.retiro(acc_id, Decimal('200'), "Retiro 1")
        
        # Obtener estado
        estado = self.wallet.obtener_estado_cuenta(acc_id, limit=10)
        
        self.assertEqual(len(estado), 3)
        
        # Verificar que tiene debit o credit (no ambos)
        for tx in estado:
            if tx['transaction_type'] == 'deposito':
                self.assertGreater(tx['debit'], 0)
                self.assertEqual(tx['credit'], 0)
            elif tx['transaction_type'] == 'retiro':
                self.assertEqual(tx['debit'], 0)
                self.assertGreater(tx['credit'], 0)
        
        print(f"  ✓ Estado de cuenta obtenido: {len(estado)} transacciones")
        for tx in estado:
            print(f"    - {tx['transaction_type']}: debit={tx['debit']}, credit={tx['credit']}")
    
    # =====================================================
    # TESTS - VERIFICACIÓN DEL SISTEMA
    # =====================================================
    
    def test_16_verificar_balance_sistema(self):
        """Test: Verificar balance del sistema"""
        print("\n[TEST 16] Verificación de balance del sistema")
        
        check = self.wallet.verificar_balance_sistema()
        
        self.assertIn('is_balanced', check)
        self.assertIn('total_balance', check)
        self.assertIn('total_debits', check)
        self.assertIn('total_credits', check)
        
        # total_balance debe ser = total_debits - total_credits
        expected_balance = check['total_debits'] - check['total_credits']
        diff = abs(check['total_balance'] - expected_balance)
        
        self.assertLess(diff, Decimal('0.01'))  # Diferencia menor a 1 centavo
        
        print("  ✓ Sistema verificado:")
        print(f"    Total balances: ${check['total_balance']}")
        print(f"    Total debits: ${check['total_debits']}")
        print(f"    Total credits: ${check['total_credits']}")
        print(f"    Balanceado: {check['is_balanced']}")


def run_tests():
    """Ejecutar todos los tests"""
    # Crear suite de tests
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestBilleteraDigitalV2)
    
    # Ejecutar
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Resumen
    print("\n" + "="*70)
    print("RESUMEN DE TESTS")
    print("="*70)
    print(f"Total tests: {result.testsRun}")
    print(f"✓ Exitosos: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"✗ Fallidos: {len(result.failures)}")
    print(f"⚠ Errores: {len(result.errors)}")
    print("="*70)
    
    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_tests()
    exit(0 if success else 1)