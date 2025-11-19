"""
API DE BILLETERA DIGITAL - Integración con Sistema Padre
FastAPI con soporte para external_user_id
"""

from fastapi import FastAPI, HTTPException, Header, Depends
from pydantic import BaseModel, Field, model_validator
from typing_extensions import Self
from decimal import Decimal
from typing import Optional, List
import uvicorn
# Import the wallet implementation with direct user_id integration.
from core.wallet_digital import (
    BilleteraDigital,
    SaldoInsuficienteException,
    BilleteraException,
    CuentaInvalidaException,
    CuentaDuplicadaException
)

# =====================================================
# CONFIGURACIÓN
# =====================================================

app = FastAPI(
    title="Billetera Digital API",
    description="API REST para billetera digital - user_id alfanumérico (VARCHAR) - Integración directa con sistema padre",
    version="2.1.0"
)

wallet = BilleteraDigital()


# =====================================================
# MODELOS - INTEGRACIÓN CON SISTEMA PADRE
# =====================================================

class CreateWalletAccountRequest(BaseModel):
    """Request para crear cuenta desde sistema padre"""
    external_user_id: str = Field(
        ..., 
        example="user_12345",
        description="ID del usuario en el sistema padre"
    )
    user_email: Optional[str] = Field(
        None,
        example="usuario@ejemplo.com",
        description="Email del usuario (opcional, para logging)"
    )


class CreateWalletAccountResponse(BaseModel):
    account_id: int
    account_number: str
    external_user_id: str
    message: str = "Cuenta de billetera creada exitosamente"
    was_created: bool = Field(
        True,
        description="True si se creó nueva, False si ya existía"
    )
class CreateWalletAccountWithNumberRequest(BaseModel):
    """Request para crear cuenta donde se especifica el account_number"""
    external_user_id: str = Field(
        ..., 
        example="user_98765",
        description="ID del usuario en el sistema padre"
    )
    account_number: str = Field(
        ..., 
        example="ACC-EXT-987654321",
        description="Número de cuenta externo a guardar"
    )
    user_email: Optional[str] = Field(
        None,
        example="usuario@ejemplo.com",
        description="Email del usuario (opcional, para logging)"
    )

class CreateWalletAccountWithNumberResponse(BaseModel):
    account_id: int
    account_number: str
    external_user_id: str
    message: str = "Cuenta de billetera creada exitosamente con número externo"

class GetOrCreateAccountResponse(BaseModel):
    account_id: int
    account_number: str
    external_user_id: str
    available_balance: Decimal
    currency_code: str
    was_created: bool


class AccountInfoResponse(BaseModel):
    account_id: int
    account_number: str
    external_user_id: str
    status: str
    available_balance: Decimal
    currency_code: str
    last_transaction_at: Optional[str]


class BulkCreateAccountsRequest(BaseModel):
    """Request para crear múltiples cuentas (sincronización inicial)"""
    users: List[CreateWalletAccountRequest] = Field(
        ...,
        max_items=100,
        description="Lista de usuarios (máximo 100 por request)"
    )


class BulkCreateAccountsResponse(BaseModel):
    total_requested: int
    created: int
    already_existed: int
    errors: int
    results: List[dict]


# =====================================================
# MODELOS - TRANSACCIONES (PYDANTIC V2)
# =====================================================

class BalanceResponse(BaseModel):
    account_id: int
    available_balance: Decimal
    currency_code: str
    user_id: str


class DepositRequest(BaseModel):
    account_id: Optional[int] = Field(None, example=1)
    external_user_id: Optional[str] = Field(None, example="user_12345")
    amount: Decimal = Field(..., example=100.00, gt=0)
    description: str = Field(..., example="Depósito desde tarjeta")
    idempotency_key: Optional[str] = Field(None, example="deposit-uuid-123")
    
    @model_validator(mode='after')
    def validate_identifiers(self) -> Self:
        if self.account_id is None and not self.external_user_id:
            raise ValueError('Debe proveer account_id o external_user_id')
        return self


