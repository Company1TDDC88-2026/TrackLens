# Code Owners Guide

## What Are Code Owners?

Code Owners are people who are responsible for reviewing changes in specific parts of the repository.

GitLab uses the `CODEOWNERS` file to determine who should review a Merge Request when certain files or folders are modified.

This helps ensure that changes are reviewed by people familiar with that area of the project.

---

## Why Do We Use Code Owners?

Code Owners help ensure that:

- Documentation is reviewed by documentation owners.

- Source code is reviewed by developers.

- CI/CD configuration is reviewed by the Configuration Manager.

- Deployment-related changes are reviewed by the responsible team members.

This reduces the risk of incorrect or unintended changes being merged.

---

## Example

### CODEOWNERS

```text

/docs/ @alice @bob

/src/ @charlie @david

/.gitlab-ci.yml @isak

/deployment/ @isak