# IMPLEMENTATIONS_FASE_5 — Seguridad, Protección y Virtualización

**Responsable:** Casazola Ninantay, Ray Brian (R-brian25).

Cubre las Semanas 11 y 12 (Módulo 5). Atiende el hallazgo “comunicación sin cifrar y sin control de acceso”
(la parte de red se completa en la [Fase 6](IMPLEMENTATIONS_FASE_6.md)).

## Dependencia nueva
Se usa la librería [`cryptography`](https://cryptography.io) (`requirements.txt`): no se implementan algoritmos
criptográficos propios. Instalar con `pip install -r requirements.txt`.

## Autenticación y control de acceso (`src/seguridad.py`)
* Claves derivadas con PBKDF2-HMAC-SHA256 (sal aleatoria, 100 000 iteraciones) y comparación en tiempo constante.
* Bloqueo tras 3 fallos (excepto `root`); `habilitar` desbloquea. El error no revela si el usuario existe.
* Bitácora de auditoría (login, logout, useradd, cifrado, chmod, permisos denegados); solo `root` o el grupo `auditoria`.
* El control de acceso a archivos usa los permisos `rwx` de `archivos.py` con la identidad en sesión.

| Usuario de demostración | Grupo | Clave (solo del simulador) |
|---|---|---|
| `root` | root | `Root#2026` |
| `ana` | cajeros | `Ana#2026` |
| `luis` | auditoria | `Audit#2026` |

El simulador arranca en la consola de `root` (modo mantenimiento, prompt `nexus@sim`); `logout` deja la sesión como
`invitado`, sin privilegios. Cada usuario tiene `/home/<usuario>` con permisos 750.

## Cifrado
* Simétrico: AES-256-GCM con una clave por usuario.
* Asimétrico: RSA-2048 OAEP envolviendo una clave AES nueva (cifrado híbrido). Firmas RSA-PSS.
* La cabecera (modo y dueño) va autenticada: cualquier alteración se detecta. Las claves viven solo en memoria.

## Virtualización (`src/virtualizacion.py`)
Modelo de capacidad con **costos supuestos** (host de 32 GB, 2 GB de base, aplicación de 256 MB; sobrecarga por
VM 1024 MB y por contenedor 30 MB; arranque 120 / 30 / 1 s).

| 20 instancias | Máx. por host | Hosts | Memoria | Arranque secuencial | Caen con un fallo de kernel |
|---|---|---|---|---|---|
| Físico | 1 | 20 | 640.0 GB | 2400 s | 1 |
| Máquina virtual | 24 | 1 | 27.0 GB | 600 s | 1 |
| Contenedor | 107 | 1 | 7.6 GB | 20 s | 20 |

## Shell
`login`, `logout`, `whoami`, `usuarios`, `useradd`, `habilitar`, `auditoria`, `cifrar`, `descifrar`, `firmar`,
`verificar`, `virtualizacion [instancias]`, `chown` (usa la base de usuarios).

## Pruebas
`tests/test_seguridad.py` (9: autenticación, privilegios, cifrado, firma y virtualización).

## Limitaciones
En esta fase los comandos de procesos y memoria no exigen privilegios (se ajusta en la integración); la bitácora y las claves no persisten; `login` con la
clave como argumento la deja visible en pantalla (en una terminal interactiva puede omitirse y se pide oculta).
