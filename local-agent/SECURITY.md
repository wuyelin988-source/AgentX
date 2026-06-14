# Security Policy for Agent X

## Supported Versions

| Version | Supported          |
|---------|--------------------|
| 0.2.x   | :white_check_mark: |

## Reporting a Vulnerability

Security issues should be reported to the project maintainers directly. Do NOT file a public issue.

### For maintainers:

**Key security design decisions in Agent X:**

1. **Code Sandbox** (`backend/services/sandbox.py`)
   - 3-layer defense: AST static analysis → runtime injection → subprocess isolation
   - Process-level resource limits: max 300s timeout, 512MB memory, 500K output chars
   - Dangerous modules (subprocess, ctypes, socket, etc.) blocked at import level
   - System directories (C:\Windows, /etc, /bin, /usr) protected from writes

2. **API Key Storage** (`electron/ipc/keys.ts`)
   - Windows DPAPI (`safeStorage.encryptString`) for encryption at rest
   - Keys never stored in plain text in the main database

3. **CORS & Network** (`backend/main.py`)
   - CORS restricted to localhost only (127.0.0.1, localhost)
   - Rate limiting via slowapi on chat and execution endpoints
   - Security headers: X-Content-Type-Options, X-Frame-Options, XSS-Protection, Referrer-Policy

4. **Electron Hardening** (`electron/main.ts`)
   - Context isolation enabled
   - Preload script with minimal IPC surface
   - File paths validated against workspace directory
   - External URLs restricted to http/https/mailto
   - System directory access blocked (C:\Windows, C:\Program Files, etc.)

5. **License Validation**
   - HMAC-SHA256 based machine-bound licensing
   - Secret read from environment variable or file (not hardcoded)
   - Empty secret in production causes validation to fail closed

## Reminders

- Keep `safeStorage`-encrypted secrets — never store API keys in plain text
- Review sandbox module whitelist before adding new imports
- All user-provided code execution passes through the sandbox
- Keep `DANGEROUS_MODULES` and `BLOCKED_DIRS` up-to-date
- Trust boundaries: Electron main process → Python backend → LLM API
