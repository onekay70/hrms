from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import Role, RolePermission, UserRole

admin.site.register(Role, ModelAdmin)
admin.site.register(RolePermission, ModelAdmin)
admin.site.register(UserRole, ModelAdmin)
