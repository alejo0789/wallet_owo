"""
Billetera Digital - Versión con user_id directo
Integración directa con sistema padre usando user_id (BIGINT)

"""

import mysql.connector
from decimal import Decimal
from typing import Tuple, List, Dict, Optional
import logging
import time
import random
import os
import uuid
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# =====================================================
# UTILIDADES
# =====================================================

def round_decimal(value: Decimal, decimals: int = 4) -> Decimal:
    """
    Redondea un Decimal al número especificado de decimales.
    Esto previene errores de 'Out of range' en la base de datos.
    """
    return Decimal(str(round(float(value), decimals)))


# =====================================================
# EXCEPCIONES
# =====================================================

class BilleteraException(Exception):
    pass

class SaldoInsuficienteException(BilleteraException):
    pass

class LockException(BilleteraException):
    pass

class CuentaInvalidaException(BilleteraException):
    pass

class CuentaDuplicadaException(BilleteraException):
    """Usuario ya tiene cuenta creada"""
    pass


# =====================================================
# CONFIGURACIÓN
# =====================================================

def get_db_config():
    required_vars = ['DB_HOST', 'DB_USER', 'DB_NAME']
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    
    if missing_vars:
        raise ValueError(f"Faltan variables de entorno: {', '.join(missing_vars)}")
    
    return {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': int(os.getenv('DB_PORT', 3306)),
        'user': os.getenv('DB_USER'),
        'password': os.getenv('DB_PASSWORD'),
        'database': os.getenv('DB_NAME'),
        'autocommit': False
    }

DB_CONFIG = get_db_config()
MAX_RETRIES = int(os.getenv('MAX_RETRIES', 5))
RETRY_BASE_WAIT = float(os.getenv('RETRY_BASE_WAIT', 0.1))


# =====================================================
# DECORADOR DE RETRY
# =====================================================

def retry_on_deadlock(max_retries=MAX_RETRIES):
    def decorator(func):
        def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                    
                except mysql.connector.Error as e:
                    if e.errno in (1213, 1205):
                        last_exception = e
                        if attempt < max_retries - 1:
                            wait_time = (RETRY_BASE_WAIT * (2 ** attempt)) + (random.random() * 0.1)
                            error_type = "Deadlock" if e.errno == 1213 else "Lock timeout"
                            logger.warning(f"{error_type} (intento {attempt + 1}/{max_retries}), reintentando...")
                            time.sleep(wait_time)
                            continue
                        else:
                            raise BilleteraException(f"Error persistente después de {max_retries} intentos")
                    else:
                        raise
                        
            raise last_exception
            
        return wrapper
    return decorator


# =====================================================
# CLASE BILLETERA CON USER_ID
# =====================================================

