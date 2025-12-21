---
description: Configurar política de ejecución de PowerShell para activar entornos virtuales
---

Este error ocurre porque Windows bloquea la ejecución de scripts por seguridad. Solo necesitas hacer esto una vez.

1.  **Abrir PowerShell**
    Abre una terminal de PowerShell.

2.  **Cambiar la política de ejecución**
    Ejecuta este comando para permitir scripts locales (seguro para desarrollo):
    ```powershell
    Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
    ```
    // turbo

3.  **Verificar (Opcional)**
    Puedes verificar que cambió correctamente con:
    ```powershell
    Get-ExecutionPolicy
    ```
    Debería decir `RemoteSigned`.

4.  **Activar entorno**
    Intenta activar tu entorno de nuevo:
    ```powershell
    .\.venv\Scripts\Activate.ps1
    ```
