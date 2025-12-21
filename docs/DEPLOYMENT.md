# Guía de Despliegue 🚀

Esta aplicación está diseñada principalmente para uso local debido a la naturaleza sensible de los datos financieros, pero puede desplegarse en contenedores o en la nube de Streamlit si se desea.

## Opción 1: Ejecución Local Directa

Es la forma más sencilla y privada.

1.  Asegúrate de tener Python 3.10+ instalado.
2.  Instala dependencias: `pip install -r requirements.txt`
3.  Ejecuta: `streamlit run streamlit_app.py`

## Opción 2: Docker 🐳

Si prefieres aislar el entorno o ejecutarlo en un servidor casero (NAS, Raspberry Pi).

### 1. Crear el Dockerfile

Guarda el siguiente contenido en un archivo llamado `Dockerfile` en la raíz del proyecto:

```dockerfile
# Usar imagen base ligera de Python
FROM python:3.10-slim

# Variables de entorno para evitar .pyc y buffering
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Crear directorio de trabajo
WORKDIR /app

# Instalar dependencias del sistema necesarias para compilar algunas librerías
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    software-properties-common \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copiar requirements e instalar
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar todo el código del proyecto
COPY . .

# Exponer el puerto de Streamlit
EXPOSE 8501

# Chequeo de salud (opcional)
HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

# Comando de entrada
ENTRYPOINT ["streamlit", "run", "streamlit_app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

### 2. Construir la Imagen (Build)

```bash
docker build -t finanzas-personales .
```

### 3. Ejecutar el Contenedor

Es crítico **montar un volumen** para persistir la base de datos `finanzas.db`. Si no lo haces, perderás tus datos al reiniciar el contenedor.

```bash
docker run -d \
  -p 8501:8501 \
  -v $(pwd)/finanzas.db:/app/finanzas.db \
  --name mis-finanzas \
  finanzas-personales
```
*(Nota: Asegúrate de que el archivo `finanzas.db` exista vacío o con datos antes de montar, o monta el directorio completo data si prefieres)*.

## Opción 3: Streamlit Community Cloud ☁️

Ideal si quieres acceder desde cualquier lugar, pero **TEN CUIDADO**: estás subiendo tus datos a un servidor de terceros.

1.  Sube tu código a un repositorio de **GitHub**.
    *   **IMPORTANTE**: Añade `finanzas.db` a tu `.gitignore` para NO subir tus datos reales al repositorio.
2.  Inicia sesión en [share.streamlit.io](https://share.streamlit.io/).
3.  Conecta tu cuenta de GitHub y selecciona el repositorio.
4.  En "Advanced settings", asegúrate de establecer la versión de Python correcta (3.10).
5.  Haz clic en **Deploy**.

**Nota sobre Persistencia en Cloud**: Streamlit Community Cloud **reinicia** el entorno periódicamente, lo que significa que el archivo `finanzas.db` local se reseteará. Para persistencia real en la nube, deberías migrar `src/db.py` para conectarse a una base de datos externa (como PostgreSQL en AWS/Supabase) o usar un bucket S3.