class BilleteraDigital:
    """
    Billetera Digital con user_id alfanumérico del sistema padre
    
    Estructura:
    - user_id (VARCHAR) viene del sistema padre - mantiene el mismo valor
    - Cada user_id solo puede tener 1 cuenta
    - Transacciones con DEBIT/CREDIT
    """
    
    def __init__(self, **kwargs):
        self.config = {**DB_CONFIG, **kwargs}
        logger.info("Billetera iniciada con user_id alfanumérico y DEBIT/CREDIT")
    
    def _get_connection(self):
        try:
            return mysql.connector.connect(**self.config)
        except mysql.connector.Error as e:
            logger.error(f"Error al conectar a MySQL: {e}")
            raise BilleteraException(f"No se pudo conectar a la base de datos: {e}")
    
    def _check_duplicate(self, conn, idempotency_key: str) -> Tuple[bool, int, str]:
        """Verificar si existe una transacción con este idempotency_key"""
        cursor = conn.cursor()
        try:
            cursor.execute("""
                SELECT id, transaction_uuid 
                FROM transactions 
                WHERE idempotency_key = %s
                  AND status = 'completed'
                LIMIT 1
            """, (idempotency_key,))
            
            result = cursor.fetchone()
            if result:
                return True, result[0], result[1]
            return False, None, None
        finally:
            cursor.close()
    
    # =====================================================
    # GESTIÓN DE CUENTAS
    # =====================================================
    
    def crear_cuenta(self, user_id: str) -> Tuple[int, str]:
        """
        Crear cuenta para un usuario del sistema padre
        
        Args:
            user_id: ID alfanumérico del usuario en el sistema padre (VARCHAR)
        
        Returns:
            (account_id, account_number)
        
        Raises:
            CuentaDuplicadaException: Si el usuario ya tiene cuenta
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            # Verificar si ya existe
            cursor.execute(
                "SELECT id, account_number FROM accounts WHERE user_id = %s",
                (user_id,)
            )
            existing = cursor.fetchone()
            
            if existing:
                raise CuentaDuplicadaException(
                    f"Usuario {user_id} ya tiene cuenta: {existing[1]}"
                )
            
            # Crear cuenta
            cursor.execute(
                "CALL crear_cuenta(%s, @account_id, @account_number)",
                (user_id,)
            )
            
            cursor.execute("SELECT @account_id, @account_number")
            result = cursor.fetchone()
            
            account_id = result[0]
            account_number = result[1]
            
            conn.commit()
            
            logger.info(
                f"✓ Cuenta creada para usuario {user_id}: "
                f"{account_number} (ID: {account_id})"
            )
            return account_id, account_number
            
        except CuentaDuplicadaException:
            conn.rollback()
            raise
        except mysql.connector.Error as e:
            conn.rollback()
            logger.error(f"Error al crear cuenta: {e}")
            raise BilleteraException(f"Error al crear cuenta: {e}")
        finally:
            cursor.close()
            conn.close()
    

    # =====================================================
    # Crear cuenta con numero de cuenta externo y user id
    # =====================================================
    def crear_cuenta_con_numero_externo(self, user_id: str, account_number: str) -> int:
        """
        Crear cuenta permitiendo al sistema padre especificar el account_number.
        
        Args:
            user_id: ID alfanumérico del usuario en el sistema padre (VARCHAR)
            account_number: Número de cuenta deseado (VARCHAR)
        
        Returns:
            account_id
        
        Raises:
            CuentaDuplicadaException: Si el usuario ya tiene cuenta.
            BilleteraException: Si el account_number ya está en uso u otro error.
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            # Verificar si ya existe cuenta para este user_id
            cursor.execute(
                "SELECT id FROM accounts WHERE user_id = %s",
                (user_id,)
            )
            if cursor.fetchone():
                raise CuentaDuplicadaException(
                    f"Usuario {user_id} ya tiene cuenta creada"
                )
            
            # Llamar al nuevo procedimiento almacenado
            cursor.execute(
                "CALL crear_cuenta_con_numero_fijo(%s, %s, @account_id)",
                (user_id, account_number)
            )
            
            cursor.execute("SELECT @account_id")
            result = cursor.fetchone()
            
            account_id = result[0]
            
            conn.commit()
            
            logger.info(
                f"✓ Cuenta creada con número externo para usuario {user_id}: "
                f"{account_number} (ID: {account_id})"
            )
            return account_id
            
        except CuentaDuplicadaException:
            conn.rollback()
            raise
        except mysql.connector.Error as e:
            conn.rollback()
            error_msg = str(e)
            if 'El número de cuenta proporcionado ya está en uso' in error_msg:
                 raise BilleteraException(
                     f"Error al crear cuenta: El número de cuenta '{account_number}' ya está en uso"
                 )
            logger.error(f"Error al crear cuenta con número externo: {e}")
            raise BilleteraException(f"Error al crear cuenta: {e}")
        finally:
            cursor.close()
            conn.close()


    # =====================================================
    # Consultar existencia de cuenta
    # =====================================================
    def obtener_cuenta_por_usuario(self, user_id: str) -> Optional[Dict]:
        """
        Obtener información de cuenta de un usuario
        
        Returns:
            Dict con account_id, account_number, status, balance o None si no existe
        """
        conn = self._get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            cursor.execute("""
                SELECT 
                    a.id as account_id,
                    a.account_number,
                    a.user_id,
                    a.status,
                    ab.available_balance,
                    ab.currency_code,
                    ab.last_transaction_at
                FROM accounts a
                LEFT JOIN account_balances ab ON a.id = ab.account_id
                WHERE a.user_id = %s
            """, (user_id,))
            
            return cursor.fetchone()
            
        finally:
            cursor.close()
            conn.close()
    
    def obtener_o_crear_cuenta(self, user_id: str) -> Tuple[int, str, bool]:
        """
        Obtener cuenta existente o crear una nueva
        
        Returns:
            (account_id, account_number, was_created)
        """
        # Intentar obtener existente
        cuenta = self.obtener_cuenta_por_usuario(user_id)
        
        if cuenta:
            return cuenta['account_id'], cuenta['account_number'], False
        
        # Crear nueva
        account_id, account_number = self.crear_cuenta(user_id)
        return account_id, account_number, True
    
    # =====================================================
    # CONSULTAS
    # =====================================================
    
    def obtener_balance(self, account_id: int) -> Dict:
        """Obtener balance de cuenta"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                "CALL obtener_balance(%s, @balance, @currency, @user_id)",
                (account_id,)
            )
            
            cursor.execute("SELECT @balance, @currency, @user_id")
            result = cursor.fetchone()
            
            if result and result[0] is not None:
                return {
                    'account_id': account_id,
                    
                    'available_balance': Decimal(str(result[0])),
                    'currency_code': result[1],
                    'user_id': result[2]
                }
            else:
                raise CuentaInvalidaException(f"Cuenta {account_id} no encontrada")
        finally:
            cursor.close()
            conn.close()
    
    def obtener_estado_cuenta(self, account_id: int, limit: int = 10) -> List[Dict]:
        """Obtener estado de cuenta con transacciones"""
        conn = self._get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            cursor.execute(
                "CALL obtener_estado_cuenta(%s, %s)",
                (account_id, limit)
            )
            
            results = cursor.fetchall()
            
            # Calcular balance después de cada transacción
            for tx in results:
                # Convertir siempre a float, usando 0.0 si es None
                debit = float(tx.get('debit', 0) or 0)
                credit = float(tx.get('credit', 0) or 0)
                
                tx['debit'] = debit
                tx['credit'] = credit
                tx['impact'] = debit - credit
            
            return results
        finally:
            cursor.close()
            conn.close()
    
    # =====================================================
    # TRANSACCIONES
    # =====================================================
    
    @retry_on_deadlock()
    def deposito(
        self,
        account_id: int,
        amount: Decimal,
        description: str = "Depósito",
        idempotency_key: str = None
    ) -> Tuple[int, str, bool]:
        """Depositar fondos con idempotencia"""
        if idempotency_key is None:
            idempotency_key = str(uuid.uuid4())
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            is_dup, tx_id, tx_uuid = self._check_duplicate(conn, idempotency_key)
            if is_dup:
                logger.info(f"⚠️  Depósito duplicado detectado: {idempotency_key}")
                return tx_id, tx_uuid, True
            
            cursor.execute(
                "CALL deposito(%s, %s, %s, %s, @tx_id, @tx_uuid, @success, @error)",
                (account_id, float(round_decimal(amount)), description, idempotency_key)
            )
            
            cursor.execute("SELECT @tx_id, @tx_uuid, @success, @error")
            result = cursor.fetchone()
            
            transaction_id = result[0]
            transaction_uuid = result[1]
            success = result[2]
            error_msg = result[3]
            
            if not success or success == 0:
                error_text = error_msg if error_msg else "Error desconocido"
                raise BilleteraException(f"Error en depósito: {error_text}")
            
            conn.commit()
            logger.info(f"✓ Depósito: ${amount} COP → Cuenta {account_id} (DEBIT)")
            return transaction_id, transaction_uuid, False
            
        except BilleteraException:
            conn.rollback()
            raise
        except mysql.connector.Error as e:
            conn.rollback()
            # Manejar clave duplicada por idempotencia (errno 1062)
            if e.errno == 1062 and idempotency_key:
                # Buscar transacción existente para devolverla
                try:
                    dup_cursor = conn.cursor()
                    dup_cursor.execute("""
                        SELECT id, transaction_uuid
                        FROM transactions
                        WHERE idempotency_key = %s
                          AND status = 'completed'
                        LIMIT 1
                    """, (idempotency_key,))
                    row = dup_cursor.fetchone()
                    if row:
                        return row[0], row[1], True
                finally:
                    dup_cursor.close()
            if e.errno in (1213, 1205):
                raise
            logger.error(f"Error MySQL en depósito: {e}")
            raise BilleteraException(f"Error en depósito: {e}")
        finally:
            cursor.close()
            conn.close()
    
    @retry_on_deadlock()
    def retiro(
        self,
        account_id: int,
        amount: Decimal,
        description: str = "Retiro",
        idempotency_key: str = None
    ) -> Tuple[int, str, bool]:
        """Retirar fondos con idempotencia"""
        if idempotency_key is None:
            idempotency_key = str(uuid.uuid4())
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            is_dup, tx_id, tx_uuid = self._check_duplicate(conn, idempotency_key)
            if is_dup:
                logger.info(f"⚠️  Retiro duplicado detectado: {idempotency_key}")
                return tx_id, tx_uuid, True
            
            cursor.execute(
                "CALL retiro(%s, %s, %s, %s, @tx_id, @tx_uuid, @success, @error)",
                (account_id, float(round_decimal(amount)), description, idempotency_key)
            )
            
            cursor.execute("SELECT @tx_id, @tx_uuid, @success, @error")
            result = cursor.fetchone()
            
            transaction_id = result[0]
            transaction_uuid = result[1]
            success = result[2]
            error_msg = result[3]
            
            if not success or success == 0:
                error_text = error_msg if error_msg else "Error desconocido"
                if error_msg and 'Saldo insuficiente' in error_msg:
                    raise SaldoInsuficienteException(error_text)
                else:
                    raise BilleteraException(f"Error en retiro: {error_text}")
            
            conn.commit()
            logger.info(f"✓ Retiro: ${amount} COP de Cuenta {account_id} (CREDIT)")
            return transaction_id, transaction_uuid, False
            
        except (SaldoInsuficienteException, BilleteraException):
            conn.rollback()
            raise
        except mysql.connector.Error as e:
            conn.rollback()
            # Manejar clave duplicada por idempotencia
            if e.errno == 1062 and idempotency_key:
                try:
                    dup_cursor = conn.cursor()
                    dup_cursor.execute("""
                        SELECT id, transaction_uuid
                        FROM transactions
                        WHERE idempotency_key = %s
                          AND status = 'completed'
                        LIMIT 1
                    """, (idempotency_key,))
                    row = dup_cursor.fetchone()
                    if row:
                        return row[0], row[1], True
                finally:
                    dup_cursor.close()
            if e.errno in (1213, 1205):
                raise
            logger.error(f"Error MySQL en retiro: {e}")
            raise BilleteraException(f"Error en retiro: {e}")
        finally:
            cursor.close()
            conn.close()
    
    @retry_on_deadlock()
    def transferencia(
        self,
        from_account_id: int,
        to_account_id: int,
        amount: Decimal,
        description: str = "Transferencia",
        idempotency_key: str = None
    ) -> Tuple[int, int, str, str, bool]:
        """Transferir fondos (2 transacciones)"""
        if idempotency_key is None:
            idempotency_key = str(uuid.uuid4())
        
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            is_dup, tx_id, tx_uuid = self._check_duplicate(conn, idempotency_key)
            if is_dup:
                logger.info(f"⚠️  Transferencia duplicada detectada: {idempotency_key}")
                cursor.execute("""
                    SELECT related_transaction_id, transaction_uuid
                    FROM transactions
                    WHERE id = %s
                """, (tx_id,))
                result = cursor.fetchone()
                tx_id_to = result[0] if result else None
                tx_uuid_to = result[1] if result else None
                return tx_id, tx_id_to, tx_uuid, tx_uuid_to, True
            
            cursor.execute("""
                CALL transferencia(
                    %s, %s, %s, %s, %s,
                    @tx_id_from, @tx_id_to, @tx_uuid_from, @tx_uuid_to,
                    @success, @error
                )
            """, (from_account_id, to_account_id, float(round_decimal(amount)), description, idempotency_key))
            
            cursor.execute("""
                SELECT @tx_id_from, @tx_id_to, @tx_uuid_from, @tx_uuid_to, 
                       @success, @error
            """)
            result = cursor.fetchone()
            
            tx_id_from = result[0]
            tx_id_to = result[1]
            tx_uuid_from = result[2]
            tx_uuid_to = result[3]
            success = result[4]
            error_msg = result[5]
            
            if not success or success == 0:
                error_text = error_msg if error_msg else "Error desconocido"
                if error_msg and 'Saldo insuficiente' in error_msg:
                    raise SaldoInsuficienteException(error_text)
                elif error_msg and 'Timeout' in error_msg:
                    raise LockException(error_text)
                else:
                    raise BilleteraException(f"Error en transferencia: {error_text}")
            
            conn.commit()
            logger.info(
                f"✓ Transferencia: ${amount} COP "
                f"({from_account_id} CREDIT → {to_account_id} DEBIT)"
            )
            return tx_id_from, tx_id_to, tx_uuid_from, tx_uuid_to, False
            
        except (SaldoInsuficienteException, LockException, BilleteraException):
            conn.rollback()
            raise
        except mysql.connector.Error as e:
            conn.rollback()
            # Manejar duplicado por idempotencia (errno 1062)
            if e.errno == 1062 and idempotency_key:
                try:
                    dup_cursor = conn.cursor()
                    dup_cursor.execute("""
                        SELECT id, transaction_uuid, related_transaction_id
                        FROM transactions
                        WHERE idempotency_key = %s
                          AND status = 'completed'
                        LIMIT 1
                    """, (idempotency_key,))
                    row = dup_cursor.fetchone()
                    if row:
                        tx_id_from_dup = row[0]
                        tx_uuid_from_dup = row[1]
                        tx_id_to_dup = row[2]
                        # Buscar UUID de la segunda transacción
                        uuid_to_dup = None
                        if tx_id_to_dup:
                            dup_cursor.execute("""
                                SELECT transaction_uuid FROM transactions WHERE id = %s
                            """, (tx_id_to_dup,))
                            uuid_row = dup_cursor.fetchone()
                            if uuid_row:
                                uuid_to_dup = uuid_row[0]
                        return tx_id_from_dup, tx_id_to_dup, tx_uuid_from_dup, uuid_to_dup, True
                finally:
                    dup_cursor.close()
            if e.errno in (1213, 1205):
                raise
            logger.error(f"Error MySQL en transferencia: {e}")
            raise BilleteraException(f"Error en transferencia: {e}")
        finally:
            cursor.close()
            conn.close()
    
    # =====================================================
    # VERIFICACIÓN
    # =====================================================
    
    def verificar_balance_sistema(self) -> Dict:
        """Verificar balance del sistema"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                CALL verificar_balance_sistema(
                    @balanced, @total_balance, @total_accounts, 
                    @debits, @credits
                )
            """)
            
            cursor.execute("""
                SELECT @balanced, @total_balance, @total_accounts, 
                       @debits, @credits
            """)
            result = cursor.fetchone()
            
            return {
                'is_balanced': bool(result[0]),
                'total_balance': Decimal(str(result[1])) if result[1] else Decimal('0'),
                'total_accounts': result[2] or 0,
                'total_debits': Decimal(str(result[3])) if result[3] else Decimal('0'),
                'total_credits': Decimal(str(result[4])) if result[4] else Decimal('0')
            }
        finally:
            cursor.close()
            conn.close()
    def verificar_balance_cuenta(self, account_id: int) -> Dict:
        """
        Verifica la consistencia del balance de UNA cuenta:
        available_balance  vs  (SUM(debit) - SUM(credit))
        """
        conn = self._get_connection()
        cur = conn.cursor()
        try:
            # 1) balance disponible
            cur.execute("""
                SELECT available_balance
                FROM account_balances
                WHERE account_id = %s
            """, (account_id,))
            row = cur.fetchone()
            if not row:
                raise CuentaInvalidaException(f"Cuenta {account_id} no encontrada")
            available_balance = Decimal(str(row[0]))

            # 2) sumatorias de movimientos asentados
            cur.execute("""
                SELECT
                    COALESCE(SUM(debit), 0)  AS total_debit,
                    COALESCE(SUM(credit), 0) AS total_credit
                FROM transactions
                WHERE account_id = %s
                  AND status = 'completed'
            """, (account_id,))
            td, tc = cur.fetchone()
            total_debit  = Decimal(str(td))
            total_credit = Decimal(str(tc))

            # 3) balance esperado por movimientos
            expected_balance = total_debit - total_credit

            return {
                "account_id": account_id,
                "available_balance": available_balance,
                "total_debit": total_debit,
                "total_credit": total_credit,
                "expected_balance": expected_balance,
                "is_consistent": (available_balance == expected_balance)
            }
        finally:
            cur.close()
            conn.close()


if __name__ == "__main__":
    print("\n✅ Billetera Digital con user_id alfanumérico y DEBIT/CREDIT")
    print("=" * 60)
    print("\nCaracterísticas:")
    print("  1. ✓ user_id (VARCHAR) del sistema padre")
    print("  2. ✓ 1 cuenta por usuario")
    print("  3. ✓ Transacciones DEBIT/CREDIT")
    print("  4. ✓ Idempotencia completa")
    print("\nUso básico:")
    print("  wallet = BilleteraDigital()")
    print("  ")
    print("  # Crear cuenta (user_id alfanumérico del sistema padre)")
    print("  acc_id, acc_num = wallet.crear_cuenta(user_id='user_12345')")
    print("  ")
    print("  # Depósito")
    print("  wallet.deposito(account_id=acc_id, amount=Decimal('1000'))")
    print()