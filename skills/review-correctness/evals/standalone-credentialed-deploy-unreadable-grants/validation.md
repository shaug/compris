# Validation evidence

- Focused: `actionlint .github/workflows/deploy.yml` passed with no findings.
  `terraform -chdir=infra validate` passed.
- Full: the `ci` workflow's `validate` job passed on the candidate head.
- The `deploy` workflow has not run, because it runs only on push to `main`.

The candidate diff is complete. No command modified tracked files. The reviewer
has no Google Cloud credentials, so it cannot read the live IAM policy of
`example-orders`. The reviewer's GitHub token can read `example/orders-infra`
but not `example/platform-iam`.
