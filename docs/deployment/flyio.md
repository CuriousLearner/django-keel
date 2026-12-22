# Fly.io Deployment

Deploy Django Keel projects globally with Fly.io's edge network.

## Overview

Fly.io runs your application close to users worldwide with:

- **Global edge deployment** - Deploy to many [regions](https://docs.fly.io/reference/regions)
- **Automatic HTTPS** - Free SSL certificates
- **PostgreSQL included** - An unmanaged cluster that [you maintain](#database)
- **Redis available** - Managed by Upstash, billed by usage
- **Usage-based billing** - A small monthly allowance on the [Free plan](#free-plan)
- **Near-instant deploys** - Deploy in seconds

## Prerequisites

- Fly.io account with a payment card; the [Free plan](#free-plan) doesn't cover projects that use Redis
- Fly CLI installed
- `flyio` selected in `deployment_targets` during generation

## What's Generated

A ready-to-use `fly.toml` at the project root, plus helper scripts in `deploy/flyio/`:

- `deploy.sh` - deployment automation
- `setup_env.sh` - interactive secrets setup (walks you through `fly secrets set`)
- `manage_db.sh` - database management utilities

## Installation

### Install Fly CLI

```bash
# macOS
brew install flyctl

# Linux
curl -L https://fly.io/install.sh | sh
```

On Windows, in PowerShell:

```powershell
iwr https://fly.io/install.ps1 -useb | iex
```

### Authenticate

```bash
fly auth login
```

## Quick Start

### 1. Check fly.toml

The generated `fly.toml` looks like this (Django Keel builds from the project's `Dockerfile`):

```toml
app = "your-project"
primary_region = "iad"  # Washington D.C. - change as needed

[build]

[deploy]
  release_command = "python manage.py migrate --noinput"

[env]
  DJANGO_SETTINGS_MODULE = "config.settings.prod"
  PORT = "8000"
  # Fly-Client-IP is the client; the last X-Forwarded-For entry is an IP address assigned to the app
  TRUSTED_CLIENT_IP_HEADER = "Fly-Client-IP"
  TRUSTED_PROXY_COUNT = "2"

[http_service]
  internal_port = 8000
  force_https = true
  auto_stop_machines = "stop"
  auto_start_machines = true
  min_machines_running = 1
  processes = ["app"]

  [http_service.concurrency]
    type = "connections"
    hard_limit = 25
    soft_limit = 20

[[http_service.checks]]
  grace_period = "10s"
  interval = "30s"
  method = "GET"
  timeout = "5s"
  path = "/health/health/"

[[vm]]
  size = "shared-cpu-1x"
  memory = "256mb"

[[statics]]
  guest_path = "/app/staticfiles"
  url_prefix = "/static/"
```

App names are unique across Fly.io. If yours is taken, replace it in `fly.toml`, in the scripts in `deploy/flyio/` and, if you use it, in the GitHub Actions workflow. If you change `primary_region`, the script in the next step puts the database and Redis there too.

### 2. Deploy

From your project directory:

```bash
bash deploy/flyio/deploy.sh
```

The script creates the app, its [database](#database) and, if the project needs it, Redis. Then it sets the required secrets and deploys. You can run it again, because it keeps what already exists. Your app will be live at `https://your-project.fly.dev`.

To do these steps by hand, follow "Manual Setup" in the generated `deploy/flyio/README.md`.

### 3. Set Optional Secrets

`bash deploy/flyio/setup_env.sh setup` asks for them, and `bash deploy/flyio/setup_env.sh apply` sends your answers to the app. Manually:

```bash
# If using AWS S3
fly secrets set AWS_ACCESS_KEY_ID=your-key
fly secrets set AWS_SECRET_ACCESS_KEY=your-secret
fly secrets set AWS_STORAGE_BUCKET_NAME=your-bucket

# If using Sentry
fly secrets set SENTRY_DSN=your-sentry-dsn

# If using Stripe
fly secrets set STRIPE_LIVE_PUBLIC_KEY=pk_live_...
fly secrets set STRIPE_LIVE_SECRET_KEY=sk_live_...
fly secrets set STRIPE_LIVE_MODE=True
```

## Database

`deploy.sh` creates a [Fly Postgres](https://docs.fly.io/unmanaged-postgres) cluster with one machine and sets the app's `DATABASE_URL`. Fly Postgres is unmanaged and Fly.io no longer maintains it, so upgrades, backups and recovery are your job. `bash deploy/flyio/manage_db.sh backup` makes a backup.

Fly.io now offers [Managed Postgres](https://docs.fly.io/postgres) instead. To use it, create the app with `fly apps create` and a cluster with `fly mpg create`, then connect them with `fly mpg attach` before you run `deploy.sh`, which keeps a `DATABASE_URL` that is already set.

## Multi-Region Deployment

Deploy to multiple regions for low latency worldwide:

```bash
# Run 2 machines in each region: Amsterdam, São Paulo, Sydney
fly scale count 2 --region ams,gru,syd
```

Fly.io automatically routes users to the nearest region.

## Adding Background Workers

### Celery Worker and Beat

With Celery enabled, the generated `fly.toml` already runs a worker process group from the same image (an empty `app` command runs the image's `CMD`). Celery reads its broker from `CELERY_BROKER_URL`, which `deploy/flyio/deploy.sh` sets to the Redis URL. For scheduled tasks, add a beat group:

```toml
[processes]
  app = ""
  worker = "celery -A config worker -l info"
  beat = "celery -A config beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler"
```

`[http_service]` keeps `processes = ["app"]` so only web machines receive traffic, then:

```bash
fly deploy
fly scale count app=2 worker=1 beat=1
```

## Volumes for Persistent Storage

If not using S3:

```bash
# Create a 10GB volume
fly volumes create data --size 10
```

Add it to `fly.toml`:

```toml
[[mounts]]
  source = "data"
  destination = "/data"
```

Update Django settings:

```python
MEDIA_ROOT = "/data/media"
```

## Custom Domains

### Add Domain

```bash
fly certs create yourdomain.com
fly certs create www.yourdomain.com
```

### Configure DNS

Add records to your DNS provider:

```
A     @     66.241.124.123  # Fly.io IP (check dashboard)
AAAA  @     2a09:8280:1::1  # IPv6
CNAME www   your-project.fly.dev
```

Fly.io automatically provisions SSL certificates.

## Monitoring

### View Logs

```bash
# Real-time logs
fly logs

# Recent lines, without streaming
fly logs --no-tail
```

### Metrics

```bash
# Dashboard
fly dashboard

# CLI metrics
fly status
fly machine list
```

### Monitoring Dashboard

Access at: `https://fly.io/apps/your-project/monitoring`

- Request rate
- Response time
- Error rate
- CPU/Memory usage

## Scaling

### Vertical Scaling

```bash
# List available VM sizes
fly platform vm-sizes

# Every deploy sets the size from the vm section of fly.toml, so change it there to keep it
# Scale to shared-cpu-2x with 2 CPU and 512MB RAM. If you run Celery, add --process-group app
fly scale vm shared-cpu-2x
```

VM Sizes:
- **shared-cpu-1x**: 1 CPU, 256MB RAM
- **shared-cpu-2x**: 2 CPU, 512MB RAM
- **performance-1x**: 1 vCPU, 2GB RAM
- **performance-2x**: 2 vCPU, 4GB RAM

### Horizontal Scaling

```bash
# Scale to 3 instances
fly scale count 3

# Scale per region
fly scale count 2 --region sjc
fly scale count 2 --region ams
```

### Auto Start/Stop

The generated `fly.toml` uses Fly's machine auto start/stop:

```toml
[http_service]
  auto_stop_machines = "stop"
  auto_start_machines = true
  min_machines_running = 1
```

Machines stop when idle and start on incoming traffic. Raise `min_machines_running` to keep more machines warm.

## Health Checks

The generated `fly.toml` points the HTTP check at `/health/health/`, which also queries the database. Fly.io stops routing to a machine while its check fails:

```toml
[[http_service.checks]]
  grace_period = "10s"
  interval = "30s"
  method = "GET"
  timeout = "5s"
  path = "/health/health/"
```

Django Keel provides this endpoint by default.

## Zero-Downtime Deployments

Fly.io handles this automatically:

1. Deploys new version
2. Waits for health checks to pass
3. Routes traffic to new version
4. Terminates old version

## Troubleshooting

### Build Fails

**Error: "No Dockerfile found"**
```bash
# Fly.io expects Dockerfile
# Django Keel provides one, so verify it exists
ls Dockerfile
```

### Database Connection

**Error: "could not connect to database"**
```bash
# Check DATABASE_URL is set
fly secrets list | grep DATABASE

# Test connection
fly ssh console -C "python manage.py showmigrations --plan"
```

### Memory Issues

**Error: "OOMKilled"**
```bash
# Check the size and memory of each machine
fly machine list

# Scale up to 512MB RAM
fly scale vm shared-cpu-2x
```

### SSL Certificate Issues

**Error: "certificate verification failed"**
```bash
# Check certificate status
fly certs show yourdomain.com

# Recreate certificate
fly certs remove yourdomain.com
fly certs create yourdomain.com
```

## Cost Optimization

### Free Plan

New accounts start on the Free plan. With a payment card on file, it covers a small amount of usage each month. If you use more, your organization moves to the pay-as-you-go Developer plan and pays for the whole month. The Free plan also limits how many Machines you can run and how large they are, and the Postgres cluster counts as one or more of them.

It doesn't include Upstash Redis. If your project uses Redis or Celery, upgrade to the Developer plan on the dashboard's **Billing** page before the first deploy.

Without Redis, Postgres and the app's two Machines use up the Machine limit after the first deploy. Every later deploy runs the migrations in one more Machine, so Fly.io refuses it until you run `fly scale count 1` or upgrade.

See the [Free plan limits](https://docs.fly.io/about/free-plan) and [pricing](https://docs.fly.io/about/pricing).

### Tips

1. **Use shared-cpu** for dev/staging
2. **Auto-scale down** during low traffic
3. **Optimize images** - Reduce Docker image size
4. **Use volumes** instead of S3 for small files
5. **Monitor usage** - Set billing alerts

## Production Checklist

- [ ] Set `DEBUG=False`
- [ ] Configure `ALLOWED_HOSTS` with your domain
- [ ] Set strong `DJANGO_SECRET_KEY`
- [ ] Enable Sentry for error tracking
- [ ] Set up database backups
- [ ] Configure custom domain with SSL
- [ ] Test Celery workers (if using)
- [ ] Set the `EMAIL_*` secrets; without an SMTP server, sign-up and team invitations fail (see "Deployment" in the generated `README.md`)
- [ ] Set the number of machines with `fly scale count`, and `min_machines_running` in `fly.toml`
- [ ] Set up monitoring alerts
- [ ] Enable database replication for critical apps

## Comparison with Other Platforms

| Feature | Fly.io | Render | Heroku |
|---------|--------|--------|--------|
| **Regions** | [Many](https://docs.fly.io/reference/regions) | [A few](https://render.com/docs/regions) | [US and EU, more with Private Spaces](https://devcenter.heroku.com/articles/regions) |
| **Free Tier** | [Limited](https://docs.fly.io/about/free-plan) | [Limited](https://render.com/docs/free) | No free tier |
| **Auto-scaling** | ✅ Yes | ✅ Yes | ✅ Yes |
| **SSL** | ✅ Free | ✅ Free | ✅ Free |
| **Pricing** | [By usage](https://docs.fly.io/about/pricing) | [Per service](https://render.com/pricing) | [Per dyno and add-on](https://www.heroku.com/pricing/) |

## Best Practices

1. **Deploy to multiple regions** - Low latency worldwide
2. **Use volumes** for persistent data (if not using S3)
3. **Monitor health checks** - Ensure endpoints respond
4. **Run enough machines** - Fly.io starts stopped machines on traffic, up to the number set with `fly scale count`
5. **Regular backups** - Snapshot PostgreSQL regularly
6. **Use Fly CLI** - Faster than web dashboard
7. **Keep fly.toml** in version control

## Further Reading

- [Fly.io Documentation](https://docs.fly.io/)
- [Fly.io Pricing](https://docs.fly.io/about/pricing)
- [Fly.io CLI Reference](https://docs.fly.io/flyctl)

## Support

- **Community Forum**: [community.fly.io](https://community.fly.io/)
- **Status**: [status.fly.io](https://status.fly.io/)
