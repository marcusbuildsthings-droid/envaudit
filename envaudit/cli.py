"""envaudit CLI - Environment variable validator and manager."""
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import click

# Common secret patterns to mask
SECRET_PATTERNS = [
    r'key', r'secret', r'token', r'password', r'passwd', r'pwd',
    r'api_key', r'apikey', r'auth', r'credential', r'private',
]


def parse_env_file(path: Path) -> Tuple[Dict[str, str], List[str]]:
    """Parse a .env file, returning (vars, errors)."""
    vars_dict = {}
    errors = []
    
    if not path.exists():
        return {}, [f"File not found: {path}"]
    
    with open(path, 'r') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            
            # Skip empty lines and comments
            if not line or line.startswith('#'):
                continue
            
            # Check for valid format
            if '=' not in line:
                errors.append(f"Line {line_num}: Missing '=' in '{line[:50]}...'")
                continue
            
            # Parse key=value
            key, _, value = line.partition('=')
            key = key.strip()
            value = value.strip()
            
            # Remove quotes if present
            if (value.startswith('"') and value.endswith('"')) or \
               (value.startswith("'") and value.endswith("'")):
                value = value[1:-1]
            
            # Validate key format
            if not re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', key):
                errors.append(f"Line {line_num}: Invalid variable name '{key}'")
                continue
            
            vars_dict[key] = value
    
    return vars_dict, errors


def is_secret_key(key: str) -> bool:
    """Check if a key name looks like it contains a secret."""
    key_lower = key.lower()
    return any(pattern in key_lower for pattern in SECRET_PATTERNS)


def mask_value(value: str, show_chars: int = 4) -> str:
    """Mask a value, showing only first N characters."""
    if len(value) <= show_chars:
        return '*' * len(value)
    return value[:show_chars] + '*' * (len(value) - show_chars)


@click.group()
@click.version_option()
def cli():
    """Environment variable validator and manager.
    
    Check, validate, compare, and manage environment variables.
    """
    pass


@cli.command()
@click.argument('file', type=click.Path(exists=True), default='.env')
@click.option('--json', 'as_json', is_flag=True, help='Output as JSON')
def validate(file: str, as_json: bool):
    """Validate a .env file syntax.
    
    Checks for proper KEY=value format, valid variable names,
    and common issues.
    """
    path = Path(file)
    vars_dict, errors = parse_env_file(path)
    
    result = {
        'file': str(path),
        'valid': len(errors) == 0,
        'variables': len(vars_dict),
        'errors': errors,
    }
    
    if as_json:
        click.echo(json.dumps(result, indent=2))
    else:
        if errors:
            click.secho(f"✗ {path} has {len(errors)} error(s):", fg='red')
            for error in errors:
                click.echo(f"  • {error}")
            sys.exit(1)
        else:
            click.secho(f"✓ {path} is valid ({len(vars_dict)} variables)", fg='green')


@cli.command()
@click.argument('vars', nargs=-1, required=True)
@click.option('--json', 'as_json', is_flag=True, help='Output as JSON')
@click.option('--file', '-f', type=click.Path(), help='Also check in .env file')
def required(vars: tuple, as_json: bool, file: Optional[str]):
    """Check that required environment variables are set.
    
    Checks current environment (and optionally a .env file).
    
    Example: envaudit required DATABASE_URL API_KEY
    """
    # Get vars from file if specified
    file_vars = {}
    if file:
        file_vars, _ = parse_env_file(Path(file))
    
    missing = []
    found = []
    
    for var in vars:
        # Check environment first, then file
        if var in os.environ or var in file_vars:
            found.append(var)
        else:
            missing.append(var)
    
    result = {
        'required': list(vars),
        'found': found,
        'missing': missing,
        'success': len(missing) == 0,
    }
    
    if as_json:
        click.echo(json.dumps(result, indent=2))
    else:
        if missing:
            click.secho(f"✗ Missing {len(missing)} required variable(s):", fg='red')
            for var in missing:
                click.echo(f"  • {var}")
            sys.exit(1)
        else:
            click.secho(f"✓ All {len(found)} required variables are set", fg='green')


