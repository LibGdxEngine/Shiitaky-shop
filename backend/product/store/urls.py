from django.urls import include, path

from product.store import views
from product.store.agent import CustomerLookupView

app_name = 'store'

# <slug:> is ASCII-only; product and category slugs are Arabic, so every slug route uses <str:>.
urlpatterns = [
    path('home/', views.HomeView.as_view(), name='home'),
    path('settings/', views.SettingsView.as_view(), name='settings'),
    path('countries/', views.CountriesView.as_view(), name='countries'),
    path('categories/', views.CategoryListView.as_view(), name='category_list'),
    path('categories/<str:slug>/', views.CategoryDetailView.as_view(), name='category_detail'),
    path('products/', views.ProductListView.as_view(), name='product_list'),
    path('products/search/', views.ProductSearchView.as_view(), name='product_search'),
    path('products/slugs/', views.ProductSlugsView.as_view(), name='product_slugs'),
    path('products/<str:slug>/', views.ProductDetailView.as_view(), name='product_detail'),
    path('products/<str:slug>/reviews/', views.ProductReviewsView.as_view(), name='product_reviews'),
    path('cart/quote/', views.CartQuoteView.as_view(), name='cart_quote'),
    path('orders/', views.OrderCreateView.as_view(), name='order_create'),
    path('account/', include('product.store.account.urls')),
    path('agent/customer-lookup/', CustomerLookupView.as_view(), name='agent_customer_lookup'),
]
