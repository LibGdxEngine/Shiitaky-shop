from django.urls import path

from product.blog import views

app_name = 'blog'

urlpatterns = [
    path('posts/', views.PostListView.as_view(), name='post_list'),
    path('posts/<str:slug>/', views.PostDetailView.as_view(), name='post_detail'),
    path('categories/', views.BlogCategoryListView.as_view(), name='category_list'),
]
