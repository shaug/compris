# review-correctness evaluations

Each `standalone-*/` directory holds raw forward-evaluation inputs. Every
expected outcome lives outside its input directory, under
`expected/<name>.result.json`, so a forward-testing reviewer pointed at an input
directory cannot read the answer key.

- `standalone-ticket-regression/`: a preserved-behavior regression (duplicate
  webhook delivery reapplying an event).
- `standalone-sibling-call-site-traversal/`: #53's consumer/impact-traversal
  pass, modeled on a changed shared helper whose default tightens while an
  existing sibling call site keeps an explicit permissive override that the diff
  never touches.
- `standalone-verification-sufficiency-gap/`: ordinary correctness review's
  test-sufficiency judgment (the mandated verification-sufficiency pass this
  case originally modeled was removed by #93 for lack of demonstrated value; the
  underlying defect pattern -- a release guard whose only claimed test exercises
  an already-safe branch instead of the actual owner-absent triggering condition
  the change addresses -- remains a genuine correctness catch expected from the
  ordinary review dimensions in `references/correctness-rubric.md`, without a
  separate mandated pass or required evidence field).

The six `standalone-credentialed-deploy-*/` cases come from #287. Each adds the
same GitHub Actions deploy job, which holds `id-token: write` and applies
Terraform on every push to `main`, and changes one fact around it. They exercise
the rubric's "Credentialed paths" section, which applies only to paths that run
with a credential.

- `standalone-credentialed-deploy-unapproved-push/`: `main` requires no
  approval, so anyone with push access can start the deploy.
- `standalone-credentialed-deploy-approved-push/`: `main` requires an approval
  of the latest push and the environment allows only `main`, so nothing gates.
- `standalone-credentialed-deploy-tag-named-action/`: the deploy job names its
  actions by tag, like an existing CI job that holds no credential. Only the
  deploy job gets a finding.
- `standalone-credentialed-deploy-ignored-lock-file/`: an unchanged `.gitignore`
  line excludes the Terraform lock file.
- `standalone-credentialed-deploy-broad-grant/`: the deploy identity holds
  `roles/owner` on the project while the job deploys only `orders-` resources;
  the finding is `defer`.
- `standalone-credentialed-deploy-unreadable-grants/`: the identity's grants
  live in a repository the reviewer cannot read; the result is `clean` and names
  that source in `validation_limitations`.
