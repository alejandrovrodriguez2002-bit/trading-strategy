# Trading Intelligence Journal

Journal de trading para Windows, local y cifrado. Estado: **fase 1, esqueleto**. Todavía no se conecta a ningún
broker ni captura pantalla o voz.

## Cómo está organizado

| Carpeta | Contenido |
| --- | --- |
| `src/` | Interfaz en React y TypeScript |
| `src-tauri/` | Núcleo en Rust: ventana, clave de cifrado y ciclo de vida del servicio |
| `service/` | Servicio en Python (FastAPI) y base SQLite cifrada con SQLCipher |

La interfaz solo invoca comandos del núcleo. El núcleo arranca el servicio en `127.0.0.1` con un puerto y un token
nuevos en cada sesión, y se los entrega por `stdin`. Cuando el núcleo termina, aunque sea por un fallo, `stdin` se
cierra y el servicio se detiene.

## Datos y privacidad

- La base está en `%LOCALAPPDATA%\com.tradingintelligence.journal\journal.db`.
- La clave de 256 bits se guarda en el Administrador de credenciales de Windows. El código de recuperación es esa
  misma clave: quien lo tenga junto con el archivo puede leer los datos.
- `logs/service.log` guarda el tipo de error y la línea de código, nunca el mensaje ni los datos.
- La aplicación no hace ninguna conexión a internet en esta fase.

## Desarrollo

Requisitos: Node 22 o posterior, Rust 1.90 o posterior y [uv](https://docs.astral.sh/uv/).

```sh
npm ci
cd service && uv sync && cd ..
npm run tauri dev          # abre la aplicación
npm run app:build          # crea el instalador en src-tauri/target/release/bundle/nsis
```

Pruebas:

```sh
npm run lint && npm test
cd service && uv run pytest
cd src-tauri && cargo test
```

En Linux y macOS se puede desarrollar, pero la clave queda en un archivo sin cifrar (`development.key`). La versión
distribuida solo compila para Windows.

## Limitaciones conocidas

- El instalador no está firmado, así que Windows SmartScreen puede mostrar un aviso.
- Aún no hay copias de seguridad automáticas; llegan en la fase 2, junto con los primeros datos reales.
