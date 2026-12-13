from django.urls import path
from apps.accounts.api.views.auth import SessionTokenRefreshView
from apps.accounts.api.views import (
    LoginView,
    LogoutView,
    PasswordForgotView,
    PasswordResetVerifyView,
    PasswordResetConfirmView,
    PasswordChangeView,
    UserProfileView,
    EmailChangeView,
    SocialAuthView,
    SocialProvidersView,
    SocialLinkRequestView,
    SocialLinkConfirmView,
    PasswordResetResendView,
    EmailVerifyRequestView,
    EmailVerifyConfirmView,
)

app_name = "auth"

urlpatterns = [
    # Login
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("token/refresh/", SessionTokenRefreshView.as_view(), name="token_refresh"),

    # Social Sign-In
    path("social/providers/", SocialProvidersView.as_view(), name="social_providers"),
    # Before <provider>/ so "link" is never read as a provider name.
    path("social/link/request/", SocialLinkRequestView.as_view(), name="social_link_request"),
    path("social/link/confirm/", SocialLinkConfirmView.as_view(), name="social_link_confirm"),
    path("social/<str:provider>/", SocialAuthView.as_view(), name="social_auth"),

    # Password Recovery & Change
    path("password/forgot/", PasswordForgotView.as_view(), name="password_forgot"),
    path("password/reset/verify/", PasswordResetVerifyView.as_view(), name="password_reset_verify"),
    path("password/reset/resend/", PasswordResetResendView.as_view(), name="password_reset_resend"),
    path("password/reset/", PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("password/change/", PasswordChangeView.as_view(), name="password_change"),

    # Email Updates
    path("email/change/", EmailChangeView.as_view(), name="email_change"),
    path("email/verify/request/", EmailVerifyRequestView.as_view(), name="email_verify_request"),
    path("email/verify/confirm/", EmailVerifyConfirmView.as_view(), name="email_verify_confirm"),

    # Profile
    path("me/", UserProfileView.as_view(), name="me"),
]