class WithdrawRequest(BaseModel):
    account_id: Optional[int] = Field(None, example=1)
    external_user_id: Optional[str] = Field(None, example="user_12345")
    amount: Decimal = Field(..., example=50.00, gt=0)
    description: str = Field(..., example="Retiro a banco")
    idempotency_key: Optional[str] = Field(None, example="withdraw-uuid-456")
    
    @model_validator(mode='after')
    def validate_identifiers(self) -> Self:
        if self.account_id is None and not self.external_user_id:
            raise ValueError('Debe proveer account_id o external_user_id')
        return self


class TransferRequest(BaseModel):
    from_account_id: Optional[int] = Field(None, example=1)
    from_external_user_id: Optional[str] = Field(None, example="user_12345")
    to_account_id: Optional[int] = Field(None, example=2)
    to_external_user_id: Optional[str] = Field(None, example="user_67890")
    amount: Decimal = Field(..., example=75.00, gt=0)
    description: str = Field(..., example="Pago a proveedor")
    idempotency_key: Optional[str] = Field(None, example="transfer-uuid-789")
    
    @model_validator(mode='after')
    def validate_identifiers(self) -> Self:
        if self.from_account_id is None and not self.from_external_user_id:
            raise ValueError('Debe proveer from_account_id o from_external_user_id')
        if self.to_account_id is None and not self.to_external_user_id:
            raise ValueError('Debe proveer to_account_id o to_external_user_id')
        return self


class TransactionResponse(BaseModel):
    transaction_id: int
    transaction_uuid: str
    is_duplicate: bool
    message: str

class ReconcileResponse(BaseModel):
    account_id: int
    available_balance: Decimal
    total_debit: Decimal
    total_credit: Decimal
    expected_balance: Decimal
    is_consistent: bool


# =====================================================
# HELPER FUNCTIONS
# =====================================================

def resolve_account_id(
    account_id: Optional[int],
    external_user_id: Optional[str]
) -> int:
    """
    Resolver account_id desde external_user_id si es necesario.
    El user_id ahora es VARCHAR y se usa directamente.
    """
    if account_id is not None:
        return account_id
    if external_user_id:
        # Usar el external_user_id directamente como user_id (VARCHAR)
        cuenta = wallet.obtener_cuenta_por_usuario(external_user_id)
        if not cuenta:
            raise HTTPException(
                status_code=404,
                detail=f"Usuario {external_user_id} no tiene cuenta de billetera"
            )
        return cuenta['account_id']
    raise HTTPException(
        status_code=400,
        detail="Debe proveer account_id o external_user_id"
    )


# =====================================================
# HEALTH CHECK
# =====================================================

@app.get("/", tags=["Health"])
def root():
    return {
        "status": "ok",
        "service": "Billetera Digital API",
        "version": "2.1.0",
        "user_id_type": "VARCHAR (alfanumérico)",
        "integration": "direct - user_id matches parent system"
    }


@app.get("/health", tags=["Health"])
def health_check():
    try:
        wallet.verificar_balance_sistema()
        return {
            "status": "healthy",
            "database": "connected"
        }
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Database error: {str(e)}"
        )


# =====================================================
# ENDPOINTS DE INTEGRACIÓN CON SISTEMA PADRE
# =====================================================

@app.post(
    "/wallet/accounts",
    response_model=CreateWalletAccountResponse,
    status_code=201,
    tags=["Wallet Integration"]
)
def create_wallet_account(request: CreateWalletAccountRequest):
    """
    **[SISTEMA PADRE → BILLETERA]**
    
    Crear cuenta de billetera para un usuario del sistema padre.
    
    El sistema padre debe llamar este endpoint cuando:
    - Un usuario se registra por primera vez
    - Un usuario solicita activar su billetera
    
    **Idempotente**: Si el usuario ya tiene cuenta, retorna la existente.
    """
    try:
        # Usar external_user_id directamente como user_id (VARCHAR)
        account_id, account_number, was_created = wallet.obtener_o_crear_cuenta(
            user_id=request.external_user_id
        )
        return CreateWalletAccountResponse(
            account_id=account_id,
            account_number=account_number,
            external_user_id=request.external_user_id,
            message="Cuenta nueva creada" if was_created else "Cuenta ya existía",
            was_created=was_created
        )
    except BilleteraException as e:
        raise HTTPException(status_code=400, detail=str(e))
# ... (Junto a @app.post("/wallet/accounts")) ...

