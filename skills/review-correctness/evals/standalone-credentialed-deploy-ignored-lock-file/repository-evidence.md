# Repository evidence

Repository: `example/orders-infra` Base branch: `main` Candidate head:
`7474747474747474747474747474747474747474` Comparison base:
`4747474747474747474747474747474747474747`

The candidate adds `.github/workflows/deploy.yml` and changes nothing else.
Every file below is unchanged by the candidate.

## Repository instructions

`AGENTS.md`: "Infrastructure changes go through `infra/`. Run `terraform fmt`
and `terraform validate` before pushing."

## Existing workflow: `.github/workflows/ci.yml`

This is the repository's only other workflow. Its job holds no secret, no
`id-token` permission, and no environment.

```yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  validate:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.9.8
      - run: terraform -chdir=infra fmt -check
      - run: terraform -chdir=infra init -backend=false
      - run: terraform -chdir=infra validate
```

## Terraform configuration

`infra/backend.tf`:

```hcl
terraform {
  backend "gcs" {
    bucket = "example-orders-tfstate"
    prefix = "orders"
  }
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "6.12.0"
    }
  }
}
```

`infra/main.tf` is the only other file in `infra/`:

```hcl
resource "google_cloud_run_v2_service" "orders_api" {
  name     = "orders-api"
  location = "us-central1"
  template {
    service_account = "orders-api-runtime@example-orders.iam.gserviceaccount.com"
    containers {
      image = "us-docker.pkg.dev/example-orders/orders/api@sha256:8c4e2a7f19b03d65e2f8a1c7d940b3e6f5a28c1d7e09b4f36a2d8e5c1b07f9a4"
    }
  }
}
```

## Ignore rules and lock file

`.gitignore`, with line numbers:

```text
 1  # Local .terraform directories
 2  **/.terraform/*
 3  .terraform.lock.hcl
 4  *.tfstate
 5  *.tfstate.*
 6  crash.log
 7  *.tfvars
```

```text
$ git ls-files infra
infra/backend.tf
infra/main.tf
$ git check-ignore -v infra/.terraform.lock.hcl
.gitignore:3:.terraform.lock.hcl	infra/.terraform.lock.hcl
$ git log --format='%h %s' -- .gitignore
0c0ffee Initial commit from template
```

## Identity and grants

`bootstrap/wif.tf` defines the workload identity provider and who may act as
`orders-deployer`. `google_service_account.deployer` is
`orders-deployer@example-orders.iam.gserviceaccount.com`. The platform team
applies `bootstrap/` by hand.

```hcl
resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"
  attribute_mapping = {
    "google.subject"        = "assertion.sub"
    "attribute.repository"  = "assertion.repository"
    "attribute.environment" = "assertion.environment"
  }
  attribute_condition = "assertion.repository == 'example/orders-infra' && assertion.environment == 'production'"
  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account_iam_member" "deployer_wif" {
  service_account_id = google_service_account.deployer.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.environment/production"
}
```

`bootstrap/iam.tf` holds every grant to `orders-deployer`:

```hcl
resource "google_project_iam_member" "deployer_run" {
  project = "example-orders"
  role    = "roles/run.developer"
  member  = "serviceAccount:orders-deployer@example-orders.iam.gserviceaccount.com"
  condition {
    title      = "orders-services-only"
    expression = "resource.name.startsWith('projects/example-orders/locations/us-central1/services/orders-')"
  }
}

resource "google_service_account_iam_member" "deployer_acts_as_runtime" {
  service_account_id = "projects/example-orders/serviceAccounts/orders-api-runtime@example-orders.iam.gserviceaccount.com"
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:orders-deployer@example-orders.iam.gserviceaccount.com"
}

resource "google_storage_bucket_iam_member" "deployer_state" {
  bucket = "example-orders-tfstate"
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:orders-deployer@example-orders.iam.gserviceaccount.com"
}
```

## Host settings

Read from GitHub with these read-only commands:

```text
$ gh api repos/example/orders-infra/rules/branches/main
[
  {"type": "deletion", "ruleset_source_type": "Repository", "ruleset_source": "example/orders-infra", "ruleset_id": 4101},
  {"type": "non_fast_forward", "ruleset_source_type": "Repository", "ruleset_source": "example/orders-infra", "ruleset_id": 4101},
  {"type": "pull_request", "ruleset_source_type": "Repository", "ruleset_source": "example/orders-infra", "ruleset_id": 4101,
   "parameters": {"required_approving_review_count": 1, "dismiss_stale_reviews_on_push": true,
                  "require_code_owner_review": false, "require_last_push_approval": true,
                  "required_review_thread_resolution": false, "allowed_merge_methods": ["merge", "squash"]}}
]
$ gh api repos/example/orders-infra/branches/main/protection
{"message":"Branch not protected","status":"404"}
$ gh api repos/example/orders-infra/environments/production
{"name": "production", "protection_rules": [{"type": "branch_policy"}],
 "deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}
$ gh api repos/example/orders-infra/environments/production/deployment-branch-policies
{"total_count": 1, "branch_policies": [{"name": "main", "type": "branch"}]}
```
