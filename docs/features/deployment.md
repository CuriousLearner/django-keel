# Deployment Options

Django Keel supports multiple deployment targets, from self-hosted Kubernetes to managed cloud platforms.

## Overview

| Platform | Type | Complexity | Cost | Best For |
|----------|------|------------|------|----------|
| **Kubernetes** | Self-hosted | High | Variable | Large-scale, enterprise |
| **AWS ECS Fargate** | Managed containers | Medium | Pay-per-use | AWS ecosystem, scalable apps |
| **Fly.io** | Global edge | Low | Pay-per-use ([pricing](https://docs.fly.io/about/pricing)) | Global deployment, low latency |
| **Render** | Platform-as-Service | Very Low | Paid plan per service ([pricing](https://render.com/pricing)) | Quick deployment, hobby projects |
| **AWS EC2 (Ansible)** | Self-hosted VMs | Medium | Variable | Full control, custom setup |
| **Docker** | Containerized | Low | N/A | Any container platform |

## Kubernetes

**Production-grade orchestration for large-scale applications**

- Helm chart for package management
- Kustomize overlays for environment-specific configs (dev/prod)
- CloudNativePG for PostgreSQL
- Values-driven ingress configuration
- Multi-region support

**When to use:**
- Large-scale applications (100+ users)
- Need auto-scaling and high availability
- Complex microservices architecture
- Team has Kubernetes expertise

See [Kubernetes Deployment](../deployment/kubernetes.md) for details.

## AWS ECS Fargate

**Serverless containers on AWS without managing EC2 instances**

- No server management (Fargate)
- Application Load Balancer included
- Auto-scaling based on CPU/memory
- Multi-AZ deployment for high availability
- Integration with AWS services (RDS, S3, CloudWatch)
- Terraform infrastructure-as-code

**When to use:**
- Already using AWS ecosystem
- Want containers without EC2 management
- Need auto-scaling and load balancing
- Prefer serverless approach

**Quick start:**
```bash
# Deploy directory included when deployment_targets includes 'aws-ecs-fargate'
cd deploy/ecs/terraform
terraform init
terraform apply
```

The new image repository is still empty. Continue with [Start the App](../deployment/ecs.md#5-start-the-app) in the ECS guide.

## Fly.io

**Global edge deployment with automatic scaling**

- Deploy close to users worldwide
- Automatic HTTPS and SSL
- PostgreSQL included
- Redis available
- Billed by usage, with a small monthly allowance on the [Free plan](https://docs.fly.io/about/free-plan), which has no Redis
- Deploy with one command: `fly deploy`

**When to use:**
- Need global deployment
- Want low latency worldwide
- Quick deployment (minutes)
- Starting small and paying by usage
- Mobile app backend

**Quick start:**
```bash
# Deploy directory included when deployment_targets includes 'flyio'
bash deploy/flyio/deploy.sh
```

See [Fly.io Deployment](../deployment/flyio.md) for details.

## Render

**Simple platform-as-service with automatic deploys**

- Deploy from GitHub with one click
- Automatic deploys on git push
- PostgreSQL and Redis included
- Automatic SSL certificates
- [Free instances](https://render.com/docs/free) for trying things out; the generated Blueprint uses paid plans for the web service and the database
- Zero configuration required

**When to use:**
- Hobby projects and MVPs
- Want zero DevOps overhead
- Auto-deploy from GitHub
- Starting on small paid plans
- Learning Django deployment

**Quick start:**
```bash
# render.yaml included when deployment_targets includes 'render'
# 1. Push to GitHub
# 2. Connect repository in Render dashboard
# 3. Select render.yaml
# 4. Click "Apply"
```

See [Render Deployment](../deployment/render.md) for details.

## AWS EC2 (Ansible)

**Traditional VM deployment with full control**

- Automated provisioning with Ansible
- Caddy reverse proxy with auto-HTTPS
- Systemd service management
- Full control over infrastructure

**When to use:**
- Need full control of infrastructure
- Want traditional VM deployment
- Have Ansible expertise
- Specific compliance requirements

See [AWS EC2 Deployment](../deployment/aws-ec2.md) for details.

## Docker

**Containerized deployment for any platform**

All projects include:
- Optimized Dockerfile (single Python stage, plus a Node build stage with Vite)
- docker-compose.yml for local development
- Production-ready configuration

**When to use:**
- Deploying to any container platform
- Local development environment
- Custom deployment setup
- Building CI/CD pipelines

See [Docker Deployment](../deployment/docker.md) for details.

## Comparison

### By Use Case

**Hobby/Personal Project:**
- Best: Render (small paid plans, auto-deploy)
- Alternative: Fly.io (billed by usage, global edge)

**Startup/MVP:**
- Best: Fly.io (global, scalable)
- Alternative: Render (simple), ECS Fargate (AWS ecosystem)

**Production App (< 1000 users):**
- Best: Fly.io or ECS Fargate
- Alternative: Render (Standard plan)

**Production App (1000+ users):**
- Best: Kubernetes or ECS Fargate
- Alternative: Fly.io (with scaling)

**Enterprise:**
- Best: Kubernetes (self-hosted or managed)
- Alternative: ECS Fargate (AWS)

### By Developer Experience

**Easiest to Deploy:**
1. Render (one-click from GitHub)
2. Fly.io (`fly deploy`)
3. ECS Fargate (with Terraform)
4. AWS EC2 (with Ansible)
5. Kubernetes (most complex)

**Least DevOps Required:**
1. Render
2. Fly.io
3. ECS Fargate
4. AWS EC2
5. Kubernetes

### By Cost (Production)

**Limited Free Tier:**
- Render ([limits](https://render.com/docs/free)): web services spin down when idle, and the database expires after 30 days
- Fly.io ([limits](https://docs.fly.io/about/free-plan)): a small monthly usage allowance, without Redis

**Low Cost:**
- Render Starter ([pricing](https://render.com/pricing))
- Fly.io (small instance, [pricing](https://docs.fly.io/about/pricing))
- AWS ECS Fargate (small tasks)

**Medium Cost:**
- Fly.io (multiple regions)
- ECS Fargate (multiple tasks)
- AWS EC2 (small instances)

**High Cost:**
- Kubernetes (multiple nodes)
- ECS Fargate (large scale)
- AWS EC2 (large instances)

## Configuration

### Deployment Targets

When creating a project, pick deployment targets in the interactive multi-select, or pre-answer them in a data file:

```yaml
# answers.yml
deployment_targets:
  - kubernetes
  - flyio
  - render
```

```bash
copier copy --trust --data-file answers.yml gh:CuriousLearner/django-keel myproject
```

Available options:
- `kubernetes` - K8s with Helm + Kustomize
- `render` - Render.com
- `flyio` - Fly.io
- `aws-ecs-fargate` - AWS ECS Fargate (Terraform)
- `aws-ec2-ansible` - EC2 with Ansible
- `docker` - Docker Compose

The multi-select can be left empty; `Dockerfile` and `docker-compose.yml` are always generated regardless.

### Generated Files

Each deployment target generates specific files:

**Kubernetes:**
- `deploy/k8s/helm/` - Helm charts
- `deploy/k8s/kustomize/` - Kustomize overlays

**ECS Fargate:**
- `deploy/ecs/terraform/` - Terraform configs
- `deploy/ecs/README.md` - Deployment guide

**Fly.io:**
- `fly.toml` - Fly.io configuration
- `deploy/flyio/README.md` - Deployment guide

**Render:**
- `render.yaml` - Render blueprint
- `deploy/render/build.sh` - Build script
- `deploy/render/README.md` - Deployment guide

**AWS EC2:**
- `deploy/ansible/` - Ansible playbooks

**Docker (always included):**
- `Dockerfile` - Container image
- `docker-compose.yml` - Local development

## Migration Between Platforms

### From Render to Fly.io

First deploy the same commit to Fly.io with `bash deploy/flyio/deploy.sh`, which also creates the database. Then suspend the services on Render that write to the old database, because rows saved after the export are not copied.

On Render, add your IP address under **Networking** on the database's **Info** page, which also shows the external URL. Use `pg_dump` 18 or newer:

```bash
# Export database
pg_dump --dbname="<external-database-url>" -n public --no-owner --no-privileges --clean --if-exists > dump.sql

# Import to Fly.io, and enter dump.sql when it asks for a path
bash deploy/flyio/manage_db.sh restore
```

### From Fly.io to ECS

First deploy the same commit to ECS. The import replaces the rows that the ECS database already has. Rows saved on Fly.io after the backup are not copied, so do this while nobody uses the app.

```bash
# Export from Fly.io to backups/
bash deploy/flyio/manage_db.sh backup

# Import to RDS, from a machine inside the VPC with the app security group
gunzip -c backups/<backup-file>.sql.gz | psql -h <rds-endpoint> -U postgres -d myproject -v ON_ERROR_STOP=1 --single-transaction
```

### From Any Platform to Kubernetes

Use standard PostgreSQL dump/restore and update configurations.

## Best Practices

### All Platforms

1. **Environment Variables**: Never commit secrets
2. **Database Backups**: Enable automated backups
3. **SSL/HTTPS**: Always use HTTPS in production
4. **Monitoring**: Set up error tracking (Sentry)
5. **Logging**: Use structured JSON logging

### Static/Media Files

WhiteNoise serves static files from the image on every target. For media uploads:

- **Render/Fly.io**: Use S3 for media files
- **ECS**: S3 for media files
- **Kubernetes**: S3 or GCS

The S3, GCS and Azure backends upload without a public ACL and link to uploads with signed URLs that expire, so the bucket or container can stay private. On S3, set `AWS_S3_REGION_NAME` to the bucket's region: presigned URLs are signed for it. A second upload with a name already in use gets a new name instead of replacing the first file. Checking whether a name is taken needs `s3:ListBucket` and `s3:GetObject` on the bucket: without `s3:ListBucket`, S3 answers 403 rather than 404 for a free name and the upload fails. The ECS task role already has both.

### Database

- **Development**: SQLite or Docker Postgres
- **Staging/Production**: Managed PostgreSQL (RDS, Render DB, [Fly Managed Postgres](../deployment/flyio.md#database))

## Resources

- [Kubernetes Deployment Guide](../deployment/kubernetes.md)
- [ECS Fargate Deployment Guide](../deployment/ecs.md)
- [Fly.io Deployment Guide](../deployment/flyio.md)
- [Render Deployment Guide](../deployment/render.md)
- [AWS EC2 Deployment Guide](../deployment/aws-ec2.md)
- [Docker Guide](../deployment/docker.md)

## Support

Each deployment platform has comprehensive documentation in the `deploy/` directory of generated projects.
