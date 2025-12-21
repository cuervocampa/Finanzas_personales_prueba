# Análisis de la Tabla PyG Inversiones - Resumen Mensualizado

## Resumen General

La tabla **PyG Inversiones** (Pérdidas y Ganancias de Inversiones) se encuentra en el archivo `pages/3_Resumen_mensualizado.py` y se calcula en la función `calcular_bloque_pyg_inversiones()` (líneas 794-985).

Esta tabla calcula el beneficio o pérdida de cada cuenta de inversión en cada periodo, diferenciando entre **fondos indexados** (que usan flujos netos) y **valores/criptos** (que usan compras y ventas).

---

## Estructura de la Tabla

La tabla PyG Inversiones contiene las siguientes filas:

1. **PyG Inversiones** (título del bloque)
2. **INDEXA - Indexados**
3. **INBESTME - Indexados**
4. **SELFBANK - Valores**
5. **ING - Valores**
6. **IB - Valores**
7. **BILLETERA - Criptos**
8. **COINBASE - Criptos**
9. **Total PyG Inversiones**

---

## Definición de Grupos

Los grupos de inversión están definidos en las líneas 784-792:

```python
GRUPOS_INVERSION = {
    "INDEXA - Indexados": [("INDEXA", "INDEXADOS")],
    "INBESTME - Indexados": [("INBESTME", "INDEXADOS")],
    "SELFBANK - Valores": [("SELFBANK", "VALORES")],
    "ING - Valores": [("ING", "VALORES")],
    "IB - Valores": [("IB", "VALORES")],
    "BILLETERA - Criptos": [("BILLETERA", "Cripto")],
    "COINBASE - Criptos": [("COINBASE", "Cripto")],
}
```

Cada grupo se identifica por una **tupla (entidad, cuenta)**.

**Nota:** El nombre de cuenta es `"Cripto"` para coincidir con los datos en la base de datos.


---

## Fórmulas de Cálculo

El cálculo del PyG varía según el tipo de cuenta:

### Para **Fondos Indexados** (INDEXA, INBESTME)

**Fórmula:**
```
PyG = (V_final - V_inicial) - Flujos_Netos
```

Donde:
- **V_final**: Saldo al final del periodo actual
- **V_inicial**: Saldo al final del periodo anterior
- **Flujos_Netos**: Suma de todos los importes del periodo (aportaciones/retiradas)

### Para **Valores y Criptos** (SELFBANK, ING, IB, BILLETERA, COINBASE)

**Fórmula:**
```
PyG = (V_final - V_inicial) - Compras + Ventas
```

Donde:
- **V_final**: Saldo al final del periodo actual
- **V_inicial**: Saldo al final del periodo anterior
- **Compras**: Suma de importes con `movimiento = "Compra"` en el periodo
- **Ventas**: Suma de importes con `movimiento = "Venta"` en el periodo

---

## Detalle por Fila

### 1. **INDEXA - Indexados**

**Campos filtrados:**
- `entidad` = "INDEXA" (case-insensitive)
- `cuenta` = "INDEXADOS" (case-insensitive)

**Datos usados:**
- **Saldos**: Se toman TODOS los registros sin filtrar por `movimiento`
- **Flujos Netos**: Suma de la columna `importe` para cada periodo

**Criterio:**
- Líneas **835-848**: Se separan las cuentas indexadas y NO se filtran por `movimiento="Saldo"`
- Líneas **894-910**: Se extraen saldos y flujos

**Cálculo:**
```python
pyg = (v_final - v_inicial) - flujo
```
(Línea 957)

---

### 2. **INBESTME - Indexados**

**Campos filtrados:**
- `entidad` = "INBESTME" (case-insensitive)
- `cuenta` = "INDEXADOS" (case-insensitive)

**Datos usados:** 
Mismo proceso que INDEXA - Indexados

**Cálculo:** 
Mismo que INDEXA - Indexados

---

### 3. **SELFBANK - Valores**

**Campos filtrados:**
- `entidad` = "SELFBANK" (case-insensitive)
- `cuenta` = "VALORES" (case-insensitive)

**Datos usados:**
- **Saldos**: Solo registros con `movimiento = "Saldo"` (case-insensitive)
- **Compras**: Registros con `movimiento = "Compra"` (línea 864)
- **Ventas**: Registros con `movimiento = "Venta"` (línea 872)

**Criterio:**
- Líneas **842-848**: Se filtran solo movimientos con `movimiento="Saldo"` para cuentas que NO son indexadas
- Líneas **862-877**: Se extraen compras y ventas

