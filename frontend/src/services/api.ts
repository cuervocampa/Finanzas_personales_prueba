import type {
  Movimiento,
  ResumenMensual,
  ResumenCategoria,
  ResumenEntidad,
  Posicion,
  ResumenCartera,
  TickerSearch,
  TickerPrice,
  MovimientosFilters,
  PaginatedResponse,
  ImportPreview,
} from '@/types/finance';

const API_BASE = 'http://localhost:8000';

async function fetchAPI<T>(endpoint: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${endpoint}`, {
    headers: {
      'Content-Type': 'application/json',
    },
    ...options,
  });
  
  if (!response.ok) {
    throw new Error(`API Error: ${response.status} ${response.statusText}`);
  }
  
  return response.json();
}

// Movimientos
export async function getMovimientos(filters: MovimientosFilters = {}): Promise<PaginatedResponse<Movimiento>> {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== '') {
      params.append(key, String(value));
    }
  });
  return fetchAPI(`/movimientos?${params.toString()}`);
}

export async function createMovimiento(movimiento: Omit<Movimiento, 'id'>): Promise<Movimiento> {
  return fetchAPI('/movimientos', {
    method: 'POST',
    body: JSON.stringify(movimiento),
  });
}

export async function updateMovimiento(id: number, data: Partial<Movimiento>): Promise<Movimiento> {
  return fetchAPI(`/movimientos/${id}`, {
    method: 'PUT',
    body: JSON.stringify(data),
  });
}

export async function deleteMovimiento(id: number): Promise<void> {
  await fetchAPI(`/movimientos/${id}`, { method: 'DELETE' });
}

// Resúmenes
export async function getResumenMensual(): Promise<ResumenMensual[]> {
  return fetchAPI('/movimientos/resumen/mensual');
}

export async function getResumenCategorias(): Promise<ResumenCategoria[]> {
  return fetchAPI('/movimientos/resumen/categorias');
}

export async function getResumenEntidades(): Promise<ResumenEntidad[]> {
  return fetchAPI('/movimientos/resumen/entidades');
}

// Import
export async function importMovimientos(file: File, entidad: string): Promise<ImportPreview> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('entidad', entidad);
  
  const response = await fetch(`${API_BASE}/import/movimientos`, {
    method: 'POST',
    body: formData,
  });
  
  if (!response.ok) {
    throw new Error(`Import Error: ${response.status}`);
  }
  
  return response.json();
}

export async function confirmImport(movimientos: Movimiento[]): Promise<{ imported: number }> {
  return fetchAPI('/import/movimientos/confirm', {
    method: 'POST',
    body: JSON.stringify({ movimientos }),
  });
}

// Posiciones
export async function getPosiciones(soloAbiertas = false): Promise<Posicion[]> {
  const params = soloAbiertas ? '?solo_abiertas=true' : '';
  return fetchAPI(`/posiciones${params}`);
}

export async function getResumenCartera(): Promise<ResumenCartera> {
  return fetchAPI('/posiciones/resumen');
}

// Import Posiciones
export async function importPosiciones(file: File): Promise<{ imported: number }> {
  const formData = new FormData();
  formData.append('file', file);
  
  const response = await fetch(`${API_BASE}/import/posiciones`, {
    method: 'POST',
    body: formData,
  });
  
  if (!response.ok) {
    throw new Error(`Import Error: ${response.status}`);
  }
  
  return response.json();
}

// Yahoo Finance
export async function searchTicker(query: string): Promise<TickerSearch[]> {
  return fetchAPI(`/yahoo/search?q=${encodeURIComponent(query)}`);
}

export async function getTickerPrice(symbol: string): Promise<TickerPrice> {
  return fetchAPI(`/yahoo/price/${encodeURIComponent(symbol)}`);
}
