from .auth import (
    SignupView,
    LoginView,
    LogoutView,
    PasswordForgotView,
    PasswordResetVerifyView,
    PasswordResetConfirmView,
    PasswordResetResendView,
    PasswordChangeView,
)
from .verification import (
    VerificationConfirmView,
    VerificationResendView,
    EmailVerifyRequestView,
    EmailVerifyConfirmView,
)
from .profile import (
    UserProfileView,
    PhoneChangeInitiateView,
    PhoneChangeConfirmView,
    EmailChangeView,
)
from .social import (
    SocialAuthView,
    SocialProvidersView,
    SocialLinkRequestView,
    SocialLinkConfirmView,
)

__all__ = [
    "SignupView",
    "LoginView",
    "LogoutView",
    "PasswordForgotView",
    "PasswordResetVerifyView",
    "PasswordResetConfirmView",
    "PasswordChangeView",
    "VerificationConfirmView",
    "VerificationResendView",
    "UserProfileView",
    "PhoneChangeInitiateView",
    "PhoneChangeConfirmView",
    "EmailChangeView",
    "SocialAuthView",
    "SocialProvidersView",
    "SocialLinkRequestView",
    "SocialLinkConfirmView",
    "PasswordResetResendView",
    "EmailVerifyRequestView",
    "EmailVerifyConfirmView",
]
