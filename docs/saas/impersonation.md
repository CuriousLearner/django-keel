# 👤 User Impersonation

Allow superusers to impersonate users for debugging, support, and testing purposes.

## Overview

User impersonation enables your support team to:

- **Debug user issues** - See exactly what users see
- **Provide support** - Help users with complex workflows
- **Test permissions** - Verify access controls work correctly
- **Reproduce bugs** - Experience issues from user's perspective
- **Maintain audit trail** - All impersonation is logged

Django Keel provides secure impersonation with a user admin action, middleware, and safety controls.

## How It Works

1. **Superuser initiates** - Only a superuser can start impersonation, from the user admin
2. **Session storage** - User ID stored in session
3. **Request swapping** - `request.user` becomes impersonated user
4. **Original preserved** - `request.real_user` remains the superuser
5. **Automatic logging** - All actions logged for security audit
6. **Easy exit** - Stop impersonation anytime

## Setup

### 1. Enable Middleware

Ensure `ImpersonationMiddleware` is in your settings:

```python
# config/settings/base.py
MIDDLEWARE = [
    # ...
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.users.impersonation.ImpersonationMiddleware",  # Add after auth
    # ...
]
```

**Important:** Place after `AuthenticationMiddleware`.

### 2. Add Context Processor

Enable template context for impersonation status:

```python
# config/settings/base.py
TEMPLATES = [
    {
        "OPTIONS": {
            "context_processors": [
                # ...
                "apps.users.impersonation.impersonation_context",
            ],
        },
    },
]
```

### 3. Register the Admin Action and URLs

The "Impersonate selected user" action is registered on `UserAdmin` in `apps/users/admin.py`:

```python
from .impersonation import impersonate_user_admin_action


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    actions = [impersonate_user_admin_action]
    ...
```

The stop view is included with `apps/users/urls.py`:

```python
# apps/users/urls.py
from django.urls import path
from .impersonation import StopImpersonateView

urlpatterns = [
    path("stop-impersonate/", StopImpersonateView.as_view(), name="stop_impersonate"),
]
```

## Usage

### Start Impersonation

In the Django admin, open the user list, select exactly one user, run "Impersonate selected user", and you land on the home page as that user.

Admin actions are CSRF-protected POST requests, so a link or an image tag on another page cannot start impersonation. The action is also where the permission rules are enforced: start impersonation through it rather than writing `impersonate_id` to the session yourself.

### Stop Impersonation

#### Via URL

```python
# Stop and return to the admin
/users/stop-impersonate/
```

The view always redirects to the admin index; it does not accept a `next` URL.

#### Programmatically

```python
def stop_impersonating(request):
    if "impersonate_id" in request.session:
        del request.session["impersonate_id"]
    return redirect("admin:index")
```

## Permission Checks

### Who Can Impersonate

- **Superusers can** impersonate anyone else, including staff and other superusers
- **Staff and regular users cannot** impersonate anyone
- **Nobody can** impersonate themselves

Impersonating a user grants everything that user can do, including their admin permissions. A superuser already holds every permission, so limiting impersonation to superusers means it never grants extra access. `impersonate_user_admin_action` in `apps/users/impersonation.py` enforces these rules, and `ImpersonationMiddleware` re-checks on every request that the impersonator is still a superuser, so demoting or deactivating them ends the impersonation.

## Template Integration

### Display Impersonation Banner

Show a banner when staff is impersonating:

```django
{% if is_impersonating %}
<div class="impersonation-banner">
  <span class="warning-icon">⚠️</span>
  You are impersonating <strong>{{ user.email }}</strong>
  as <strong>{{ real_user.email }}</strong>

  <a href="{% url 'users:stop_impersonate' %}" class="btn btn-warning">
    Stop Impersonating
  </a>
</div>
{% endif %}
```

### Conditional Features

Show different UI when impersonating:

```django
{% if is_impersonating %}
  <div class="alert alert-info">
    <p>Viewing as {{ user.email }}</p>
    <p>Actual user: {{ real_user.email }}</p>
  </div>
{% endif %}
```

### Hide Sensitive Actions

```django
{% if not is_impersonating %}
  <a href="{% url 'billing:cancel_subscription' %}">Cancel Subscription</a>
{% else %}
  <span class="text-muted">
    (Action disabled during impersonation)
  </span>
{% endif %}
```

## Preventing Actions While Impersonating

Check `request.is_impersonating` in views that must not run on a user's behalf, such as account deletion or payment changes:

```python
def sensitive_action(request):
    if request.is_impersonating:
        messages.error(request, "Cannot perform this action while impersonating.")
        return redirect("dashboard")

    # Proceed with sensitive action
    ...
```

## Accessing Real User

When impersonating, you have access to both users:

```python
def my_view(request):
    if request.is_impersonating:
        # request.user = The impersonated user
        # request.real_user = The superuser

        print(f"Viewing as: {request.user.email}")
        print(f"Actually: {request.real_user.email}")
    else:
        # request.user = The authenticated user
        # request.is_impersonating = False
        pass
```

**Use cases:**

- **Audit logging:** Record who performed action while impersonating
- **Permission checks:** Use `real_user` for staff-only operations
- **Analytics:** Track impersonation sessions

## Logging and Audit Trail

All impersonation is automatically logged:

### Start Impersonation

```python
# Logged at WARNING level
logger.warning(
    f"IMPERSONATION: {request.user.email} (ID: {request.user.pk}) "
    f"started impersonating {user.email} (ID: {user.pk}) via admin action"
)
```

### During Impersonation

