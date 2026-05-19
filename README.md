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

## Uso por otros usuarios sin login

Por defecto, los usuarios no tienen que conectar ni autorizar su cuenta de MercadoLibre.
La app usa un token configurado en el servidor y descarta los resultados después de mostrarlos.

Variables necesarias:

- `MERCADOLIBRE_ACCESS_TOKEN`: token usado por el backend para consultar la API oficial.
- `FLASK_SECRET_KEY`: clave larga y aleatoria para firmar la sesión.
- `SESSION_COOKIE_SECURE`: usá `true` en Vercel/HTTPS.

No subas estos valores a GitHub. Cargalos como variables de entorno en Vercel.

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
   - `MERCADOLIBRE_ACCESS_TOKEN`
   - `FLASK_SECRET_KEY`
   - `SESSION_COOKIE_SECURE=true`
4. Deploy.

La app usa `vercel.json` para servir Flask con `@vercel/python`.

## Qué hace

- Consulta MercadoLibre Argentina (`MLA`) en la categoría de autos `MLA1744`.
- Busca por marca, modelo y año.
- Convierte precios en USD a ARS usando la cotización cargada.
- Calcula promedio, mínimo, máximo, mediana y desviación estándar relativa.
- Muestra el listado con link a cada publicación.
