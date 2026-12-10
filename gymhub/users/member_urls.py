"""
URLs de miembros y administración (prefix /api/)
Se incluyen desde gymhub/urls.py como: path('api/', include('users.member_urls'))
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .demo_views import CorreoPruebaDemoView, DemoView
from .views import (
    AdminUserListView,
    BuscarClientesRecepcionView,
    ClientesAsignadosEntrenadorView,
    EntrenadoresAsignacionView,
    MemberViewSet,
    PerfilGimnasioView,
    AdministradorListView,
    AdminOverviewView,
)

router = DefaultRouter()
router.register(r'members', MemberViewSet, basename='member')

urlpatterns = [
    path('entrenador/clientes/', ClientesAsignadosEntrenadorView.as_view(), name='clientes-asignados-entrenador'),
    path('admin/entrenadores-asignacion/', EntrenadoresAsignacionView.as_view(), name='entrenadores-asignacion'),
    path('recepcion/clientes/', BuscarClientesRecepcionView.as_view(), name='buscar-clientes-recepcion'),
    path('admin/demo/', DemoView.as_view(), name='admin-demo'),
    path('admin/demo/correo-prueba/', CorreoPruebaDemoView.as_view(), name='admin-demo-correo'),
    path('', include(router.urls)),
    path('admin/gym-overview/', AdminOverviewView.as_view(), name='admin-overview'),
    path('admin/gym-profile/', PerfilGimnasioView.as_view(), name='admin-gym-profile'),
    path('administrators/', AdministradorListView.as_view(), name='administrator-list'),
    path('admin/users/', AdminUserListView.as_view(), name='admin-user-list'),
]
