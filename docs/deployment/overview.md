# 🚀 Deployment Overview

Django Keel provides production-ready deployment configurations for 6 platforms. Choose based on your needs, budget, and expertise.

## Quick Comparison

| Platform | Best For | Complexity | Monthly Cost* | Auto-Scale | Documentation |
|----------|----------|------------|---------------|------------|---------------|
| **Render** | MVPs, hobby projects | ⭐ Easy | Web service and database each on a paid plan ([pricing](https://render.com/pricing)) | ✅ Yes | [Guide](render.md) |
| **Fly.io** | Global apps, startups | ⭐⭐ Medium | Billed by usage ([pricing](https://docs.fly.io/about/pricing)) | ✅ Yes | [Guide](flyio.md) |
| **Docker** | Any platform | ⭐⭐ Medium | Varies | Platform-dependent | [Guide](docker.md) |
| **AWS EC2** | Full control, on-premise style | ⭐⭐⭐ Advanced | $50-200 | Manual setup | [Guide](aws-ec2.md) |
| **AWS ECS** | Serverless containers | ⭐⭐⭐⭐ Complex | $97-500+ | ✅ Yes | [Guide](ecs.md) |
| **Kubernetes** | Enterprise, multi-cloud | ⭐⭐⭐⭐⭐ Expert | $200-2000+ | ✅ Yes | [Guide](kubernetes.md) |

*Estimated costs for small-medium apps with PostgreSQL, Redis, and basic scaling.

## Platform Guides

### 🟢 Ready for Production

All platforms below have comprehensive documentation and tested deployment configurations:

- **[Render](render.md)** - Zero-config PaaS deployment with `render.yaml`
- **[Fly.io](flyio.md)** - Global edge network deployment with `fly.toml`
- **[AWS ECS Fargate](ecs.md)** - Serverless containers with Terraform IaC
- **[Docker](docker.md)** - Universal containerization for any platform
- **[AWS EC2 (Ansible)](aws-ec2.md)** - Traditional VMs with automation
- **[Kubernetes](kubernetes.md)** - Enterprise orchestration with Helm/Kustomize

## Decision Guide

### Choose Render if:
✅ You want **one-click deployment** from GitHub
✅ You're building an **MVP or hobby project**
✅ You don't want to **manage infrastructure**
✅ You want **small paid plans**: the web service and the database are each billed on their own plan ([pricing](https://render.com/pricing))
✅ You prefer **PaaS simplicity**

**Free tier:** Web services that spin down when idle and a database that expires after 30 days ([limits](https://render.com/docs/free))
**Scaling:** More instances by hand, or automatically in a [Pro workspace](https://render.com/docs/scaling)
**Database:** Managed PostgreSQL + Redis included

### Choose Fly.io if:
✅ You need **global edge deployment** ([many regions](https://docs.fly.io/reference/regions))
✅ You want **low latency worldwide**
✅ You're a **startup with growth plans**
✅ You need **multi-region** by default
✅ You want to **pay by usage** ([pricing](https://docs.fly.io/about/pricing))

**Free tier:** A small monthly usage allowance, without Redis ([limits](https://docs.fly.io/about/free-plan))
**Scaling:** Starts and stops the machines you create, in the regions you choose
**Special:** Anycast routing, WebSocket support

### Choose Docker if:
✅ You want **maximum portability**
✅ You'll **deploy to multiple platforms**
✅ You need **local dev/prod parity**
✅ You're **platform-agnostic**
✅ You have **specific hosting requirements**

**Flexibility:** Deploy anywhere that runs Docker
**Dev Experience:** Identical local and production environments
**Options:** DigitalOcean, Linode, self-hosted, etc.

### Choose AWS EC2 if:
✅ You need **full server control**
✅ You want **on-premise-style deployment**
✅ You have **DevOps experience**
✅ You need **specific OS configurations**
✅ You prefer **traditional VMs**

**Control:** Full root access, custom kernels
**Automation:** Ansible playbooks included
**Cost:** Reserved instances up to 60% savings

### Choose AWS ECS if:
✅ You want **serverless containers**
✅ You're **already on AWS ecosystem**
✅ You need **high availability** (Multi-AZ)
✅ You want **AWS service integrations**
✅ You prefer **managed infrastructure**

**Management:** No servers to manage
**Integration:** Native RDS, ElastiCache, S3, CloudWatch
**HA:** Multi-AZ deployment with auto-failover
**Cost:** ~$97/month minimal setup (see [ECS guide](ecs.md))

### Choose Kubernetes if:
✅ You're at **enterprise scale**
✅ You need **advanced orchestration**
✅ You have **Kubernetes expertise**
✅ You require **multi-cloud deployment**
✅ You need **advanced traffic management**

**Deployment:** Helm charts + Kustomize overlays
**Scale:** Handle massive traffic with ease
**Ecosystem:** Largest cloud-native ecosystem

## Feature Matrix

| Feature | Render | Fly.io | Docker | EC2 | ECS | K8s |
|---------|--------|--------|--------|-----|-----|-----|
| **Setup Time** | 10 min | 15 min | 20 min | 1 hour | 2 hours | 4+ hours |
| **Free Tier** | ⚠️ Limited | ⚠️ Limited | N/A | ⚠️ Limited | ❌ No | ❌ No |
| **Managed DB** | ✅ Yes | ⚠️ [Optional](flyio.md#database) | ❌ DIY | ❌ DIY | ✅ RDS | ⚠️ Operator |
| **Auto SSL** | ✅ Free | ✅ Free | ⚠️ Manual | ⚠️ ACM | ✅ ACM | ⚠️ Cert Manager |
| **Auto Scaling** | ✅ Yes | ✅ Yes | ❌ No | ⚠️ Manual | ✅ Yes | ✅ Yes |
| **Multi-Region** | ❌ No | ✅ Yes | Manual | Manual | Manual | ✅ Yes |
| **Logs/Metrics** | Built-in | Built-in | 3rd party | CloudWatch | CloudWatch | Prometheus |
| **Blue/Green Deploy** | ❌ No | ⚠️ Via config | Manual | Manual | ✅ Yes | ✅ Yes |
| **Rollback** | Manual | ✅ Yes | Manual | Manual | ✅ Yes | ✅ Yes |
| **Cost Control** | Good | Good | Varies | Good | Fair | Complex |

## Deployment Files Generated

When you select deployment targets during project generation, Django Keel creates:

### Render
```
deploy/render/
├── build.sh              # Build script
└── README.md
render.yaml               # Blueprint config (root)
.python-version           # Python version Render installs (root)
```

### Fly.io
```
deploy/flyio/
├── README.md
├── deploy.sh             # Deployment automation
├── setup_env.sh          # Interactive secrets setup
└── manage_db.sh          # Database utilities
fly.toml                  # App config (root)
```

### Docker

`Dockerfile` and `docker-compose.yml` are always generated at the project root, regardless of deployment targets. The Dockerfile is a single Python stage (plus a Node `frontend-builder` stage when using Vite). Selecting the `docker` target does not generate any additional files.

```
Dockerfile                # Container image
docker-compose.yml        # Local development stack
```

### AWS EC2 (Ansible)
```
deploy/ansible/
├── playbooks/
│   └── deploy.yml        # Server setup + app deployment
├── templates/
│   ├── Caddyfile.j2      # Caddy reverse proxy config
│   └── <project_slug>.service.j2  # systemd unit
└── README.md
```

### AWS ECS (Terraform)
```
deploy/ecs/
├── deploy.sh             # Deployment script
├── README.md
└── terraform/
    ├── main.tf
    ├── variables.tf
    ├── outputs.tf
    ├── network.tf
    ├── ecs.tf
    ├── alb.tf
    ├── database.tf
    ├── storage.tf
    ├── security.tf
    ├── ecr.tf
    ├── monitoring.tf
    └── terraform.tfvars.example
```

### Kubernetes
```
deploy/k8s/
├── helm/
│   └── my_project/
│       ├── Chart.yaml
│       ├── values.yaml
│       └── templates/
├── kustomize/
│   ├── base/
│   └── overlays/
│       ├── dev/
│       └── prod/
├── operators/
│   └── postgresql-cluster.yaml
├── monitoring/                    # observability_level: full
│   ├── grafana-dashboard.json
│   └── prometheus-servicemonitor.yaml
├── DEPLOYMENT.md
└── README.md
```

## Getting Started

### 1. During Project Generation

Select your deployment targets when prompted:

```bash
copier copy --trust gh:CuriousLearner/django-keel my-project
```

```
🎤 Deployment targets
   [kubernetes, render, flyio, aws-ecs-fargate, aws-ec2-ansible, docker]
```

The question is a multi-select - pick as many targets as you want (or none).

### 2. After Generation

Deployment files are created in `deploy/` directory and root:

```bash
cd my-project
ls deploy/
# Output: the subdirs for your selected targets, e.g. render/ k8s/ ecs/ flyio/ ansible/
# The docker target is a docs-only toggle and generates no deploy/ files
```

### 3. Follow Platform Guide

Each platform has a detailed README:

```bash
# Example: Render deployment
cat deploy/render/README.md

# Or read online
# https://django-keel.readthedocs.io/deployment/render/
```

## Common Deployment Patterns

### Staging + Production

Most platforms support multiple environments:

**Render:**
```yaml
# render.yaml - separate services
services:
  - name: myapp-staging
    branch: staging
  - name: myapp-production
    branch: main
```

**Fly.io:**
```bash
# Separate apps
fly apps create myapp-staging
fly apps create myapp-production
```

**Kubernetes:**
```bash
# Kustomize overlays, generated for dev and prod
kubectl apply -k deploy/k8s/kustomize/overlays/dev
kubectl apply -k deploy/k8s/kustomize/overlays/prod
```

### Multi-Region Deployment

**Fly.io** (easiest):
```bash
# Run 2 machines in each region: Amsterdam, São Paulo, Sydney
fly scale count 2 --region ams,gru,syd
```

**Kubernetes** (most control):
```yaml
# Multi-cluster with Kustomize
clusters:
  - us-west-2
  - eu-central-1
  - ap-southeast-1
```

### Hybrid Approach

You can mix platforms:

- **Primary:** AWS ECS (us-east-1) for main traffic
- **Edge:** Fly.io for global CDN/API edge
- **Development:** Docker Compose locally
- **Staging:** Render for cost efficiency

## Cost Optimization Tips

### All Platforms
1. **Use spot instances** for non-production (EC2, ECS)
2. **Scale down** at night/weekends (automation)
3. **Use reserved instances** for production (AWS)
4. **Monitor costs** with alerts (AWS Cost Explorer, Datadog)

### Platform-Specific

**Render:**
- Use starter plan for staging ([pricing](https://render.com/pricing))
- Suspend staging when not in use
- Combine services where possible

**Fly.io:**
- Try small apps without Redis on the [Free plan](https://docs.fly.io/about/free-plan)
- Use shared-cpu-1x for dev/staging
- Scale to 0 for inactive apps

**AWS ECS:**
- Use Fargate Spot (70% discount)
- Right-size task definitions
- Use S3 for static files (cheaper than EFS)
- Single NAT gateway for non-prod (~$35/month savings)

**Kubernetes:**
- Use cluster autoscaler
- Implement pod resource requests/limits
- Use spot/preemptible instances
- Consider managed K8s (EKS, GKE) vs self-hosted

## Production Checklist

Before deploying to production, ensure:

### Security
- [ ] Environment variables stored securely (not in code)
- [ ] `DEBUG=False` in production
- [ ] `ALLOWED_HOSTS` configured correctly
- [ ] Strong `DJANGO_SECRET_KEY` set
- [ ] HTTPS enabled (SSL certificates)
- [ ] Database passwords rotated regularly
- [ ] WAF enabled (if using AWS)
- [ ] Security headers configured

### Database
- [ ] Automated backups enabled
- [ ] Backup retention policy set (7-30 days)
- [ ] Database replication configured (if critical)
- [ ] Connection pooling enabled (PgBouncer)
- [ ] Slow query monitoring enabled

### Monitoring
- [ ] Error tracking (Sentry) configured
- [ ] Logging aggregation set up
- [ ] Uptime monitoring (Pingdom, UptimeRobot)
- [ ] Alerts for critical errors
- [ ] Metrics dashboards created
- [ ] APM enabled (New Relic, Datadog)

### Performance
- [ ] Static files served via CDN (CloudFront, Cloudflare)
- [ ] Redis caching configured
- [ ] Database indexes optimized
- [ ] Django DEBUG toolbar disabled
- [ ] Gzip compression enabled
- [ ] Load testing completed

### Deployment
- [ ] CI/CD pipeline configured
- [ ] Automated tests passing
- [ ] Rollback procedure documented
- [ ] Zero-downtime deployment tested
- [ ] Database migration strategy defined
- [ ] Health check endpoints working (`/health/alive/`, `/health/health/`)
- [ ] `EMAIL_*` variables set; without an SMTP server, sign-up and team invitations fail (see "Deployment" in the generated `README.md`)

### Documentation
- [ ] Deployment runbook created
- [ ] Incident response plan documented
- [ ] Architecture diagram updated
- [ ] DNS records documented
- [ ] Secrets/credentials inventory maintained

## Troubleshooting

### Build Failures

**Symptoms:** Docker build fails, image too large

**Solutions:**
1. Check `.dockerignore` includes `node_modules`, `.git`, `*.pyc`
2. Verify base image is available
3. Check Python version matches

### Database Connection Issues

**Symptoms:** `OperationalError: could not connect to server`

**Solutions:**
1. Check `DATABASE_URL` environment variable
2. Verify database host is accessible (security groups, VPC)
3. Test connection: `psql $DATABASE_URL`
4. Check database is running: `docker ps` or cloud dashboard

### Static Files Not Loading

**Symptoms:** 404 errors for CSS/JS files

**Solutions:**
1. Run `python manage.py collectstatic --noinput`
2. Check `STATIC_ROOT` and `STATIC_URL` settings
3. Verify storage backend (S3, WhiteNoise) configured
4. Ensure CDN is not caching old files

### Health Check Failures

**Symptoms:** App marked unhealthy, keeps restarting

**Solutions:**
1. Check `/health/alive/` and `/health/health/` return 200
2. Verify database migrations ran
3. Check container logs for startup errors
4. Increase health check grace period

## Migration Between Platforms

### From Render → AWS ECS

1. **Export data:** first add your IP address under **Networking** on the database's **Info** page, which also shows the external URL. Use `pg_dump` 18 or newer:
   ```bash
   pg_dump --dbname="<external-database-url>" -n public --no-owner --no-privileges > backup.sql
   ```

2. **Restore to RDS:** the database is in private subnets and accepts only the app's security group, so run this inside the VPC, for example on a temporary EC2 instance with that group. The ECS deployment has already created the tables, so empty the database first. This deletes everything in it, so check that the URL points to the new database. The dump creates the schema again:
   ```bash
   psql "$RDS_DATABASE_URL" -c 'DROP SCHEMA public CASCADE'
   psql "$RDS_DATABASE_URL" -v ON_ERROR_STOP=1 < backup.sql
   ```

3. **Update DNS:**
   - Point domain to ALB DNS name

### From Docker → Kubernetes

1. **Same Docker image** - No rebuild needed
2. **Create K8s manifests** or use Helm
3. **Migrate data** to managed database
4. **Deploy** with kubectl or Helm

### From Any Platform → Fly.io

1. **Launch app:** the script generated for Fly.io creates the app and its database, sets the required secrets and deploys:
   ```bash
   bash deploy/flyio/deploy.sh
   ```

2. **Migrate data:** stop the old app first, because rows saved after the export are not copied. Use a `pg_dump` at least as new as the old server. The restore asks for the path to `backup.sql`, then replaces the tables in the app's database:
   ```bash
   pg_dump --dbname="<old-database-url>" -n public --no-owner --no-privileges --clean --if-exists > backup.sql
   bash deploy/flyio/manage_db.sh restore
   ```

## Support & Resources

### Platform Documentation
- [Render Docs](https://render.com/docs)
- [Fly.io Docs](https://docs.fly.io/)
- [Docker Docs](https://docs.docker.com/)
- [AWS ECS Docs](https://docs.aws.amazon.com/ecs/)
- [Kubernetes Docs](https://kubernetes.io/docs/home/)

### Community
- [Django Keel Discussions](https://github.com/CuriousLearner/django-keel/discussions)
- [Django Forum](https://forum.djangoproject.com/)
- Platform-specific forums (see individual guides)

### Professional Support
- Managed Kubernetes: EKS, GKE, AKS
- Deployment consulting: Contact Django Keel maintainers
- Training: See individual platform training resources

## Next Steps

1. **Choose your platform** using the decision guide above
2. **Read the detailed guide** for your chosen platform(s)
3. **Follow the deployment checklist** before going live
4. **Set up monitoring** from day one
5. **Document your setup** for your team

---

**Questions?** Check the [Troubleshooting](#troubleshooting) section or open a [Discussion](https://github.com/CuriousLearner/django-keel/discussions).
