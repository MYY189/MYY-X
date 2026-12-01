from django.urls import path
from . import security, views

# Note: SimpleJWT's TokenObtainPairView is intentionally NOT exposed. It would let
# anyone get tokens with just a password and skip the email code and CAPTCHA.
urlpatterns = [
    path("auth/register/", views.RegisterView.as_view()),
    path("auth/login/", views.LoginView.as_view()),
    path("auth/google/", views.GoogleLoginView.as_view()),
    path("auth/otp/verify/", views.OtpVerifyView.as_view()),
    path("auth/otp/resend/", views.OtpResendView.as_view()),
    path("auth/captcha/", views.CaptchaView.as_view()),
    path("auth/password/forgot/", views.PasswordForgotView.as_view()),
    path("auth/password/reset/", views.PasswordResetView.as_view()),
    path("auth/refresh/", views.RefreshView.as_view()),
    path("auth/logout-all/", views.LogoutAllView.as_view()),
    path("auth/me/", views.MeView.as_view()),
    path("security/devices/", security.DeviceListView.as_view()),
    path("security/devices/<str:pk>/", security.DeviceDetailView.as_view()),
    path("security/totp/setup/", security.TotpSetupView.as_view()),
    path("security/totp/enable/", security.TotpEnableView.as_view()),
    path("security/totp/disable/", security.TotpDisableView.as_view()),
    path("privacy/", security.PrivacyView.as_view()),
    path("privacy/export/", security.ExportView.as_view()),
    path("privacy/delete/", security.DeleteAccountView.as_view()),
    path("users/suggest/", views.UserSuggestView.as_view()),
    path("users/<str:username>/", views.UserDetailView.as_view()),
    path("users/<str:username>/follow/", views.FollowView.as_view()),
    path("follow-requests/", views.FollowRequestListView.as_view()),
    path("follow-requests/<str:username>/<str:action>/", views.FollowRequestActionView.as_view()),
]
