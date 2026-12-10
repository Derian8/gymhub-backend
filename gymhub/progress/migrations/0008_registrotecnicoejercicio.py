import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('progress', '0007_ejecucion_guiada'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='RegistroTecnicoEjercicio',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('fecha_registro', models.DateTimeField(auto_now_add=True)),
                ('series', models.PositiveSmallIntegerField(blank=True, null=True, validators=[django.core.validators.MinValueValidator(1), django.core.validators.MaxValueValidator(100)])),
                ('repeticiones', models.PositiveSmallIntegerField(blank=True, null=True, validators=[django.core.validators.MinValueValidator(1), django.core.validators.MaxValueValidator(1000)])),
                ('carga', models.FloatField(blank=True, null=True, validators=[django.core.validators.MinValueValidator(0)])),
                ('unidad_carga', models.CharField(blank=True, choices=[('kg', 'kg'), ('lb', 'lb')], max_length=2)),
                ('esfuerzo', models.PositiveSmallIntegerField(blank=True, null=True, validators=[django.core.validators.MinValueValidator(1), django.core.validators.MaxValueValidator(10)])),
                ('notas', models.TextField(blank=True, max_length=2000)),
                ('entrenador', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='observaciones_tecnicas', to=settings.AUTH_USER_MODEL)),
                ('registro_ejercicio', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='observaciones_tecnicas', to='progress.exerciselog')),
            ],
            options={'db_table': 'registros_tecnicos_ejercicio', 'ordering': ['-fecha_registro', '-id']},
        ),
    ]
