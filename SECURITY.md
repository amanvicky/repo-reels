# Security Policy

repo-reels is an autonomous multi-agent studio that researches trending
GitHub repositories and produces daily short-form videos. It handles
publishing credentials and third-party content, so security reports are
taken seriously.

## Reporting a vulnerability

Report vulnerabilities privately using GitHub's private vulnerability
reporting for this repository (Security tab -> Report a vulnerability).
Do not open a public issue for a suspected vulnerability, and never
attach API keys, publishing tokens, cookies, or account credentials to
any report.

Useful reports include the version or commit, which pipeline stage is
affected (research, script, capture, render, QA, publish), and the
boundary you expected to hold - for example, that repository content
fetched from GitHub is treated as untrusted data and cannot steer the
agents into leaking credentials or publishing arbitrary content.

## Supported versions

Security fixes are applied to the latest code on the default branch.

## Content and platform responsibility

Featured repositories remain the work of their authors: videos must
credit sources and must not misrepresent a project's licence, authorship,
or capabilities. Publishing automation must respect each platform's
terms of service and rate limits.