@app.post(
    "/wallet/accounts/with-number",
    response_model=CreateWalletAccountWithNumberResponse,
    status_code=201,
    tags=["Wallet Integration"]
)
def create_wallet_account_with_number(request: CreateWalletAccountWithNumberRequest):
    """
    **[SISTEMA PADRE → BILLETERA]**
    
    Crear cuenta de billetera permitiendo al sistema padre especificar el
    `account_number`.
    
    **Nota**: Esta operación NO es idempotente por diseño (si el usuario ya tiene
    cuenta, fallará, y si el account_number ya está en uso, también fallará).
    """
    try:
        # Usar external_user_id directamente como user_id (VARCHAR)
        account_id = wallet.crear_cuenta_con_numero_externo(
            user_id=request.external_user_id,
            account_number=request.account_number
        )
        return CreateWalletAccountWithNumberResponse(
            account_id=account_id,
            account_number=request.account_number,
            external_user_id=request.external_user_id,
        )
    except CuentaDuplicadaException as e:
        # 409 Conflict: El usuario ya tiene una cuenta.
        raise HTTPException(status_code=409, detail=str(e))
    except BilleteraException as e:
        # 400 Bad Request: El número de cuenta ya está en uso o error DB.
        raise HTTPException(status_code=400, detail=str(e))

@app.get(
    "/wallet/accounts/by-user/{external_user_id}",
    response_model=AccountInfoResponse,
    tags=["Wallet Integration"]
)
def get_account_by_external_user(external_user_id: str):
    """
    **[SISTEMA PADRE → BILLETERA]**
    
    Obtener información de cuenta de billetera de un usuario.
    
    Retorna 404 si el usuario no tiene cuenta de billetera.
    """
    try:
        # Usar external_user_id directamente como user_id (VARCHAR)
        cuenta = wallet.obtener_cuenta_por_usuario(external_user_id)
        if not cuenta:
            raise HTTPException(
                status_code=404,
                detail=f"Usuario {external_user_id} no tiene cuenta de billetera"
            )
        # Incluir external_user_id en la respuesta para referencia
        cuenta['external_user_id'] = external_user_id
        
        # Convertir datetime a string si existe
        if cuenta.get('last_transaction_at'):
            cuenta['last_transaction_at'] = cuenta['last_transaction_at'].isoformat()
        
        return AccountInfoResponse(**cuenta)
    except BilleteraException as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post(
    "/wallet/accounts/get-or-create",
    response_model=GetOrCreateAccountResponse,
    tags=["Wallet Integration"]
)
def get_or_create_account(request: CreateWalletAccountRequest):
    """
    **[SISTEMA PADRE → BILLETERA]**
    
    Obtener cuenta existente o crear una nueva.
    
    Útil para operaciones que requieren que el usuario tenga cuenta
    pero no es seguro si ya la tiene.
    """
    try:
        # Usar external_user_id directamente como user_id (VARCHAR)
        account_id, account_number, was_created = wallet.obtener_o_crear_cuenta(
            user_id=request.external_user_id
        )
        # Obtener balance actual
        balance_info = wallet.obtener_balance(account_id)
        return GetOrCreateAccountResponse(
            account_id=account_id,
            account_number=account_number,
            external_user_id=request.external_user_id,
            available_balance=balance_info['available_balance'],
            currency_code=balance_info['currency_code'],
            was_created=was_created
        )
    except BilleteraException as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post(
    "/wallet/accounts/bulk",
    response_model=BulkCreateAccountsResponse,
    tags=["Wallet Integration"]
)
def bulk_create_accounts(request: BulkCreateAccountsRequest):
    """
    **[SISTEMA PADRE → BILLETERA]**
    
    Crear múltiples cuentas en batch (para sincronización inicial).
    
    Útil cuando:
    - Migración inicial de usuarios existentes
    - Sincronización periódica
    
    Máximo 100 usuarios por request.
    """
    results = []
    created_count = 0
    existed_count = 0
    error_count = 0
    
    for user_request in request.users:
        try:
            # Usar external_user_id directamente como user_id (VARCHAR)
            account_id, account_number, was_created = wallet.obtener_o_crear_cuenta(
                user_id=user_request.external_user_id
            )
            if was_created:
                created_count += 1
            else:
                existed_count += 1
            results.append({
                "external_user_id": user_request.external_user_id,
                "status": "created" if was_created else "already_existed",
                "account_id": account_id,
                "account_number": account_number,
                "error": None
            })
        except Exception as e:
            error_count += 1
            results.append({
                "external_user_id": user_request.external_user_id,
                "status": "error",
                "account_id": None,
                "account_number": None,
                "error": str(e)
            })
    
    return BulkCreateAccountsResponse(
        total_requested=len(request.users),
        created=created_count,
        already_existed=existed_count,
        errors=error_count,
        results=results
    )


