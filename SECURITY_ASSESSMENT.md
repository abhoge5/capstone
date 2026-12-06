# NetPulse Security Assessment

## Baseline And Current Controls

- Confirmed baseline issue, addressed: NetPulse data endpoints had no authentication or authorization. JWT validation now requires a valid HS256 signature, subject, issued-at time and expiry; active users and their current roles are loaded from SQLite on each request.
- Authorization: authenticated admins can read and write; authenticated viewers can read but receive 403 for device registration or status changes. Missing, invalid, expired or inactive-user tokens receive 401. Health, login and local docs are public.
- Passwords use Argon2 hashing; signing a JWT provides integrity, not password storage or encryption. Unknown-user logins perform a dummy hash verification and return the same generic 401 as incorrect credentials.
- Already protected: device type/status and IPv4 inputs use Pydantic validation; SQLAlchemy uses parameterized SQL; React renders ordinary text without unsafe HTML.
- Secrets: a random local JWT secret is created by the setup script when absent, `.env` is ignored, and demo passwords are supplied locally. The frontend keeps tokens in memory only. Existing users are never overwritten by the demo seed.
- Error handling and logging: login validation errors do not echo request inputs; Uvicorn access logging is retained and login bodies are not logged. The existing app had no X-Request-ID middleware to preserve. Production log configuration still requires review.
- Browser security: `nosniff`, frame denial, and strict-origin-when-cross-origin headers are sent; CORS allows only the configured localhost/127.0.0.1 Vite origins, methods and headers. React escapes ordinary text; a production CSP requires separate review.
- Verified in isolated SQLite and browser checks: valid and invalid login, safe profiles, admin/viewer roles, 401/403 responses, expired and tampered tokens, disabled/deleted users, viewer controls, admin writes, seed repeatability, logout and refresh.
- Local HTTP is not suitable for production; HTTPS, deployment secret management, MFA, password reset, token revocation and production rate limiting require separate work.