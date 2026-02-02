# Backend API - Finanzas Personales

API REST construida con FastAPI que replica toda la lógica de la aplicación Streamlit.

## Instalación

```bash
cd backend
pip install -r requirements.txt
```

## Ejecución

```bash
# Desarrollo (con recarga automática)
uvicorn main:app --reload --port 8000

# Producción
uvicorn main:app --host 0.0.0.0 --port 8000
```

## Documentación

Una vez ejecutada la API, accede a:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Endpoints Principales

### Health Check
| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/` | Información de la API |
| GET | `/health` | Estado de la API y BD |

### Movimientos
| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/movimientos` | Listar movimientos (con filtros) |
| GET | `/movimientos/{id}` | Obtener movimiento por ID |
| POST | `/movimientos` | Crear movimiento |
| PUT | `/movimientos/{id}` | Actualizar movimiento |
| DELETE | `/movimientos/{id}` | Eliminar movimiento |
| GET | `/movimientos/count` | Contar movimientos |

### Resumen y Agregaciones
| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/movimientos/resumen/mensual` | Resumen por mes (ingresos, gastos, ahorro) |
| GET | `/movimientos/resumen/categorias` | Resumen por categoría |
| GET | `/movimientos/resumen/entidades` | Saldos por entidad/cuenta |
| GET | `/movimientos/categorias/lista` | Lista de categorías únicas |
| GET | `/movimientos/entidades/lista` | Lista de entidades únicas |

### Posiciones (Cartera)
| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/posiciones` | Listar posiciones |
| GET | `/posiciones/{id}` | Obtener posición por ID |
| POST | `/posiciones` | Crear posición |
| PUT | `/posiciones/{id}` | Actualizar posición |
| DELETE | `/posiciones/{id}` | Eliminar posición |
| GET | `/posiciones/resumen` | Resumen de cartera con valoración |

### Yahoo Finance
| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/yahoo/search` | Buscar símbolos |
| GET | `/yahoo/price` | Obtener precio de un activo |
| GET | `/yahoo/exchange-rate` | Tipo de cambio a EUR |
| GET | `/yahoo/resolve-ticker` | Resolver ticker a formato Yahoo |

### Métricas Financieras
| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/metrics/xirr` | Calcular XIRR (Tasa Interna de Retorno) |
| POST | `/metrics/cagr` | Calcular CAGR |
| POST | `/metrics/portfolio` | Métricas completas del portfolio |

### Categorización
| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/categorize` | Sugerir categoría para un movimiento |
| POST | `/categorize/batch` | Sugerir categorías en lote |

### Importación
| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/import/movimientos` | Importar extracto bancario (Excel) |
| POST | `/import/posiciones` | Importar cartera (Excel) |

### Exportación
| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/export/movimientos` | Exportar movimientos (JSON/CSV) |
| GET | `/export/posiciones` | Exportar posiciones (JSON/CSV) |

## Ejemplos de Uso

### Listar movimientos con filtros
```bash
curl "http://localhost:8000/movimientos?entidad=ING&anio=2024&limit=100"
```

### Crear un movimiento
```bash
curl -X POST "http://localhost:8000/movimientos" \
  -H "Content-Type: application/json" \
  -d '{
    "fecha": "2024-01-15",
    "cuenta": "Cuenta Nómina",
    "entidad": "ING",
    "descripcion": "Nómina Enero",
    "importe": 2500.00,
    "categoria": "Nómina"
  }'
```

### Obtener resumen mensual
```bash
curl "http://localhost:8000/movimientos/resumen/mensual?anio=2024"
```

### Buscar símbolos en Yahoo Finance
```bash
curl "http://localhost:8000/yahoo/search?query=telefonica&max_results=5"
```

### Obtener precio de un activo
```bash
curl "http://localhost:8000/yahoo/price?ticker=TEF&mercado=MADRID&fecha=2024-01-15"
```

### Calcular XIRR
```bash
curl -X POST "http://localhost:8000/metrics/xirr" \
  -H "Content-Type: application/json" \
  -d '{
    "cashflows": [
      {"fecha": "2020-01-01", "monto": -10000},
      {"fecha": "2021-06-15", "monto": -5000}
    ],
    "valor_final": 18000,
    "fecha_final": "2024-01-01"
  }'
```

### Importar extracto bancario
```bash
curl -X POST "http://localhost:8000/import/movimientos" \
  -F "file=@extracto_ing.xlsx" \
  -F "entidad=ING" \
  -F "cuenta=Cuenta Nómina" \
  -F "importador=ing"
```

### Sugerir categoría
```bash
curl -X POST "http://localhost:8000/categorize" \
  -H "Content-Type: application/json" \
  -d '{
    "descripcion": "MERCADONA COMPRA TARJETA",
    "entidad": "ING"
  }'
```

## CORS

La API tiene CORS habilitado para cualquier origen (`*`), permitiendo peticiones desde cualquier frontend.

## Base de Datos

La API utiliza la misma base de datos SQLite que la aplicación Streamlit:
- Ubicación: `data/movimientos.db`
- Tablas: `movimientos`, `posiciones`

Los cambios realizados desde la API se reflejan en la aplicación Streamlit y viceversa.
