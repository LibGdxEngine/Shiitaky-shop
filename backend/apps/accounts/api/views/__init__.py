from .auth import (
    LoginView,
    LogoutView,
    PasswordForgotView,
    PasswordResetVerifyView,
    PasswordResetConfirmView,
    PasswordResetResendView,
    PasswordChangeView,
)
from .verification import (
    EmailVerifyRequestView,
    EmailVerifyConfirmView,
)
from .profile import (
    UserProfileView,
    EmailChangeView,
)
from .social import (
    SocialAuthView,
    SocialProvidersView,
    SocialLinkRequestView,
    SocialLinkConfirmView,
)

__all__ = [
    "LoginView",
    "LogoutView",
    "PasswordForgotView",
    "PasswordResetVerifyView",
    "PasswordResetConfirmView",
    "PasswordChangeView",
    "UserProfileView",
    "EmailChangeView",
    "SocialAuthView",
    "SocialProvidersView",
    "SocialLinkRequestView",
    "SocialLinkConfirmView",
    "PasswordResetResendView",
    "EmailVerifyRequestView",
    "EmailVerifyConfirmView",
]
