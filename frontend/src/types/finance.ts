export interface Movimiento {
  id: number;
  fecha: string;
  descripcion: string;
  importe: number;
  categoria: string;
  entidad: string;
}

export interface ResumenMensual {
  mes: string;
  ingresos: number;
  gastos: number;
  ahorro: number;
}

export interface ResumenCategoria {
  categoria: string;
  total: number;
  porcentaje: number;
}

export interface ResumenEntidad {
  entidad: string;
  saldo: number;
}

export interface Posicion {
  id: number;
  ticker: string;
  nombre: string;
  tipo: 'Acción' | 'Cripto' | 'ETF' | 'Fondo';
  broker: string;
  cantidad: number;
  precio_compra: number;
  precio_actual: number;
  valor_actual: number;
  coste: number;
  pnl: number;
  pnl_porcentaje: number;
  abierta: boolean;
}

export interface ResumenCartera {
  valor_actual: number;
  coste_total: number;
  pnl_total: number;
  pnl_porcentaje: number;
}

export interface TickerSearch {
  symbol: string;
  name: string;
  exchange: string;
}

export interface TickerPrice {
  symbol: string;
  price: number;
  change: number;
  change_percent: number;
  currency: string;
}

export interface MovimientosFilters {
  entidad?: string;
  categoria?: string;
  fecha_desde?: string;
  fecha_hasta?: string;
  anio?: number;
  mes?: number;
  page?: number;
  limit?: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  pages: number;
}

export interface ImportPreview {
  nuevos: Movimiento[];
  duplicados: Movimiento[];
  total_nuevos: number;
  total_duplicados: number;
}

export type Entidad = 'ING' | 'Revolut' | 'Bankinter' | 'BBVA' | 'Santander' | 'CaixaBank' | 'Otro';
