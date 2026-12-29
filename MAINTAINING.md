# Maintaining repo-reels

repo-reels is an autonomous AI studio that turns trending GitHub
repositories into daily faceless short-form videos: specialised agents
research, script, capture, render, QA, and publish. This document
describes how the project is maintained.

## Maintainer

- Primary maintainer: [@amanvicky](https://github.com/amanvicky)
- Security reports: private vulnerability reporting only - see
  [SECURITY.md](SECURITY.md).
- General help: see [SUPPORT.md](SUPPORT.md).

## Triage

Bugs and feature requests arrive through structured issue templates.
Triage is best-effort. Reports containing credentials will be edited or
closed for safety, and the credential should be rotated by its owner.

## Pull requests

- Untrusted-content boundaries are non-negotiable: fetched repository
  data cannot steer agents or reach credentials.
- Describe end-to-end verification of the affected pipeline stage.
- No keys, tokens, cookies, or unlicensed media in commits.

## Dependencies

Dependabot checks Python dependencies weekly. Patch and minor updates
are merged after review; majors are evaluated for render-pipeline and
publishing compatibility.

## Priorities

1. Credential safety and untrusted-input isolation.
2. Quality gate accuracy - nothing broken or misleading ships.
3. Source credit and licence accuracy for featured projects.
4. Pipeline reliability and cost control.