@cli.command()
@click.argument('template', type=click.Path(exists=True))
@click.argument('actual', type=click.Path(exists=True), default='.env')
@click.option('--json', 'as_json', is_flag=True, help='Output as JSON')
def compare(template: str, actual: str, as_json: bool):
    """Compare .env file against a template.
    
    Find missing and extra variables compared to a template
    (like .env.example).
    
    Example: envaudit compare .env.example .env
    """
    template_vars, _ = parse_env_file(Path(template))
    actual_vars, _ = parse_env_file(Path(actual))
    
    template_keys = set(template_vars.keys())
    actual_keys = set(actual_vars.keys())
    
    missing = sorted(template_keys - actual_keys)
    extra = sorted(actual_keys - template_keys)
    common = sorted(template_keys & actual_keys)
    
    result = {
        'template': template,
        'actual': actual,
        'missing': missing,
        'extra': extra,
        'common': len(common),
        'success': len(missing) == 0,
    }
    
    if as_json:
        click.echo(json.dumps(result, indent=2))
    else:
        if missing:
            click.secho(f"✗ Missing {len(missing)} variable(s) from {template}:", fg='red')
            for var in missing:
                click.echo(f"  • {var}")
        
        if extra:
            click.secho(f"⚠ {len(extra)} extra variable(s) not in {template}:", fg='yellow')
            for var in extra:
                click.echo(f"  • {var}")
        
        if not missing and not extra:
            click.secho(f"✓ {actual} matches {template} ({len(common)} variables)", fg='green')
        elif not missing:
            click.secho(f"✓ All required variables present ({len(common)} common)", fg='green')
        else:
            sys.exit(1)


@cli.command('export')
@click.argument('file', type=click.Path(exists=True), default='.env')
@click.option('--shell', type=click.Choice(['bash', 'fish', 'powershell']), 
              default='bash', help='Shell format')
def export_cmd(file: str, shell: str):
    """Generate export statements from a .env file.
    
    Output can be eval'd to set environment variables.
    
    Example: eval "$(envaudit export .env)"
    """
    vars_dict, errors = parse_env_file(Path(file))
    
    if errors:
        click.secho(f"Warning: {len(errors)} parse error(s)", fg='yellow', err=True)
    
    for key, value in vars_dict.items():
        # Escape single quotes in value
        escaped = value.replace("'", "'\\''")
        
        if shell == 'bash':
            click.echo(f"export {key}='{escaped}'")
        elif shell == 'fish':
            click.echo(f"set -x {key} '{escaped}'")
        elif shell == 'powershell':
            ps_escaped = value.replace("'", "''")
            click.echo(f"$env:{key} = '{ps_escaped}'")


@cli.command()
@click.option('--json', 'as_json', is_flag=True, help='Output as JSON')
@click.option('--filter', '-f', 'pattern', help='Filter by pattern (regex)')
@click.option('--mask/--no-mask', default=True, help='Mask secret values')
def dump(as_json: bool, pattern: Optional[str], mask: bool):
    """Dump all environment variables.
    
    By default, masks values that look like secrets.
    """
    env_vars = dict(os.environ)
    
    # Filter if pattern provided
    if pattern:
        regex = re.compile(pattern, re.IGNORECASE)
        env_vars = {k: v for k, v in env_vars.items() if regex.search(k)}
    
    # Sort by key
    sorted_vars = dict(sorted(env_vars.items()))
    
    if as_json:
        if mask:
            sorted_vars = {
                k: mask_value(v) if is_secret_key(k) else v 
                for k, v in sorted_vars.items()
            }
        click.echo(json.dumps(sorted_vars, indent=2))
    else:
        for key, value in sorted_vars.items():
            display_value = mask_value(value) if (mask and is_secret_key(key)) else value
            click.echo(f"{key}={display_value}")


@cli.command()
@click.argument('file', type=click.Path(exists=True), default='.env')
@click.option('--json', 'as_json', is_flag=True, help='Output as JSON')
@click.option('--mask/--no-mask', default=True, help='Mask secret values')
def show(file: str, as_json: bool, mask: bool):
    """Show contents of a .env file.
    
    By default, masks values that look like secrets.
    """
    vars_dict, errors = parse_env_file(Path(file))
    
    if errors and not as_json:
        click.secho(f"Warning: {len(errors)} parse error(s)", fg='yellow', err=True)
    
    if as_json:
        result = {
            'file': file,
            'variables': {},
            'errors': errors,
        }
        for key, value in sorted(vars_dict.items()):
            display_value = mask_value(value) if (mask and is_secret_key(key)) else value
            result['variables'][key] = display_value
        click.echo(json.dumps(result, indent=2))
    else:
        for key, value in sorted(vars_dict.items()):
            display_value = mask_value(value) if (mask and is_secret_key(key)) else value
            if is_secret_key(key) and mask:
                click.echo(f"{key}={click.style(display_value, dim=True)}")
            else:
                click.echo(f"{key}={display_value}")


