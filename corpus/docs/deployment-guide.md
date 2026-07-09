# Deployment Guide

This guide describes how the sample platform is packaged and deployed. It
covers local development, container builds, and the target cloud
environment.

## Local development

Run `pip install -e ".[dev]"` inside a virtual environment, then start the
API with `uvicorn app.main:app --reload`. No external services are required
for local development: the default answer generator is fully offline and
the optional Redis cache falls back to an in-memory implementation when no
`REDIS_URL` is configured.

## Container build

The `Dockerfile` uses a multi-stage build: a `builder` stage installs
dependencies into a virtual environment, and a slim `runtime` stage copies
only that virtual environment and the application code, then drops
privileges to a non-root `appuser` before starting `uvicorn`. This keeps
the final image small and avoids running the service as root.

## Cloud deployment

The target environment is Azure Container Apps, provisioned via the
Terraform configuration in `infra/terraform/`. Container images are pushed
to an Azure Container Registry instance that the Container App is granted
pull access to. Scaling is handled by Container Apps' built-in HTTP-based
autoscaling rather than a custom autoscaler.

## Configuration

All runtime configuration is supplied through environment variables and
read once at startup via a Pydantic settings object. The most important
variables are `ANSWER_GENERATOR` (`extractive` by default, `azure_openai`
to enable the LLM-backed generator), `AZURE_OPENAI_ENDPOINT`,
`AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT`, and `REDIS_URL`.

## Rollback

Because Container Apps keeps previous revisions available, a bad deploy is
rolled back by shifting 100% of traffic back to the last known-good
revision rather than rebuilding and redeploying an old image from scratch.
