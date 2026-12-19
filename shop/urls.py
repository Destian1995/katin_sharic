from django.urls import path
from . import views

app_name = 'shop'

urlpatterns = [
    path('', views.home, name='home'),
    path('catalog/', views.catalog, name='catalog'),
    path('product/<slug:slug>/', views.product_detail, name='product_detail'),
    path('cart/', views.cart_view, name='cart'),
    path('cart/add/', views.cart_add, name='cart_add'),
    path('cart/update/', views.cart_update, name='cart_update'),
    path('cart/remove/', views.cart_remove, name='cart_remove'),
    path('cart/add-service/', views.cart_add_service, name='cart_add_service'),
    path('cart/remove-service/', views.cart_remove_service, name='cart_remove_service'),
    path('checkout/', views.checkout, name='checkout'),
    path('payment/<int:order_id>/', views.payment, name='payment'),
    path('payment/<int:order_id>/process/', views.payment_process, name='payment_process'),
    path('order/<int:order_id>/success/', views.order_success, name='order_success'),
    path('api/delivery-zones/', views.api_delivery_zones, name='api_delivery_zones'),
    path('api/detect-zone/', views.api_detect_zone, name='api_detect_zone'),
    path('api/cities/', views.api_cities, name='api_cities'),
    path('api/streets/', views.api_streets, name='api_streets'),
    path('api/zone-map-data/', views.api_zone_map_data, name='api_zone_map_data'),
    path('composer/', views.composer, name='composer'),
    path('composer/save-sketch/', views.save_sketch, name='save_sketch'),
    path('composer/sketches/', views.get_sketches, name='get_sketches'),
    path('composer/select-sketch/', views.select_sketch, name='select_sketch'),
    path('composer/delete-sketch/', views.delete_sketch, name='delete_sketch'),
]
