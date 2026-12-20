# Frontend Options

Choose the frontend approach that fits your project.

## Options

### None (API-only)

Pure API backend - perfect for mobile apps or when you have a separate frontend.

### HTMX + Tailwind CSS

Modern, minimal-JavaScript approach with server-rendered HTML.

- **HTMX** for dynamic interactions
- **Tailwind CSS** for styling
- **Alpine.js** for lightweight JavaScript

#### Asset Bundling Options

When you select HTMX + Tailwind, you can choose how assets are delivered:

| Option | Best For | Build Step | External Dependencies |
|--------|----------|------------|----------------------|
| **Vite** (default) | Production apps | Yes | None |
| **CDN** | Prototyping | No | Yes (jsDelivr) |

**Vite (Recommended for Production)**

- Bundles Tailwind CSS, HTMX, and Alpine.js locally
- No external CDN dependencies in production
- Proper CSS purging for smaller bundles
- Hot Module Replacement (HMR) in development
- Uses `django-vite` for seamless Django integration

**Development with Docker (Recommended):**
```bash
docker-compose up  # Starts Django + Vite dev server together
```

**Development without Docker:**
```bash
# Terminal 1: Start Vite dev server
cd frontend
npm install
npm run dev

# Terminal 2: Start Django
python manage.py runserver
```

**Building for Production:**
```bash
# Build optimized assets locally
cd frontend
npm run build  # Outputs to static/dist/

# Or let Docker handle it
docker build -t myapp .  # Multi-stage build includes npm run build
```

**Troubleshooting:**

| Issue | Solution |
|-------|----------|
| Vite HMR not working in Docker | Leave `VITE_DEV_SERVER_HOST` at its default, `localhost`: django-vite writes it into the page, and the browser reaches the `vite` service through the published port 5173 |
| Styles not updating | Check the `@source` path in `frontend/src/styles.css` points at your templates |
| Assets 404 in production | Run `python manage.py collectstatic` after building |
| `django_vite` template errors | Ensure `DEBUG=False` uses built manifest, not dev server |

**CDN (Prototyping Only, No Build Step)**

- htmx, Alpine.js and Tailwind's browser build load from jsDelivr at pinned versions with Subresource Integrity hashes
- Zero configuration needed
- For prototyping only: Tailwind's browser build compiles styles in the page at runtime and is not intended for production, so use Vite in production
- With `security_profile: strict`, the Content Security Policy allows exactly these three files in `script-src`, not the whole jsDelivr host, which also serves any npm package or GitHub file

#### Content Security Policy

Both bundling options use Alpine's CSP build, which evaluates expressions without `eval`, so pages work under `security_profile: strict` (no `'unsafe-eval'`). The CSP build doesn't support arrow functions, template literals, destructuring, the spread operator, globals such as `window`, property assignments such as `user.name = 'x'`, or `x-html`; move that logic into components registered with `Alpine.data()`. Under the strict policy, htmx features that evaluate JavaScript are blocked: `hx-on`, `hx-vars`, `js:` values in `hx-vals`, and event filters in `hx-trigger`.

#### CSRF

`templates/base.html` puts Django's CSRF token in an `hx-headers` attribute on `<body>`, so every htmx request sends it and `hx-post`, `hx-put`, `hx-patch` and `hx-delete` work outside a form with `{% csrf_token %}`. JavaScript can't read the token from the cookie, because production sets `CSRF_COOKIE_HTTPONLY`. htmx parses `hx-headers` as JSON, not with `eval`, so this works under the strict policy too.

### Next.js

Full-featured React framework for building modern web applications.

See the [Usage Guide](overview.md) for detailed frontend configuration.