# =====================================================
# ENDPOINTS DE BALANCE Y ESTADO
# =====================================================

@app.get(
    "/accounts/{account_id}/balance",
    response_model=BalanceResponse,
    tags=["Accounts"]
)
def get_balance_by_account_id(account_id: int):
    """Obtener balance por account_id"""
    try:
        balance = wallet.obtener_balance(account_id)
        print(balance)
        return BalanceResponse(**balance)
    except CuentaInvalidaException as e:
        raise HTTPException(status_code=404, detail=str(e))
    except BilleteraException as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get(
    "/wallet/balance/{external_user_id}",
    response_model=BalanceResponse,
    tags=["Wallet Integration"]
)
def get_balance_by_external_user(external_user_id: str):
    """
    **[SISTEMA PADRE → BILLETERA]**
    
    Obtener balance de un usuario por su external_user_id
    """
    try:
        account_id = resolve_account_id(None, external_user_id)
        balance = wallet.obtener_balance(account_id)
        return BalanceResponse(**balance)
    except CuentaInvalidaException as e:
        raise HTTPException(status_code=404, detail=str(e))
    except BilleteraException as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get(
    "/accounts/{account_id}/statement",
    tags=["Accounts"]
)
def get_account_statement(account_id: int, limit: int = 10):
    """Obtener estado de cuenta por account_id"""
    try:
        statement = wallet.obtener_estado_cuenta(account_id, limit)
        
        # Los campos debit, credit e impact ya vienen como float desde wallet_digital.py
        
        return {
            "account_id": account_id,
            "transactions": statement
        }
    except BilleteraException as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get(
    "/wallet/statement/{external_user_id}",
    tags=["Wallet Integration"]
)
def get_statement_by_external_user(external_user_id: str, limit: int = 10):
    """
    **[SISTEMA PADRE → BILLETERA]**
    
    Obtener estado de cuenta por external_user_id
    """
    try:
        account_id = resolve_account_id(None, external_user_id)
        statement = wallet.obtener_estado_cuenta(account_id, limit)
        
        # Los campos debit, credit e impact ya vienen como float desde wallet_digital.py
        
        return {
            "external_user_id": external_user_id,
            "account_id": account_id,
            "transactions": statement
        }
    except BilleteraException as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get(
    "/accounts/reconcile/{external_user_id}",
    response_model=ReconcileResponse,
    tags=["Accounts"]
)
def reconcile_account_by_external_user(external_user_id: str):
    """
    Verificar consistencia de la cuenta de un usuario
     available_balance vs Σ(debit) - Σ(credit).
    """
    try:
        account_id = resolve_account_id(None, external_user_id)
        data = wallet.verificar_balance_cuenta(account_id)
        return ReconcileResponse(**data)
    except CuentaInvalidaException as e:
        raise HTTPException(status_code=404, detail=str(e))
    except BilleteraException as e:
        raise HTTPException(status_code=400, detail=str(e))


# =====================================================
# ENDPOINTS DE TRANSACCIONES
# =====================================================

