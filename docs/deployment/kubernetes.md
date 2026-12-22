# Kubernetes Deployment

Deploy Django Keel projects to Kubernetes with Helm or Kustomize.

## Prerequisites

- Kubernetes cluster (1.28+)
- kubectl configured
- Helm 3+ (for Helm deployments)

## Helm Deployment

The generated chart lives at `deploy/k8s/helm/<project_slug>/` with the standard layout: `Chart.yaml`, `values.yaml`, and `templates/` (deployment, service, ingress, plus Celery worker/beat when Celery is enabled). A `pre-install,pre-upgrade` hook Job runs `migrate` before Helm creates or updates the pods, so `helm install` and `helm upgrade` fail if migrations fail.

### 1. Build and Push Image

```bash
docker build -t your-registry/your-project:v1.0.0 .
docker push your-registry/your-project:v1.0.0
```

### 2. Configure Values

```bash
cd deploy/k8s/helm/your_project
cp values.yaml values-prod.yaml
# Edit values-prod.yaml: image repository/tag, replica count,
# ingress host, resources, environment
```

### 3. Create the Secret and ConfigMap

Every pod, including the migrate hook, reads its environment from the `your-project-secrets` Secret and the `your-project-config` ConfigMap, and the chart creates neither. Run the two `kubectl create` commands under "Using Helm" in the generated `deploy/k8s/README.md`; they list the settings your project's options need.

### 4. Install Chart

```bash
helm install your-project deploy/k8s/helm/your_project -f values-prod.yaml
```

### 5. Upgrade

```bash
helm upgrade your-project deploy/k8s/helm/your_project -f values-prod.yaml
```

## Kustomize Deployment

Kustomize manifests live in `deploy/k8s/kustomize/` with a `base/` and two overlays: `overlays/dev` and `overlays/prod`. Migrations run in a `your-project-migrate` Job on each `kubectl apply -k`.

### 1. Create the App Secret

The manifests ship no Secrets. Create the one holding `DJANGO_SECRET_KEY` (plus any other secret your settings read) before the first deploy:

```bash
kubectl create secret generic your-project-secrets \
  --from-literal=DJANGO_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(50))')"
```

`DATABASE_URL` comes from the `your-project-pg-app` Secret that CloudNativePG generates for the database cluster.

### 2. Configure Overlays

```bash
cd deploy/k8s/kustomize/overlays/prod
# Edit kustomization.yaml and patches
```

### 3. Deploy

```bash
# Development
kubectl apply -k deploy/k8s/kustomize/overlays/dev

# Production
kubectl apply -k deploy/k8s/kustomize/overlays/prod
```

## PostgreSQL with CloudNativePG

The template ships a CloudNativePG cluster manifest at `deploy/k8s/operators/postgresql-cluster.yaml`. Install the operator first:

```bash
kubectl apply -f https://raw.githubusercontent.com/cloudnative-pg/cloudnative-pg/release-1.31/releases/cnpg-1.31.0.yaml
```

See `deploy/k8s/README.md` in your generated project for the full walkthrough, including local development with Minikube.

## Features

- **CloudNativePG** for PostgreSQL
- **Ingress** configured via chart values (host, TLS secret, annotations)
- **Celery worker and beat** deployments when Celery is enabled
- **ConfigMaps** and **Secrets** management
- **Health checks** (liveness, readiness)
- **Resource limits** and requests

## Monitoring

With `observability_level: full`, the template also generates a Prometheus ServiceMonitor and a Grafana dashboard under `deploy/k8s/monitoring/`. The ServiceMonitor scrapes the web Service with the bearer token in `METRICS_TOKEN`, so add that key to the app Secret (`your-project-secrets`); the app refuses `/metrics` without it.

For full monitoring setup, see the observability documentation.
