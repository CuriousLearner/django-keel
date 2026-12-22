# AWS ECS Fargate Deployment

Deploy Django Keel with serverless containers using AWS ECS Fargate and Terraform.

## Overview

AWS ECS Fargate provides serverless container deployment with:

- **No server management** - AWS manages infrastructure
- **Auto-scaling** - Scale based on CPU/memory/requests
- **High availability** - Multi-AZ deployment
- **AWS integration** - RDS, S3, CloudWatch, Secrets Manager
- **Terraform IaC** - Infrastructure as code
- **Load balancing** - Application Load Balancer included

## Prerequisites

- AWS account with appropriate permissions
- AWS CLI configured (`aws configure`)
- Terraform installed (v1.5+)
- `aws-ecs-fargate` selected in `deployment_targets` during generation

## Quick Start

You can run everything with the generated `deploy/ecs/deploy.sh` script, which checks dependencies, runs Terraform, builds and pushes the image, runs the migrations and starts the services for you. The steps below show the manual flow. Before you run a `terraform` command from this page on an environment the script manages, put its workspace in front, as "Environment-Specific Deployments" in the generated `deploy/ecs/README.md` shows.

### 1. Configure Terraform Variables

```bash
cd deploy/ecs/terraform
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars`:

```hcl
# Project Configuration
project_name = "your-project"  # lowercase letters, digits and hyphens: AWS names reject underscores
environment  = "production"
aws_region   = "us-east-1"

# Container Configuration
container_cpu    = 512   # 0.5 vCPU
container_memory = 1024  # 1 GB

# Django Configuration
django_secret_key = "<generated-secret>"
django_debug      = false
allowed_hosts     = "yourdomain.com"

# Auto-scaling Configuration
desired_count = 2
min_capacity  = 2
max_capacity  = 10

# Database Configuration
use_aurora_serverless      = false
db_instance_class          = "db.t3.micro"
db_allocated_storage       = 20
db_backup_retention_period = 7
db_deletion_protection     = true

# Redis / Celery
enable_redis        = true
redis_node_type     = "cache.t3.micro"
enable_celery       = true
celery_worker_count = 2

# Domain Configuration (optional)
domain_name     = ""     # Leave empty for ALB URL only
create_dns_zone = false
```

See `variables.tf` for the full list (S3 buckets, monitoring, Sentry, Stripe, spot capacity, tags).

### 2. Initialize Terraform

```bash
terraform init
```

### 3. Plan Deployment

```bash
terraform plan
```

Review the resources that will be created:
- VPC with public/private subnets
- RDS PostgreSQL database
- ElastiCache Redis cluster
- ECS cluster and service
- Application Load Balancer
- CloudWatch log groups
- IAM roles and policies

### 4. Deploy

```bash
terraform apply
```

Type `yes` to confirm. Deployment takes ~10 minutes.

The new ECR repository is empty, so the services have no image to run yet. ECS stops starting tasks for the web service after a few failures, until step 5 updates it.

### 5. Start the App

