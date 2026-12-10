from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('billing', '0014_solicitud_anulacion_cobro'),
        ('users', '0010_rol_entrenador_preparacion'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='membersubscription',
            name='cobro_mensual_dia_10',
            field=models.BooleanField(default=False),
        ),
        migrations.AddConstraint(
            model_name='membersubscription',
            constraint=models.CheckConstraint(
                condition=models.Q(cobro_mensual_dia_10=False) | models.Q(recurrence_type='monthly'),
                name='cobro_dia_10_requiere_mensual',
            ),
        ),
    ]
