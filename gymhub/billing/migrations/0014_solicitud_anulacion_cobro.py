from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('billing', '0013_correo_pendiente'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name='SolicitudAnulacionCobro',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('motivo', models.CharField(max_length=500)),
                ('estado', models.CharField(choices=[('pendiente', 'Pendiente'), ('aprobada', 'Aprobada'), ('rechazada', 'Rechazada')], default='pendiente', max_length=16)),
                ('creado_en', models.DateTimeField(auto_now_add=True)),
                ('resuelto_en', models.DateTimeField(blank=True, null=True)),
                ('motivo_resolucion', models.CharField(blank=True, max_length=500)),
                ('cobro', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='solicitudes_anulacion', to='billing.paymentrecord')),
                ('solicitante', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='solicitudes_anulacion', to=settings.AUTH_USER_MODEL)),
                ('resuelto_por', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='solicitudes_anulacion_resueltas', to=settings.AUTH_USER_MODEL)),
            ],
            options={'db_table': 'solicitudes_anulacion_cobro', 'constraints': [models.UniqueConstraint(condition=models.Q(('estado', 'pendiente')), fields=('cobro',), name='solicitud_anulacion_pendiente_unica')]},
        ),
    ]
