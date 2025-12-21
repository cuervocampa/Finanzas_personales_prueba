from dataclasses import dataclass
from typing import Optional


@dataclass
class Movimiento:
    """
    Representa un movimiento financiero ya normalizado.
    """
    fecha: str                # ISO 'YYYY-MM-DD'
    cuenta: str
    entidad: str
    descripcion: str
    importe: float
    saldo: Optional[float] = None
    ticker: Optional[str] = None
    movimiento: Optional[str] = None      # tipo: cargo, abono, compra, etc.
    categoria: Optional[str] = None

    # Derivados (pueden calcularse a partir de fecha)
    anio: Optional[int] = None
    mes: Optional[int] = None
    dia_semana: Optional[int] = None
    tipo_operacion: Optional[str] = None  # tarjeta, transferencia, etc.

    # hash_unico lo usaremos para detectar duplicados
    hash_unico: Optional[str] = None