```python
# Logged at INFO level for each request
logger.info(f"User {request.real_user.email} is impersonating {request.user.email}")
```

### Stop Impersonation

```python
# Logged at INFO level
logger.info(
    f"IMPERSONATION ENDED: {request.real_user.email} "
    f"stopped impersonating {impersonated_user.email}"
)
```

### Viewing Logs

```bash
# Filter for impersonation events
grep "IMPERSONATION" logs/django.log

# Example output:
# 2025-01-09 10:30:15 WARNING IMPERSONATION: admin@example.com (ID: 1) started impersonating user@example.com (ID: 42) via admin action
# 2025-01-09 10:45:22 INFO IMPERSONATION ENDED: admin@example.com stopped impersonating user@example.com
```

## Testing

### Unit Tests

The generated `tests/users/test_impersonation.py` covers the admin action's rules, including that staff are refused and that a GET or a POST without a CSRF token cannot start impersonation. To start impersonation in your own tests, post the admin action:

```python
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

User = get_user_model()


def impersonate(client, user):
    """Run the "Impersonate selected user" admin action on `user`."""
    return client.post(
        reverse("admin:users_user_changelist"),
        {"action": "impersonate_user_admin_action", "_selected_action": [user.id]},
    )


@pytest.mark.django_db
def test_superuser_can_impersonate_user(client):
    """Test a superuser can impersonate a user."""
    superuser = User.objects.create_superuser(email="admin@example.com", password="testpass")
    user = User.objects.create_user(email="user@example.com", password="testpass")

    client.force_login(superuser)
    impersonate(client, user)

    assert client.session.get("impersonate_id") == user.id
```

### Integration Tests

Test with middleware:

```python
@pytest.mark.django_db
def test_middleware_swaps_user(rf, superuser, regular_user):
    """Test middleware swaps request.user during impersonation."""
    from apps.users.impersonation import ImpersonationMiddleware

    def get_response(request):
        return None

    middleware = ImpersonationMiddleware(get_response)

    request = rf.get("/")
    request.user = superuser
    request.session = {"impersonate_id": regular_user.id}

    middleware(request)

    assert request.user == regular_user
    assert request.real_user == superuser
    assert request.is_impersonating is True
```

## Security Best Practices

1. **Restrict to superusers** - Keep the list of superusers short
2. **Log everything** - Maintain audit trail of all impersonation
3. **Block sensitive actions** - Prevent deletion, payments while impersonating
4. **Time limits** - Consider expiring impersonation sessions
5. **Visual indicators** - Always show banner when impersonating
6. **Review logs regularly** - Monitor for abuse
7. **Don't store credentials** - Never ask staff for user passwords
8. **Document procedures** - Train support team on proper usage

## Troubleshooting

### Impersonation Not Working

**Symptoms:** Session not storing user ID, always redirected

**Solutions:**

1. Check middleware is installed:
   ```python
   # config/settings/base.py
   MIDDLEWARE = [
       # ...
       "apps.users.impersonation.ImpersonationMiddleware",
   ]
   ```

2. Ensure sessions are enabled:
   ```python
   MIDDLEWARE = [
       "django.contrib.sessions.middleware.SessionMiddleware",  # Required
       # ...
   ]
   ```

3. Check that you are a superuser:
   ```python
   user.is_superuser  # Must be True
   ```

### Impersonation Doesn't Stop

**Symptoms:** Session persists after clicking "Stop"

**Solutions:**

1. Clear session manually:
   ```python
   # In Django shell
   from django.contrib.sessions.models import Session

   Session.objects.all().delete()
   ```

2. Check for middleware conflicts
3. Verify `StopImpersonateView` is being called

### "Only superusers can impersonate users."

**Expected behavior:** Staff cannot impersonate anyone, so they cannot take over another account's permissions.

**Solution:** Log in as a superuser to impersonate.

### Template Context Not Available

**Symptoms:** `is_impersonating` undefined in templates

**Solution:** Add context processor:

```python
# config/settings/base.py
TEMPLATES = [
    {
        "OPTIONS": {
            "context_processors": [
                # ...
                "apps.users.impersonation.impersonation_context",
            ],
        },
    },
]
```

## Alternative Implementations

### Django Hijack

For more features, consider [django-hijack](https://github.com/django-hijack/django-hijack):

```bash
pip install django-hijack
```

**Features:**
- Admin integration
- Release notifications
- History tracking
- Toolbar integration

**Trade-off:** More dependencies, heavier implementation.

## API Reference

### Middleware

**`ImpersonationMiddleware`**

- Swaps `request.user` with impersonated user
- Sets `request.real_user` to the original superuser
- Sets `request.is_impersonating = True/False`

### Views

**`StopImpersonateView()`**
- Stop impersonating and restore original user
- Redirects to the admin index

### Context Processor

**`impersonation_context(request)`**
- Returns `{'is_impersonating': bool, 'real_user': User|None}`

### Admin Action

**`impersonate_user_admin_action`**
- "Impersonate selected user" on the user list, registered on `UserAdmin`
- Superusers only; select exactly one user other than yourself
- Redirects to the home page as the impersonated user

## Further Reading

- [Django Sessions](https://docs.djangoproject.com/en/stable/topics/http/sessions/)
- [Django Middleware](https://docs.djangoproject.com/en/stable/topics/http/middleware/)
- [django-hijack](https://github.com/django-hijack/django-hijack) - Alternative package

## Related Documentation

- [Teams](teams.md) - Impersonate team members for support
- [Feature Gating](feature-gating.md) - Test subscription access as users
- [Feature Flags](feature-flags.md) - Test feature rollouts as different users
