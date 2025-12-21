# ✅ Corrección Final: PyG Criptos daban Cero

## 🔴 Problema Identificado

Después de unificar el nombre de cuenta a `"Cripto"`, las PyG de Criptos mostraban **todos ceros** en la interfaz, aunque los datos en la BBDD estaban correctos.

---

## 🔍 Causa Raíz

**Error de normalización inconsistente en las comparaciones:**

En la función `calcular_bloque_pyg_inversiones`, líneas 893-920:

### Situación del problema:

1. **Los DataFrames (`df_saldos`, `df_compras`, etc.) ya estaban normalizados a UPPER** (líneas 827-828):
   ```python
   df_inv["entidad"] = df_inv["entidad"].astype(str).str.upper()
   df_inv["cuenta"] = df_inv["cuenta"].astype(str).str.upper()
   ```
   Resultado: `cuenta = "CRIPTO"`

2. **Los valores del diccionario `GRUPOS_INVERSION` tenían mayúscula inicial:**
   ```python
   "COINBASE - Criptos": [("COINBASE", "Cripto")],
   ```
   Entonces: `cta = "Cripto"`

3. **La comparación fallaba:**
   ```python
   # ANTES (INCORRECTO)
   mask_s = (df_saldos["entidad"].str.upper() == ent) & (df_saldos["cuenta"].str.upper() == cta)
   ```
   
   Desglosado:
   - `df_saldos["cuenta"]` ya es `"CRIPTO"` (upper)
   - `.str.upper()` sobre `"CRIPTO"` da `"CRIPTO"` (sin cambio)
   - Compara con `cta` que es `"Cripto"`
   - `"CRIPTO" == "Cripto"` → **False** ❌
   
   **Resultado:** No se encontraban los datos, cachés vacíos, PyG = 0

---

## ✅ Solución Aplicada

**Normalizar `ent` y `cta` a UPPER antes de comparar:**

```python
# DESPUÉS (CORRECTO)
for ent, cta in set(all_accounts):
    # Normalizar a mayúsculas para compatibilidad
    ent_upper = str(ent).upper()
    cta_upper = str(cta).upper()
    
    # Comparar directamente (sin .str.upper() adicional innecesario)
    mask_s = (df_saldos["entidad"] == ent_upper) & (df_saldos["cuenta"] == cta_upper)
    ...
    mask_c = (df_compras["entidad"] == ent_upper) & (df_compras["cuenta"] == cta_upper)
    ...
    mask_v = (df_ventas["entidad"] == ent_upper) & (df_ventas["cuenta"] == cta_upper)
```

Ahora:
- `cta = "Cripto"` → `cta_upper = "CRIPTO"`
- `df_saldos["cuenta"]` = `"CRIPTO"`
- `"CRIPTO" == "CRIPTO"` → **True** ✅

---

## 📝 Cambios Realizados

**Archivo:** `pages/3_Resumen_mensualizado.py`

**Líneas modificadas:** 893-920

### Cambios:
1. Añadidas líneas 895-896:
   ```python
   ent_upper = str(ent).upper()
   cta_upper = str(cta).upper()
   ```

2. Modificadas comparaciones (4 máscaras):
   - **Antes:** `df_saldos["entidad"].str.upper() == ent`
   - **Después:** `df_saldos["entidad"] == ent_upper`
   
   (Y lo mismo para `cuenta`, `flujos`, `compras`, `ventas`)

---

## 🎯 Resultados Esperados

Después de esta corrección, las PyG de Criptos deben mostrar valores correctos:

### COINBASE - Octubre 2025:
- Saldo inicial: 0.00€
- Compras: 2,000.00€
- Saldo final: 1,883.16€
- **PyG: -116.84€** ✅

### COINBASE - Noviembre 2025:
- Saldo inicial: 1,883.16€
- Compras: 6,000.00€
- Saldo final: 7,606.52€
- **PyG: -276.64€** ✅

---

## 🧪 Verificación

Scripts de verificación creados:
1. `debug_pyg_criptos_cero.py` - Identificó el problema
2. `simular_pyg_exacto.py` - Confirmó que la lógica es correcta

**Resultado de `simular_pyg_exacto.py`:**
```
Octubre 2025: PyG = -116.84€ ✅
Noviembre 2025: PyG = -276.64€ ✅
```

---

## 📚 Lección Aprendida

### ⚠️ Problema de Normalización en Dos Pasos

Cuando normalizas datos en dos momentos diferentes:
1. DataFrame: `df["columna"] = df["columna"].str.upper()` (guardado en upper)
2. Diccionario: `("ENTIDAD", "Cripto")` (con mayúscula inicial)

**Las comparaciones deben normalizar ambos lados:**

```python
# ❌ INCORRECTO (redundante e inconsistente)
df["columna"].str.upper() == valor  # Si df ya está en upper

# ✅ CORRECTO
valor_upper = valor.upper()
df["columna"] == valor_upper
```

---

## 🔗 Archivos Relacionados

### Modificados:
- `pages/3_Resumen_mensualizado.py` (líneas 893-920)

### Scripts de debug:
- `debug_pyg_criptos_cero.py`
- `simular_pyg_exacto.py`

### Documentación:
- `.agent/resumen_unificacion.md`
- `.agent/correccion_pyg_criptos.md`
- `.agent/correccion_final_pyg_cero.md` (este archivo)

---

**Fecha:** 2025-11-27  
**Problema:** PyG Criptos = 0  
**Causa:** Comparación case-sensitive inconsistente  
**Solución:** Normalizar ambos lados a UPPER antes de comparar  
**Estado:** ✅ CORREGIDO