@cli.command()
@click.argument('key')
@click.option('--file', '-f', type=click.Path(), help='Also check in .env file')
@click.option('--default', '-d', 'default_value', help='Default if not set')
def get(key: str, file: Optional[str], default_value: Optional[str]):
    """Get a single environment variable value.
    
    Checks environment first, then file if specified.
    """
    value = os.environ.get(key)
    
    # Check file if not in environment
    if value is None and file:
        file_vars, _ = parse_env_file(Path(file))
        value = file_vars.get(key)
    
    # Use default if still not found
    if value is None:
        if default_value is not None:
            value = default_value
        else:
            click.secho(f"Variable '{key}' not found", fg='red', err=True)
            sys.exit(1)
    
    click.echo(value)


@cli.command()
@click.argument('file', type=click.Path(exists=True), default='.env')
@click.option('--json', 'as_json', is_flag=True, help='Output as JSON')
def audit(file: str, as_json: bool):
    """Audit a .env file for security issues.
    
    Checks for common problems like empty values,
    default/example values, and unmasked secrets.
    """
    vars_dict, parse_errors = parse_env_file(Path(file))
    
    issues = []
    
    # Check for empty values
    empty = [k for k, v in vars_dict.items() if not v]
    if empty:
        issues.append({
            'severity': 'warning',
            'type': 'empty_value',
            'variables': empty,
            'message': f"{len(empty)} variable(s) have empty values"
        })
    
    # Check for placeholder/example values
    placeholder_patterns = [
        r'^(your|my|example|test|sample|changeme|xxx|placeholder)',
        r'^(todo|fixme|replace)',
        r'example\.com',
        r'<.*>',
        r'\.\.\.',
    ]
    
    placeholders = []
    for key, value in vars_dict.items():
        value_lower = value.lower()
        for pattern in placeholder_patterns:
            if re.search(pattern, value_lower, re.IGNORECASE):
                placeholders.append(key)
                break
    
    if placeholders:
        issues.append({
            'severity': 'warning',
            'type': 'placeholder_value',
            'variables': placeholders,
            'message': f"{len(placeholders)} variable(s) appear to have placeholder values"
        })
    
    # Check for secrets without masking
    potential_secrets = [k for k in vars_dict.keys() if is_secret_key(k)]
    if potential_secrets:
        issues.append({
            'severity': 'info',
            'type': 'sensitive_variables',
            'variables': potential_secrets,
            'message': f"{len(potential_secrets)} variable(s) appear to contain sensitive data"
        })
    
    result = {
        'file': file,
        'variables': len(vars_dict),
        'parse_errors': parse_errors,
        'issues': issues,
        'clean': len(issues) == 0 and len(parse_errors) == 0,
    }
    
    if as_json:
        click.echo(json.dumps(result, indent=2))
    else:
        click.echo(f"Auditing: {file} ({len(vars_dict)} variables)")
        click.echo()
        
        if parse_errors:
            click.secho("Parse Errors:", fg='red', bold=True)
            for error in parse_errors:
                click.echo(f"  • {error}")
            click.echo()
        
        if issues:
            for issue in issues:
                color = {'warning': 'yellow', 'info': 'blue', 'error': 'red'}.get(issue['severity'], 'white')
                click.secho(f"[{issue['severity'].upper()}] {issue['message']}", fg=color)
                for var in issue['variables'][:5]:  # Show first 5
                    click.echo(f"  • {var}")
                if len(issue['variables']) > 5:
                    click.echo(f"  ... and {len(issue['variables']) - 5} more")
                click.echo()
        
        if result['clean']:
            click.secho("✓ No issues found", fg='green')
        else:
            total = len(parse_errors) + len(issues)
            click.secho(f"Found {total} issue(s)", fg='yellow')


if __name__ == '__main__':
    cli()
