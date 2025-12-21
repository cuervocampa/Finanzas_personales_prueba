# Unificación del Nombre de Cuenta de Criptomonedas

## 📋 Problema

Existía una **inconsistencia** en el nombre de la cuenta de criptomonedas a lo largo de diferentes partes del código:

- **Base de datos**: Algunas filas tenían `"CRIPTO"` (mayúsculas, singular)
- **Código Python**: Algunos scripts usaban `"CRIPTOS"` (mayúsculas, plural)
- Esto causaba que los filtros no encontraran los datos correctamente

---

## ✅ Solución Implementada

Se ha **unificado** todo el código y la base de datos para usar **`"Cripto"`** (con mayúscula inicial).

### 1. Actualización de la Base de Datos

**Script:** `actualizar_cuenta_cripto.py`

Ejecuta el siguiente UPDATE en la tabla `movimientos`:

```sql
UPDATE movimientos
SET cuenta = 'Cripto'
WHERE UPPER(cuenta) IN ('CRIPTO', 'CRIPTOS')
```

Este script unifica todas las variantes (`CRIPTO`, `CRIPTOS`, etc.) a **`Cripto`**.

---

### 2. Archivos Python Modificados

Se actualizaron **todos** los scripts para usar consistentemente **`"Cripto"`**:

#### a) **`pages/3_Resumen_mensualizado.py`**

**Cambios en `CUENTAS_VALORES` (líneas 42-43):**
```python
# ANTES
"BILLETERA - Criptos": ("BILLETERA", "CRIPTO"),
"COINBASE - Criptos": ("COINBASE", "CRIPTO"),

# DESPUÉS
"BILLETERA - Criptos": ("BILLETERA", "Cripto"),
"COINBASE - Criptos": ("COINBASE", "Cripto"),
```

**Cambios en `GRUPOS_INVERSION` (líneas 790-791):**
```python
# ANTES
"BILLETERA - Criptos": [("BILLETERA", "CRIPTO")],
"COINBASE - Criptos": [("COINBASE", "CRIPTO")],

# DESPUÉS
"BILLETERA - Criptos": [("BILLETERA", "Cripto")],
"COINBASE - Criptos": [("COINBASE", "Cripto")],
```

---

#### b) **`pages/2_Importar_valores.py`**

**Cambio en función `generar_movimientos_desde_valoracion` (línea 318):**
```python
# ANTES
cuenta_tipo = "CRIPTOS"

# DESPUÉS
cuenta_tipo = "Cripto"
```

---

#### c) **`inspect_investments.py`** (línea 19)

```python
# ANTES
("BILLETERA", "CRIPTOS")

# DESPUÉS
("BILLETERA", "Cripto")
```

---

#### d) **`inspect_investments_2.py`** (línea 11)

```python
# ANTES
("BILLETERA", "CRIPTOS")

# DESPUÉS
("BILLETERA", "Cripto")
```

---

#### e) **`verificar_fix_pyg_coinbase.py`** (línea 70)

```python
# ANTES
cta = "CRIPTO"

# DESPUÉS
cta = "Cripto"
```

---

### 3. Documentación Actualizada

Se actualizaron los documentos:

- **`.agent/analisis_pyg_inversiones.md`**: Todas las referencias ahora usan `"Cripto"`
- **`.agent/correccion_pyg_criptos.md`**: Refleja la unificación

---

## 🎯 Convención Adoptada

### ✅ **Nombre Estándar:** `"Cripto"`

- **Formato:** Mayúscula inicial, singular
- **Ejemplos de uso:**
  - En diccionarios: `("COINBASE", "Cripto")`
  - En base de datos: columna `cuenta` = `'Cripto'`
  - En filtros: `cuenta.upper() == "CRIPTO"` (case-insensitive)

---

## 📝 Criterios de Normalización

### En la Base de Datos
- Valor almacenado: **`Cripto`** (exacto, con mayúscula inicial)

### En Python
- Diccionarios de configuración: **`"Cripto"`**
- Comparaciones: Se usa `.upper()` o `.str.upper()` para case-insensitive
  ```python
  df["cuenta"].str.upper() == "CRIPTO"  # Encuentra "Cripto", "CRIPTO", "cripto"
  ```

---

## ⚠️ Impacto de la Unificación

### Antes de la Unificación
```
Base de datos:
- BILLETERA → cuenta: "CRIPTO"
- COINBASE → cuenta: "CRIPTOS"  ❌ (diferente!)

Código Python:
- Búsqueda: ("BILLETERA", "CRIPTOS")  ❌ (no coincide con "CRIPTO")
- Búsqueda: ("COINBASE", "CRIPTO")   ❌ (no coincide con "CRIPTOS")

Resultado: Datos no encontrados ❌
```

### Después de la Unificación
```
Base de datos:
- BILLETERA → cuenta: "Cripto"  ✅
- COINBASE → cuenta: "Cripto"   ✅

Código Python:
- Búsqueda: ("BILLETERA", "Cripto")  ✅ (coincide)
- Búsqueda: ("COINBASE", "Cripto")   ✅ (coincide)

Resultado: Datos encontrados correctamente ✅
```

---

## 🧪 Verificación

Para verificar que la unificación fue exitosa, ejecuta:

```bash
python actualizar_cuenta_cripto.py
```

Debería mostrar:
```
✓ ÉXITO: Todos los valores están unificados como 'Cripto'
```

---

## 📚 Archivos Relacionados

### Scripts principales:
1. `actualizar_cuenta_cripto.py` - Actualiza la BBDD
2. `pages/3_Resumen_mensualizado.py` - Tabla PyG e Inversiones
3. `pages/2_Importar_valores.py` - Importador de valores/criptos

### Scripts de debug/inspección:
1. `inspect_investments.py`
2. `inspect_investments_2.py`
3. `verificar_fix_pyg_coinbase.py`

### Documentación:
1. `.agent/analisis_pyg_inversiones.md`
2. `.agent/correccion_pyg_criptos.md` (este archivo)

---

## 🔒 Reglas para Futuros Cambios

### Al agregar nuevas cuentas de criptos:

1. **En la BBDD**: Usar siempre `cuenta = 'Cripto'`
2. **En diccionarios Python**: Usar `("ENTIDAD", "Cripto")`
3. **En comparaciones**: Usar `.upper()` para case-insensitive

### Ejemplo correcto:
```python
# Nuevo wallet en el código
GRUPOS_INVERSION = {
    ...
    "NUEVO_WALLET - Criptos": [("NUEVO_WALLET", "Cripto")],  # ✅
}

# En la BBDD:
INSERT INTO movimientos (entidad, cuenta, ...)
VALUES ('NUEVO_WALLET', 'Cripto', ...)  -- ✅
```

---

**Fecha de unificación:** 2025-11-27  
**Versión:** 2.0
**Estado:** ✅ Completado
