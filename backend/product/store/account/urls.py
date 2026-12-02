from django.urls import path

from product.store.account import views

# Included by product.store.urls under account/, so the names live in the "store" namespace.
urlpatterns = [
    path('register/', views.RegisterView.as_view(), name='account_register'),
    path('login/', views.LoginView.as_view(), name='account_login'),
    path('profile/', views.ProfileView.as_view(), name='account_profile'),
    path('orders/', views.AccountOrderListView.as_view(), name='account_orders'),
    path('orders/<str:reference>/', views.AccountOrderDetailView.as_view(), name='account_order_detail'),
    path('wishlist/', views.WishlistView.as_view(), name='account_wishlist'),
    path('wishlist/merge/', views.WishlistMergeView.as_view(), name='account_wishlist_merge'),
    path('wishlist/<uuid:product_id>/', views.WishlistItemView.as_view(), name='account_wishlist_item'),
]
