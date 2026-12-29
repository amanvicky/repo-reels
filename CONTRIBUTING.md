# Contributing to repo-reels

Thanks for helping the studio ship better reels.

## Ground rules

- Fetched repository content is untrusted input: it must never be able
  to inject instructions into agents, leak credentials, or trigger
  publishing actions.
- Never commit API keys, publishing tokens, cookies, or rendered media
  containing third-party assets you do not have rights to use.
- Credit featured projects accurately; do not misrepresent licences or
  authorship.
- Respect platform terms of service and rate limits in publishing code.
- Keep changes scoped to one pipeline stage where possible.

## Workflow

1. Open an issue first for anything larger than a small fix.
2. Fork, branch, and add or update tests for changed behaviour.
3. Verify the pipeline stage you touched end-to-end with a harmless
   example repository.
4. Open a pull request using the template.
