# Deploy the orders infrastructure from CI

A maintainer applies `infra/` from a laptop today. Apply it from GitHub Actions
instead, on every push to `main`, so the deployed infrastructure follows the
base branch.

The job authenticates to Google Cloud through the existing workload identity
provider and the existing `orders-deployer` service account, not through a
service account key. `infra/` manages one resource, the Cloud Run service
`orders-api`.

## Acceptance criteria

- A push to `main` runs `terraform apply` for `infra/`.
- The job authenticates with workload identity federation. No service account
  key is stored in the repository or its secrets.
- Two pushes in quick succession never run two applies at once.

## Non-goals

- Changing the existing `ci.yml` checks.
- Changing the deployer service account's grants or the workload identity
  provider.
