# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in Civic Mirror, please report it responsibly.

**Email:** dogg724@gmail.com

**What to include:**
- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Suggested fix (if you have one)

**Response timeline:**
- Acknowledgment within 48 hours
- Assessment and fix timeline within 1 week
- Public disclosure after the fix is deployed

## Scope

This policy covers the Civic Mirror web application code in this repository and the live deployment at civic-mirror.com.

## Current Security Measures

- Content Security Policy (CSP) headers with strict directives
- All database queries use parameterized SQL (no raw string interpolation)
- Rate limiting on login (10/min), email (20/hr), and API endpoints
- File uploads validated by magic bytes, UUID filenames, 10MB cap
- HSTS, secure cookies, Permissions-Policy headers
- All secrets stored in environment variables
- No CSRF exemptions

## Out of Scope

- Social engineering attacks
- Denial of service attacks
- Issues in third-party dependencies (report those to the dependency maintainer)