**Resultados sumados:**
- Suma de `importe` para cada tipo de movimiento por periodo

**Cálculo:**
```python
pyg = (v_final - v_inicial) - compra + venta
```
(Línea 966)

---

### 4. **ING - Valores**

**Campos filtrados:**
- `entidad` = "ING" (case-insensitive)
- `cuenta` = "VALORES" (case-insensitive)

**Datos usados:** 
Mismo proceso que SELFBANK - Valores

**Cálculo:** 
Mismo que SELFBANK - Valores

---

### 5. **IB - Valores**

**Campos filtrados:**
- `entidad` = "IB" (case-insensitive)
- `cuenta` = "VALORES" (case-insensitive)

**Datos usados:** 
Mismo proceso que SELFBANK - Valores

**Cálculo:** 
Mismo que SELFBANK - Valores

---

### 6. **BILLETERA - Criptos**

**Campos filtrados:**
- `entidad` = "BILLETERA" (case-insensitive)
- `cuenta` = "Cripto" (case-insensitive)

**Datos usados:**
- **Saldos**: Solo registros con `movimiento = "Saldo"` (case-insensitive)
- **Compras**: Registros con `movimiento = "Compra"`
- **Ventas**: Registros con `movimiento = "Venta"`

**Criterio:**
Mismo proceso que las cuentas de Valores, ya que las criptos se tratan como valores

**Cálculo:**
```python
pyg = (v_final - v_inicial) - compra + venta
```
(Línea 966)

---

### 7. **COINBASE - Criptos**

**Campos filtrados:**
- `entidad` = "COINBASE" (case-insensitive)
- `cuenta` = "Cripto" (case-insensitive)

**Datos usados:** 
Mismo proceso que BILLETERA - Criptos

**Cálculo:** 
Mismo que BILLETERA - Criptos

---

### 8. **Total PyG Inversiones**

**Cálculo:**
Suma de todas las filas anteriores (excluyendo la fila de título)

```python
suma = sum(todos los PyG de las filas anteriores)
```
(Líneas 974-983)

**Criterios:**
- Solo se suman valores que NO sean NaN
- Se excluye la fila de título "PyG Inversiones"

---

## Procesamiento de Datos

### Preparación del DataFrame (líneas 823-829)

1. Se crea columna `periodo` convirtiendo `fecha` a periodos (mensual o anual)
2. Se normalizan `entidad` y `cuenta` a mayúsculas y sin espacios:
   ```python
   df_inv["entidad"] = df_inv["entidad"].astype(str).str.upper().str.strip()
   df_inv["cuenta"] = df_inv["cuenta"].astype(str).str.upper().str.strip()
   ```

### Obtención de Saldos (líneas 835-854)

**Para cuentas INDEXADAS:**
- Se usan TODOS los registros
- NO se filtra por `movimiento`

**Para otras cuentas (VALORES, CRIPTOS):**
- Solo se usan registros donde `movimiento = "Saldo"` (case-insensitive)
- Si no hay registros con "Saldo", se usa todo (fallback)

**Proceso:**
```python
# Separar indexados de otros
mask_indexados = df["cuenta"].str.contains("INDEXADOS", na=False)
df_idx = df[mask_indexados]
df_others = df[~mask_indexados]

# Filtrar otros solo por "Saldo"
mask_saldo = df_others["movimiento"].str.upper() == "SALDO"
df_others = df_others[mask_saldo]

# Combinar
df_saldos_filtered = pd.concat([df_idx, df_others])
```

Luego se toma el **último saldo** de cada periodo:
```python
df_saldos = df_saldos_filtered.groupby(["entidad", "cuenta", "periodo"])["saldo"].last()
```

### Obtención de Flujos (líneas 856-860)

Para **todas** las cuentas (pero solo se usa en Indexados):
```python
df_flujos = df_inv.groupby(["entidad", "cuenta", "periodo"])["importe"].sum()
```

### Obtención de Compras (líneas 862-869)

Solo para cuentas de Valores y Criptos:
```python
mask_compras = df_inv["movimiento"].str.upper() == "COMPRA"
df_compras = df_inv[mask_compras].groupby(["entidad", "cuenta", "periodo"])["importe"].sum()
```

### Obtención de Ventas (líneas 871-877)

Solo para cuentas de Valores y Criptos:
```python
mask_ventas = df_inv["movimiento"].str.upper() == "VENTA"
df_ventas = df_inv[mask_ventas].groupby(["entidad", "cuenta", "periodo"])["importe"].sum()
```

