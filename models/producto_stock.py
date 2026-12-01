"""Existencias derivadas de los movimientos confirmados, sin saldo persistido."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class ProductoStock:
    id_producto: int
    codigo: str
    nombre: str
    categoria: str
    stock_minimo: int
    precio_venta: Decimal
    ingresadas: int
    vendidas: int
    proveedor: str = ''
    precio_compra: Decimal | None = None

    @property
    def stock(self):
        return self.ingresadas - self.vendidas

    @property
    def umbral_preventivo(self):
        """Anticipa reposición hasta 2,5 veces el mínimo (mínimo 5: hasta 12)."""
        return max(self.stock_minimo + 2, (self.stock_minimo * 5) // 2)

    @property
    def estado(self):
        if self.stock <= 0 or self.stock <= self.stock_minimo:
            return 'Crítico'
        if self.stock <= self.umbral_preventivo:
            return 'Bajo'
        return 'Óptimo'

    @property
    def alerta(self):
        if self.stock < 0:
            return 'Saldo negativo: revisar ingresos y ventas'
        if self.stock == 0:
            return 'Sin existencias'
        if self.stock < self.stock_minimo:
            return 'Stock por debajo del mínimo'
        if self.stock == self.stock_minimo:
            return 'Stock en el mínimo'
        if self.stock <= self.umbral_preventivo:
            return f'Próximo al mínimo: quedan {self.stock - self.stock_minimo} unidades de margen'
        return ''
