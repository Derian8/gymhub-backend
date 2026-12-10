from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [
        ('attendance', '0007_credencial_acceso_qr'),
        ('billing', '0010_void_cancelled_subscription_charges'),
    ]
    operations = [
        migrations.CreateModel(
            name='PermisoEntrenamientoPago',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('fecha', models.DateField(default=django.utils.timezone.localdate)),
                ('cliente', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='users.memberprofile')),
                ('pago', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, to='billing.paymentrecord')),
            ],
            options={'db_table': 'permisos_entrenamiento_pago'},
        ),
    ]