@app.post(
    "/transactions/deposit",
    response_model=TransactionResponse,
    status_code=201,
    tags=["Transactions"]
)
def deposit(request: DepositRequest):
    """
    Depositar fondos (soporta account_id o external_user_id)
    """
    try:
        account_id = resolve_account_id(
            request.account_id,
            request.external_user_id
        )
        
        tx_id, tx_uuid, is_dup = wallet.deposito(
            account_id=account_id,
            amount=request.amount,
            description=request.description,
            idempotency_key=request.idempotency_key
        )
        
        return TransactionResponse(
            transaction_id=tx_id,
            transaction_uuid=tx_uuid,
            is_duplicate=is_dup,
            message="Depósito duplicado detectado" if is_dup else "Depósito exitoso"
        )
    except BilleteraException as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post(
    "/transactions/withdraw",
    response_model=TransactionResponse,
    status_code=201,
    tags=["Transactions"]
)
def withdraw(request: WithdrawRequest):
    """
    Retirar fondos (soporta account_id o external_user_id)
    """
    try:
        account_id = resolve_account_id(
            request.account_id,
            request.external_user_id
        )
        
        tx_id, tx_uuid, is_dup = wallet.retiro(
            account_id=account_id,
            amount=request.amount,
            description=request.description,
            idempotency_key=request.idempotency_key
        )
        
        return TransactionResponse(
            transaction_id=tx_id,
            transaction_uuid=tx_uuid,
            is_duplicate=is_dup,
            message="Retiro duplicado detectado" if is_dup else "Retiro exitoso"
        )
    except SaldoInsuficienteException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except BilleteraException as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post(
    "/transactions/transfer",
    response_model=TransactionResponse,
    status_code=201,
    tags=["Transactions"]
)
def transfer(request: TransferRequest):
    """
    Transferir fondos (soporta account_id o external_user_id)
    """
    try:
        from_account_id = resolve_account_id(
            request.from_account_id,
            request.from_external_user_id
        )
        
        to_account_id = resolve_account_id(
            request.to_account_id,
            request.to_external_user_id
        )
        
        tx_id_from, tx_id_to, tx_uuid_from, tx_uuid_to, is_dup = wallet.transferencia(
            from_account_id=from_account_id,
            to_account_id=to_account_id,
            amount=request.amount,
            description=request.description,
            idempotency_key=request.idempotency_key
        )

        
        return TransactionResponse(
            transaction_id=tx_id_from,
            transaction_uuid=tx_uuid_from,
            is_duplicate=is_dup,
            message="Transferencia duplicada detectada" if is_dup else "Transferencia exitosa"
        )
    except SaldoInsuficienteException as e:
        raise HTTPException(status_code=400, detail=str(e))
    except BilleteraException as e:
        raise HTTPException(status_code=400, detail=str(e))


# =====================================================
# ENDPOINTS DE ADMINISTRACIÓN
# =====================================================

@app.get("/admin/system-balance", tags=["Admin"])
def system_balance():
    """Verificar balance del sistema"""
    try:
        check = wallet.verificar_balance_sistema()
        # Calcular diferencia (debitos - creditos). El esquema actual no devuelve 'difference'
        total_debits = float(check.get('total_debits', 0))
        total_credits = float(check.get('total_credits', 0))
        difference = total_debits - total_credits
        return {
            "is_balanced": check.get('is_balanced', False),
            "total_debits": total_debits,
            "total_credits": total_credits,
            "difference": difference,
            "status": "✅ OK" if check.get('is_balanced', False) else "⚠️ DESBALANCEADO"
        }
    except BilleteraException as e:
        raise HTTPException(status_code=500, detail=str(e))


# =====================================================
# MAIN
# =====================================================

if __name__ == "__main__":
    print("\n" + "="*70)
    print("🚀 INICIANDO API DE BILLETERA DIGITAL")
    print("   Versión 2.1 - user_id alfanumérico (VARCHAR)")
    print("="*70)
    print("\n📚 Documentación automática:")
    print("   http://localhost:8000/docs  (Swagger UI)")
    print("   http://localhost:8000/redoc (ReDoc)")
    print("\n✅ Health check:")
    print("   http://localhost:8000/health")
    print("\n🔗 Endpoints de integración:")
    print("   POST /wallet/accounts          - Crear cuenta para usuario")
    print("   GET  /wallet/accounts/by-user  - Obtener cuenta por user_id")
    print("   POST /wallet/accounts/bulk     - Crear cuentas en batch")
    print("\n💡 Nota: user_id es VARCHAR - mismo valor que sistema padre")
    print("\n" + "="*70 + "\n")
    
    uvicorn.run(
        "api.wallet_api:app",
        host="0.0.0.0",
        port=8000,
        #reload=True,
        log_level="debug",
        timeout_keep_alive=60
    )