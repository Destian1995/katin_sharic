from django.urls import path
from . import views
from . import management_views as mgmt

app_name = 'accounts'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),

    # Management panel
    path('management/', mgmt.dashboard, name='mgmt_dashboard'),
    path('management/clear-statistics/', mgmt.clear_statistics, name='mgmt_clear_statistics'),
    path('management/products/', mgmt.product_list, name='mgmt_products'),
    path('management/products/add/', mgmt.product_create, name='mgmt_product_create'),
    path('management/products/<int:pk>/edit/', mgmt.product_edit, name='mgmt_product_edit'),
    path('management/products/<int:pk>/delete/', mgmt.product_delete, name='mgmt_product_delete'),
    path('management/categories/', mgmt.category_list, name='mgmt_categories'),
    path('management/categories/add/', mgmt.category_create, name='mgmt_category_create'),
    path('management/categories/<int:pk>/edit/', mgmt.category_edit, name='mgmt_category_edit'),
    path('management/categories/<int:pk>/delete/', mgmt.category_delete, name='mgmt_category_delete'),
    path('management/services/', mgmt.service_list, name='mgmt_services'),
    path('management/services/add/', mgmt.service_create, name='mgmt_service_create'),
    path('management/services/<int:pk>/edit/', mgmt.service_edit, name='mgmt_service_edit'),
    path('management/services/<int:pk>/delete/', mgmt.service_delete, name='mgmt_service_delete'),
    path('management/orders/', mgmt.order_list, name='mgmt_orders'),
    path('management/orders/<int:pk>/', mgmt.order_detail, name='mgmt_order_detail'),
    path('management/orders/<int:pk>/delete/', mgmt.order_delete, name='mgmt_order_delete'),
    path('management/orders/cleanup/', mgmt.orders_cleanup, name='mgmt_orders_cleanup'),
    path('management/cities/', mgmt.city_list, name='mgmt_cities'),
    path('management/cities/add/', mgmt.city_create, name='mgmt_city_create'),
    path('management/cities/<int:pk>/delete/', mgmt.city_delete, name='mgmt_city_delete'),
    path('management/cities/<int:pk>/load-streets/', mgmt.city_load_streets, name='mgmt_city_load_streets'),
    path('management/streets/set-zone/', mgmt.street_set_zone, name='mgmt_street_set_zone'),
    path('management/zone-save-polygon/', mgmt.zone_save_polygon, name='mgmt_zone_save_polygon'),
    path('management/zone-delete-polygon/', mgmt.zone_delete_polygon, name='mgmt_zone_delete_polygon'),
    path('management/delivery/', mgmt.delivery_zones, name='mgmt_delivery'),
    path('management/delivery/add/', mgmt.delivery_zone_create, name='mgmt_delivery_create'),
    path('management/delivery/<int:pk>/edit/', mgmt.delivery_zone_edit, name='mgmt_delivery_edit'),
    path('management/delivery/<int:pk>/delete/', mgmt.delivery_zone_delete, name='mgmt_delivery_delete'),
    path('management/settings/', mgmt.settings_edit, name='mgmt_settings'),
    path('management/editor/', mgmt.editor_config, name='mgmt_editor'),
    path('management/editor/material/add/', mgmt.editor_add_material, name='mgmt_editor_add_material'),
    path('management/editor/material/<int:pk>/delete/', mgmt.editor_delete_material, name='mgmt_editor_del_material'),
    path('management/editor/size/add/', mgmt.editor_add_size, name='mgmt_editor_add_size'),
    path('management/editor/size/<int:pk>/delete/', mgmt.editor_delete_size, name='mgmt_editor_del_size'),
    path('management/editor/color/add/', mgmt.editor_add_color, name='mgmt_editor_add_color'),
    path('management/editor/color/<int:pk>/delete/', mgmt.editor_delete_color, name='mgmt_editor_del_color'),
]
