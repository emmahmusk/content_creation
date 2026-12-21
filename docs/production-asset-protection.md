# Production asset protection

The browser must receive the HTML, CSS, JavaScript, and API responses needed to show the interface. Minification makes first party assets smaller and less convenient to read; it does not make browser code secret. Keep credentials, privileged decisions, and private records on the Django server.

The Docker build runs `npm ci`, `npm run build:assets`, and `collectstatic`. The asset step produces minified CSS and JavaScript in `.asset_build/` without source maps. In production, Django collects those files ahead of the editable source assets. Both generated directories are excluded from Git. WhiteNoise continues to serve the collected, hashed assets.

For a non-Docker deployment, run these steps before starting the app:

```sh
npm ci
npm run build:assets
python manage.py collectstatic --noinput --ignore='*.map'
```

Set `DEBUG=False` and a unique `SECRET_KEY` in the deployment environment. Production startup rejects the development key and the documented placeholder. Never put provider secrets in templates, browser scripts, or public API responses.
