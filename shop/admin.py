from django.contrib import admin
from .models import Category, Product, ProductColor, Service, Cart, CartItem, Order, OrderItem


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'order']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ['name', 'price', 'icon', 'is_active', 'order']
    prepopulated_fields = {'slug': ('name',)}


class ProductColorInline(admin.TabularInline):
    model = ProductColor
    extra = 1


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'price', 'is_available', 'is_hit', 'is_new']
    list_filter = ['category', 'is_available', 'is_hit', 'is_new']
    prepopulated_fields = {'slug': ('name',)}
    filter_horizontal = ['available_services']
    inlines = [ProductColorInline]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'full_name', 'phone', 'total_price', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    inlines = [OrderItemInline]
