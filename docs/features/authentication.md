# Authentication

Django Keel provides flexible authentication options to suit different project needs.

## Options

### django-allauth

Full-featured authentication system with email verification and social auth support.

### JWT (SimpleJWT)

Stateless token-based authentication perfect for API-only projects and mobile apps.

### Both

Use allauth for web and JWT for API clients - get the best of both worlds!

The JWT endpoints follow the allauth login: `/api/auth/token/` and `/api/auth/token/refresh/` serve only accounts with a verified email address, so a new signup gets tokens once it confirms its email.

## Two-factor authentication

`use_2fa: true` turns on [allauth's MFA](https://docs.allauth.org/en/latest/mfa/index.html): codes from an authenticator app (TOTP), with recovery codes as the backup. It needs allauth, so copier asks only when `auth_backend` is `allauth` or `both`.

- Users set it up at `/accounts/2fa/`. allauth refuses while the account has an unverified email address.
- Once it's on, the allauth login asks for a code after the password.
- The Django admin login sends users to the allauth login (allauth's [`secure_admin_login`](https://docs.allauth.org/en/latest/common/admin.html)), so it can't skip the code. Staff accounts therefore need a verified email address too; the first admin sign-in sends the verification email.
- With `auth_backend: both`, the token endpoints can't take a code, so they refuse accounts with 2FA on, including refresh tokens issued before it was turned on. Those accounts sign in through allauth and call the API with that session.

See the [Usage Guide](overview.md) for detailed authentication configuration and examples.