---

## Cache y Reindexación (líneas 886-920)

Para optimizar el cálculo, se crean **cachés** de Series para cada cuenta:

1. **cache_saldos**: Serie con saldos por periodo (con forward-fill)
2. **cache_flujos**: Serie con flujos por periodo
3. **cache_compras**: Serie con compras por periodo
4. **cache_ventas**: Serie con ventas por periodo

**Proceso de forward-fill:**
- Se extiende el rango desde el primer dato disponible hasta el último periodo
- Se aplica `ffill()` para rellenar valores faltantes con el último disponible
- Se rellena con 0.0 los periodos sin datos

---

## Cálculo Final por Grupo (líneas 922-972)

Para cada grupo de inversión:

1. **Determinar tipo de cuenta** (línea 929):
   ```python
   es_indexado = any("INDEXADOS" in cta.upper() for (ent, cta) in cuentas_tuplas)
   ```

2. **Iterar por cada periodo** (línea 934):
   - El primer periodo del rango siempre se deja como `NaN` (no hay periodo anterior)
   - Para los demás periodos:
     - Se obtienen `v_final` (saldo periodo actual) y `v_inicial` (saldo periodo anterior)
     
3. **Calcular PyG según tipo** (líneas 952-967):

   **Si es indexado:**
   ```python
   flujo = s_flujos.get(p_actual, 0.0)
   pyg = (v_final - v_inicial) - flujo
   ```
   
   **Si es Valores/Criptos:**
   ```python
   compra = s_compras.get(p_actual, 0.0)
   venta = s_ventas.get(p_actual, 0.0)
   pyg = (v_final - v_inicial) - compra + venta
   ```

4. **Acumular PyG** de todas las tuplas en el grupo (línea 968)

---

## Notas Importantes

### Diferencia entre Indexados y Valores/Criptos

- **Indexados**: Se asume que todas las transacciones son aportaciones/retiradas, por lo que se usa la suma total de `importe`
- **Valores/Criptos**: Se distingue entre compras y ventas de activos, usando el campo `movimiento`

### Normalización

Todos los nombres de entidad y cuenta se normalizan a **mayúsculas** para evitar problemas de duplicados por diferencias en capitalización.

### Primer Periodo

El **primer periodo** siempre tendrá `NaN` en todas las filas porque no existe un periodo anterior para calcular la diferencia.

### Forward-Fill

Los saldos se propagan hacia adelante usando `ffill()`, lo que significa que si no hay un saldo nuevo en un periodo, se usa el último saldo conocido.

---

## Fuentes de Datos

**Tabla de la BBDD:** `movimientos` (definida en `src.config.TABLE_MOVIMIENTOS`)

**Columnas utilizadas:**
- `fecha`: Fecha del movimiento
- `entidad`: Entidad financiera (ING, SELFBANK, etc.)
- `cuenta`: Tipo de cuenta (VALORES, CRIPTOS, INDEXADOS, etc.)
- `movimiento`: Tipo de movimiento (Saldo, Compra, Venta, etc.)
- `importe`: Importe del movimiento
- `saldo`: Saldo después del movimiento

---

## Ejemplo de Cálculo

### Para INDEXA (Periodo Marzo 2024):

**Datos:**
- Saldo Feb 2024: 10,000€
- Saldo Mar 2024: 10,500€
- Aportaciones en marzo: 300€

**Cálculo:**
```
PyG = (10,500 - 10,000) - 300 = 500 - 300 = 200€
```
**Interpretación:** La inversión ganó 200€ en marzo, después de descontar la aportación de 300€.

---

### Para SELFBANK Valores (Periodo Marzo 2024):

**Datos:**
- Saldo Feb 2024: 5,000€
- Saldo Mar 2024: 6,000€
- Compras en marzo: 1,200€
- Ventas en marzo: 300€

**Cálculo:**
```
PyG = (6,000 - 5,000) - 1,200 + 300 = 1,000 - 1,200 + 300 = 100€
```
**Interpretación:** La cartera ganó 100€ en marzo, después de descontar las compras y sumar las ventas.

---

## Ubicación en el Código

**Función principal:** `calcular_bloque_pyg_inversiones()` (líneas 794-985)

**Llamada:** Línea 1042 en `construir_resumen()`

**Orden en la tabla final:** Aparece entre "Gastos extraordinarios" y "Resumen por periodo"