1. [Build and push the image](#1-build-and-push-image) from the project root.
2. [Run the migrations](#database-migrations).
3. [Update the service](#2-update-ecs-service).

Your app is then available at the ALB DNS name (`terraform -chdir=deploy/ecs/terraform output alb_dns_name`, from the project root).

## Architecture

```
Internet
    ↓
Application Load Balancer (ALB)
    ↓
ECS Service (Fargate)
    ├── Task 1 (Private Subnet AZ-A)
    ├── Task 2 (Private Subnet AZ-B)
    └── Task 3 (Auto-scaled)
         ↓
    RDS PostgreSQL (Multi-AZ)
    ElastiCache Redis
    S3 (Media/Static files)
```

## Project Structure

Generated when `aws-ecs-fargate` is in `deployment_targets`:

```
deploy/ecs/
├── deploy.sh                    # One-command deployment script
├── README.md
└── terraform/
    ├── main.tf                  # Main configuration & providers
    ├── variables.tf             # Input variables
    ├── outputs.tf               # Output values
    ├── network.tf               # VPC, subnets, NAT gateways
    ├── ecs.tf                   # ECS cluster, services, auto-scaling
    ├── alb.tf                   # Application Load Balancer
    ├── database.tf              # RDS PostgreSQL / Aurora Serverless
    ├── storage.tf               # S3 buckets and ElastiCache Redis
    ├── security.tf              # Security groups, secrets, Route53
    ├── ecr.tf                   # Container registry
    ├── monitoring.tf            # CloudWatch alarms and dashboard
    └── terraform.tfvars.example # Example variables file
```

## Terraform Configuration

The configuration is a set of flat `.tf` files (no modules):

### network.tf

- VPC with CIDR block
- Public subnets (ALB)
- Private subnets (ECS tasks, RDS)
- Internet Gateway
- NAT Gateways
- Route tables

### database.tf

- RDS PostgreSQL or Aurora Serverless v2 (`use_aurora_serverless`)
- Automated backups (`db_backup_retention_period`, default 7 days)
- Encryption at rest
- Security group (private subnets only)

### ecs.tf

- ECS cluster
- Task definitions (web, and Celery when enabled)
- Services with desired count
- Auto-scaling policies (CPU, memory, request count)
- CloudWatch logs

### alb.tf

- Application Load Balancer
- Target group (ECS tasks)
- Health checks (`/health/alive/`)
- HTTPS listener when a custom domain is configured
- HTTP → HTTPS redirect

## Environment Variables

Sensitive values are set in `terraform.tfvars` and stored in AWS Secrets Manager (`security.tf`). Every task definition injects `django_secret_key` (as `DJANGO_SECRET_KEY`) and the database URL (as `DATABASE_URL`), plus, when set, `sentry_dsn` (as `SENTRY_DSN`), `stripe_secret_key` (as `STRIPE_TEST_SECRET_KEY`, or `STRIPE_LIVE_SECRET_KEY` when `stripe_live_mode = true`) and, with basic Stripe, `stripe_webhook_secret` (as `STRIPE_WEBHOOK_SECRET`). Non-sensitive settings are passed as plain environment variables: `allowed_hosts` as `DJANGO_ALLOWED_HOSTS`, `django_debug` as `DEBUG`, `stripe_live_mode` as `STRIPE_LIVE_MODE`, `stripe_publishable_key` as the matching `STRIPE_*_PUBLIC_KEY`, and `environment` as `SENTRY_ENVIRONMENT`. When Redis is enabled (the Redis cache, or Celery, which uses it as its broker), every task also gets `REDIS_URL` and, with Celery, `CELERY_BROKER_URL`. These names match what `config/settings` reads.

## Deploying Updates

### 1. Build and Push Image

```bash
# Login to ECR
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin \
  123456789.dkr.ecr.us-east-1.amazonaws.com

# Build image for x86-64, which the tasks run on
docker build --platform linux/amd64 -t your-project:latest .

# Tag for ECR
docker tag your-project:latest \
  123456789.dkr.ecr.us-east-1.amazonaws.com/your-project-production:latest

# Push
docker push 123456789.dkr.ecr.us-east-1.amazonaws.com/your-project-production:latest
```

### 2. Update ECS Service

```bash
# Start new tasks, which pull the new image and get the newest settings from Terraform.
# With Celery, repeat this with your-project-production-celery-worker and then with
# your-project-production-celery-beat, as both the service and the task definition.
aws ecs update-service \
  --cluster your-project-production-cluster \
  --service your-project-production-app \
  --task-definition your-project-production-app \
  --force-new-deployment
```

## Auto-Scaling

Configure in `terraform.tfvars`:

```hcl
# Auto-scaling configuration
desired_count = 2
min_capacity  = 2
max_capacity  = 10
```

`ecs.tf` sets up target-tracking policies on CPU utilization (70%), memory utilization (80%), and ALB request count per target. Adjust the target values in `ecs.tf` if needed.

## Database Migrations

Run migrations before deploying new tasks. The generated `deploy/ecs/README.md` has the commands under "Manual Execution". They look up the subnets and the security group, run the `your-project-production-migrate` task, wait for it and print its exit code, which must be 0.

## Background Workers (Celery)

A Celery worker service is already defined in `ecs.tf`. Enable it via tfvars:

```hcl
enable_celery       = true
celery_worker_count = 2
```

This creates a separate Fargate service running `celery -A config worker` using the same container image and secrets as the web service.

## Monitoring

### CloudWatch Logs

View logs:

```bash
# All tasks share one log group. Streams are prefixed per task:
# app, celery-worker, celery-beat, migrate
aws logs tail /ecs/your-project-production --follow

# Filter to just the celery worker streams
aws logs tail /ecs/your-project-production --log-stream-name-prefix celery-worker --follow
```

### CloudWatch Metrics

Monitor in AWS Console:
- ECS → Clusters → your-project → Metrics
- Key metrics: CPU, Memory, Request count

### Alarms

Terraform creates alarms for:
- High CPU utilization (> 80%)
- High memory utilization (> 80%)
- ECS service unhealthy tasks
- RDS high connections

## Custom Domain

HTTPS is only available with a custom domain. Without one, the app is served over plain HTTP on the ALB's DNS name: Terraform adds that host to `DJANGO_ALLOWED_HOSTS` and turns off Django's HTTPS redirect. Production session and CSRF cookies are HTTPS-only, so sign-in needs the custom domain. Set it in `terraform.tfvars` (`<environment>.tfvars` with `deploy.sh`), and replace the lines that are already there:

```hcl
domain_name     = "yourdomain.com"
allowed_hosts   = "yourdomain.com,www.yourdomain.com"
create_dns_zone = true   # Let Terraform manage a Route53 hosted zone
```

```bash
terraform apply
```

Terraform requests an ACM certificate, validates it through the new Route53 zone and points DNS at the ALB. It waits until the certificate is issued, and that needs the zone's nameservers at your domain registrar. Look them up in another terminal while it waits, with the zone ID that Terraform prints for `aws_route53_zone.main`:

```bash
aws route53 get-hosted-zone --id <zone-id> --query DelegationSet.NameServers --output text
```

Before you change the nameservers, copy the domain's other records, such as MX, into the new zone, or they stop working. If Terraform times out before the certificate is issued, run it again. Then [update the service](#2-update-ecs-service), because Terraform leaves running services on their old settings.

If your DNS lives elsewhere, set `create_dns_zone = false`. The first `terraform apply` then stops with an error at the HTTPS listener, because the ALB takes only an issued certificate. Add the validation records from the ACM console at your DNS provider, wait until the certificate is issued, and run `terraform apply` again. Then update the service and point your domain at the ALB:

```
CNAME yourdomain.com your-alb-123.us-east-1.elb.amazonaws.com
```

## Disaster Recovery

### Database Backups

RDS automatic backups:
- Retention: 7 days (configurable)
- Automated snapshots daily
- Point-in-time recovery available

Manual snapshot (with `use_aurora_serverless = true`, snapshot the cluster with `aws rds create-db-cluster-snapshot --db-cluster-identifier your-project-production-aurora --db-cluster-snapshot-identifier <name>` instead):

```bash
aws rds create-db-snapshot \
  --db-instance-identifier your-project-production-postgres \
  --db-snapshot-identifier manual-backup-$(date +%Y%m%d)
```

### Restore from Backup

```bash
aws rds restore-db-instance-from-db-snapshot \
  --db-instance-identifier your-project-db-restored \
  --db-snapshot-identifier manual-backup-20250109
```

Update Terraform to point to restored database.

## Cost Optimization

### Estimated Monthly Costs

**Minimal setup** (1 task, db.t4g.micro, 1GB traffic):
- ECS Fargate: ~$15
- RDS db.t4g.micro: ~$15
- ALB: ~$20
- NAT Gateway: ~$35
- ElastiCache (cache.t4g.micro): ~$12
- **Total**: ~$97/month

### Optimization Tips

1. **Use Spot instances** for non-production
2. **Scheduled scaling** - Scale down at night
3. **Use S3 for static files** - Cheaper than EFS
4. **Single NAT Gateway** for non-prod (not HA)
5. **RDS reserved instances** - Up to 60% savings
6. **CloudFront CDN** - Reduce ALB data transfer costs

## Troubleshooting

### Task Keeps Restarting

```bash
# Check task stopped reason
aws ecs describe-tasks \
  --cluster your-project-production-cluster \
  --tasks <task-id>

# Check logs
aws logs tail /ecs/your-project-production --since 1h
```

Common causes:
- Health check failing (`/health/alive/` endpoint)
- Database connection issues
- Missing environment variables
- Out of memory (increase `container_memory`)

### Database Connection Timeout

```bash
# Check security group rules
aws ec2 describe-security-groups \
  --group-ids sg-abc123

# Verify RDS is in same VPC. With Aurora, which deploy.sh uses for production,
# the instance is your-project-production-aurora-1
aws rds describe-db-instances \
  --db-instance-identifier your-project-production-postgres
```

### High Costs

```bash
# Analyze costs
aws ce get-cost-and-usage \
  --time-period Start=2025-01-01,End=2025-01-31 \
  --granularity MONTHLY \
  --metrics BlendedCost \
  --group-by Type=DIMENSION,Key=SERVICE
```

Check:
- NAT Gateway data transfer
- ALB idle time
- Underutilized RDS instances

## Production Checklist

- [ ] Enable RDS Multi-AZ
- [ ] Configure automated backups
- [ ] Set up CloudWatch alarms
- [ ] Enable ECS Container Insights
- [ ] Configure WAF rules on ALB
- [ ] Set up VPC Flow Logs
- [ ] Enable AWS Config for compliance
- [ ] Use Secrets Manager for sensitive data
- [ ] Configure auto-scaling policies
- [ ] Set up CI/CD pipeline (GitHub Actions/GitLab CI)
- [ ] Document runbooks for common issues
- [ ] Test disaster recovery procedures

## Best Practices

1. **Use Terraform workspaces** for multiple environments
2. **Store state in S3** with DynamoDB locking
3. **Tag all resources** for cost tracking
4. **Use IAM roles** (not access keys) for ECS tasks
5. **Enable encryption** for RDS, S3, secrets
6. **Implement blue/green deployments** for zero downtime
7. **Use VPC endpoints** to reduce NAT costs
8. **Regular security audits** with AWS Trusted Advisor

## Further Reading

- [AWS ECS Documentation](https://docs.aws.amazon.com/ecs/)
- [Terraform AWS Provider](https://registry.terraform.io/providers/hashicorp/aws)
- [AWS Well-Architected Framework](https://aws.amazon.com/architecture/well-architected/)
- [ECS Best Practices](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ecs-best-practices.html)

## Support

- **AWS Support**: Available in AWS Console
- **Terraform Community**: [discuss.hashicorp.com](https://discuss.hashicorp.com/)
- **Stack Overflow**: [aws-ecs](https://stackoverflow.com/questions/tagged/amazon-ecs)
