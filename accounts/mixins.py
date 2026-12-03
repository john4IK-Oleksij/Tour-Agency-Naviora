"""RBAC access control mixins for Naviora Travel views."""

import logging
from typing import Any

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponseBase

from accounts.models import User

security_logger = logging.getLogger("django.security")


class RoleRequiredMixin(LoginRequiredMixin):
    """Restrict access to users with one of the allowed RBAC roles."""

    allowed_roles: tuple[str, ...] = ()

    def dispatch(
        self,
        request: HttpRequest,
        *args: Any,
        **kwargs: Any,
    ) -> HttpResponseBase:
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        user = request.user
        if isinstance(user, User) and (
            user.is_superuser or user.role in self.allowed_roles
        ):
            return super().dispatch(request, *args, **kwargs)

        security_logger.warning(
            "RBAC denied: user=%s role=%s path=%s",
            user.pk,
            getattr(user, "role", "unknown"),
            request.path,
        )
        raise PermissionDenied("Недостатньо прав доступу для цієї дії.")


class ManagerOrAdminRequiredMixin(RoleRequiredMixin):
    """Allow only Travel Managers and Admins."""

    allowed_roles = (User.Role.MANAGER, User.Role.ADMIN)


class GuideRequiredMixin(RoleRequiredMixin):
    """Allow only active Tour Guides (plus Admins)."""

    allowed_roles = (User.Role.GUIDE, User.Role.ADMIN)
