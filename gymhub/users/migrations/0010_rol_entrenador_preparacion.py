from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('users', '0009_configuracionsistema_alter_user_options')]

    operations = [
        migrations.RemoveConstraint(model_name='user', name='user_role_admin_or_member'),
        migrations.AlterField(
            model_name='user', name='role',
            field=models.CharField(
                choices=[('admin', 'Administrador'), ('member', 'Cliente'), ('trainer', 'Entrenador')],
                default='member', max_length=10,
            ),
        ),
        migrations.AddConstraint(
            model_name='user',
            constraint=models.CheckConstraint(
                condition=models.Q(role__in=('admin', 'member', 'trainer')),
                name='user_role_valido',
            ),
        ),
    ]
