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

## Uso por otros usuarios

La app está preparada para que cada usuario conecte su propia cuenta con OAuth.
No compartas tu access token ni tu `client_secret` con los usuarios.

Variables necesarias:

- `MERCADOLIBRE_CLIENT_ID`: App ID de tu aplicación de MercadoLibre.
- `MERCADOLIBRE_CLIENT_SECRET`: Client Secret de tu aplicación.
- `MERCADOLIBRE_REDIRECT_URI`: URL de callback registrada en MercadoLibre.
- `FLASK_SECRET_KEY`: clave larga y aleatoria para firmar la sesión.
- `SESSION_COOKIE_SECURE`: usá `true` en Vercel/HTTPS.

Para desarrollo local, una redirect URI típica es:

`http://127.0.0.1:5001/auth/callback`

Para Vercel, usá:

`https://tu-dominio.vercel.app/auth/callback`

Esa misma URL debe estar cargada en la configuración de tu app en MercadoLibre Developers.

## Deploy en Vercel

1. Subí este proyecto a GitHub.
2. Importalo desde Vercel.
3. Configurá las variables de entorno:
   - `MERCADOLIBRE_CLIENT_ID`
   - `MERCADOLIBRE_CLIENT_SECRET`
   - `MERCADOLIBRE_REDIRECT_URI`
   - `FLASK_SECRET_KEY`
   - `SESSION_COOKIE_SECURE=true`
4. En MercadoLibre Developers, registrá la misma redirect URI:
   - `https://tu-dominio.vercel.app/auth/callback`
5. Deploy.

La app usa `vercel.json` para servir Flask con `@vercel/python`.

## Token de emergencia

También podés usar `MERCADOLIBRE_ACCESS_TOKEN` como fallback para pruebas internas, pero no es lo recomendado para una app pública.

## Qué hace

- Consulta MercadoLibre Argentina (`MLA`) en la categoría de autos `MLA1744`.
- Busca por marca, modelo y año.
- Convierte precios en USD a ARS usando la cotización cargada.
- Calcula promedio, mínimo, máximo, mediana y desviación estándar relativa.
- Muestra el listado con link a cada publicación.
