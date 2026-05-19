# AutoAPI MercadoLibre

App Flask para estimar precios de autos publicados en MercadoLibre Argentina usando la API oficial, sin scraping.

## Ejecutar

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Abrí `http://127.0.0.1:5001`.

## Modo recomendado: usuarios sin login

Por defecto, los usuarios no tienen que conectar ni autorizar su cuenta de MercadoLibre.
La app usa tu integración de MercadoLibre desde el servidor, renueva el acceso con `MERCADOLIBRE_REFRESH_TOKEN` y descarta los resultados después de mostrarlos.

Variables necesarias:

- `MERCADOLIBRE_CLIENT_ID`: App ID de tu aplicación de MercadoLibre.
- `MERCADOLIBRE_CLIENT_SECRET`: Client Secret de tu aplicación.
- `MERCADOLIBRE_REFRESH_TOKEN`: token de renovación generado una vez con tu cuenta.
- `FLASK_SECRET_KEY`: clave larga y aleatoria para firmar la sesión.
- `SESSION_COOKIE_SECURE`: usá `true` en Vercel/HTTPS.

No subas estos valores a GitHub. Cargalos como variables de entorno en Vercel.

El `MERCADOLIBRE_REFRESH_TOKEN` se genera una sola vez autorizando tu propia cuenta de MercadoLibre. Los usuarios finales no tienen que hacer ese paso.

## OAuth por usuario opcional

Si más adelante querés que cada usuario autorice su propia cuenta, activá:

- `ENABLE_USER_OAUTH=true`
- `MERCADOLIBRE_CLIENT_ID`
- `MERCADOLIBRE_CLIENT_SECRET`
- `MERCADOLIBRE_REDIRECT_URI`

En ese modo, MercadoLibre mostrará una pantalla de permisos al usuario.

## Deploy en Vercel

1. Subí este proyecto a GitHub.
2. Importalo desde Vercel.
3. Configurá las variables de entorno:
   - `MERCADOLIBRE_CLIENT_ID`
   - `MERCADOLIBRE_CLIENT_SECRET`
   - `MERCADOLIBRE_REFRESH_TOKEN`
   - `FLASK_SECRET_KEY`
   - `SESSION_COOKIE_SECURE=true`
4. Hacé redeploy si el proyecto ya estaba desplegado.

La app usa `vercel.json` para servir Flask con `@vercel/python`.

## Qué hace

- Consulta MercadoLibre Argentina (`MLA`) en la categoría de autos `MLA1744`.
- Busca por marca, modelo y año.
- Convierte precios en USD a ARS usando la cotización cargada.
- Calcula promedio, mínimo, máximo, mediana y desviación estándar relativa.
- Muestra el listado con link a cada publicación.
