# envaudit Skill

Environment variable validator and manager for AI agents.

## Quick Reference

| Command | Purpose |
|---------|---------|
| `envaudit validate FILE` | Check .env file syntax |
| `envaudit required VAR1 VAR2` | Verify required vars are set |
| `envaudit compare TEMPLATE ACTUAL` | Find missing/extra vars |
| `envaudit export FILE` | Generate shell export statements |
| `envaudit show FILE` | Display .env contents (masked) |
| `envaudit get KEY` | Get single variable value |
| `envaudit dump` | Dump all environment variables |
| `envaudit audit FILE` | Security audit of .env file |

## Common Patterns

### Check project environment is ready
```bash
# Validate .env syntax
envaudit validate .env --json

# Check all required vars are set
envaudit required DATABASE_URL API_KEY JWT_SECRET --json
```

### Compare against template
```bash
# Find what's missing from .env.example
envaudit compare .env.example .env --json
```

### Load environment
```bash
# Generate and eval exports
eval "$(envaudit export .env)"
```

### Security audit
```bash
# Check for empty values, placeholders, exposed secrets
envaudit audit .env --json
```

### Get specific value
```bash
# Get var with fallback
envaudit get DATABASE_URL --default "postgres://localhost:5432/db"
```

## JSON Output

All commands support `--json` for structured output:

```bash
envaudit validate .env --json
```

```json
{
  "file": ".env",
  "valid": true,
  "variables": 12,
  "errors": []
}
```

```bash
envaudit required DATABASE_URL API_KEY --json
```

```json
{
  "required": ["DATABASE_URL", "API_KEY"],
  "found": ["DATABASE_URL"],
  "missing": ["API_KEY"],
  "success": false
}
```

```bash
envaudit compare .env.example .env --json
```

```json
{
  "template": ".env.example",
  "actual": ".env",
  "missing": ["NEW_VAR"],
  "extra": ["DEBUG"],
  "common": 10,
  "success": false
}
```

## Exit Codes

- `0` - Success / validation passed
- `1` - Failure / validation failed / variable not found

## Notes

- Secrets are auto-masked based on key patterns (password, token, key, secret, etc.)
- Use `--no-mask` to show full values when needed
- Empty values and placeholder patterns trigger audit warnings
- Supports bash, fish, and PowerShell export formats
