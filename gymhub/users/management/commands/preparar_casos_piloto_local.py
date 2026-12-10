"""Crea casos ficticios exclusivamente en la base aislada del piloto."""
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone

from billing.models import MemberSubscription, PaymentRecord, PaymentSchedule


class Command(BaseCommand):
    help = 'Prepara tres entrenadores y diez clientes ficticios en el piloto local aislado.'

    def handle(self, *args, **options):
        ruta = Path(settings.BASE_DIR) / '.piloto_privado' / 'piloto.sqlite3'
        if (settings.SETTINGS_MODULE != 'gymhub.settings_piloto_local'
                or connection.vendor != 'sqlite'
                or Path(connection.settings_dict['NAME']).resolve() != ruta.resolve()
                or settings.RESEND_HABILITADO):
            raise CommandError('Este comando solo funciona en el piloto local aislado.')
        usuarios = get_user_model()
        nombres = [f'piloto_ficticio_entrenador_{i:02}' for i in range(1, 4)] + [
            f'piloto_ficticio_cliente_{i:02}' for i in range(1, 11)
        ]
        correos = [f'{nombre}@example.invalid' for nombre in nombres]
        if usuarios.objects.filter(Q(username__in=nombres) | Q(email__in=correos)).exists():
            raise CommandError('Ya existen identificadores de muestra; no se modificaron datos.')
        hoy = timezone.localdate()
        with transaction.atomic():
            entrenadores = []
            for numero in range(1, 4):
                nombre = f'piloto_ficticio_entrenador_{numero:02}'
                usuario = usuarios.objects.create_user(
                    username=nombre, email=f'{nombre}@example.invalid',
                    first_name=f'Entrenador ficticio {numero}', role='trainer',
                )
                entrenadores.append(usuario)
            for numero in range(1, 11):
                nombre = f'piloto_ficticio_cliente_{numero:02}'
                usuario = usuarios.objects.create_user(
                    username=nombre, email=f'{nombre}@example.invalid',
                    first_name=f'Cliente ficticio {numero:02}', role='member',
                )
                perfil = usuario.memberprofile
                perfil.trainer_asignado = entrenadores[(numero - 1) % 3]
                perfil.save(update_fields=['trainer_asignado'])
                if numero == 10:
                    continue
                vigente = numero <= 4
                vencida = 5 <= numero <= 6
                inicio = hoy - timedelta(days=10 if vigente else 35 if vencida else 5)
                fin = hoy + timedelta(days=20) if vigente else hoy - timedelta(days=5) if vencida else None
                importe = 10000 + numero * 1000
                suscripcion = MemberSubscription.objects.create(
                    member=perfil, trainer=perfil.trainer_asignado,
                    membership_name='Muestra ficticia', agreed_price=importe,
                    start_date=inicio, next_billing_date=(fin + timedelta(days=1)) if fin else hoy,
                    current_period_start=inicio if fin else None, current_period_end=fin,
                    status='active' if vigente else 'expired' if vencida else 'pending',
                    auto_generate_next=False, grace_period_days=0,
                    commercial_notes='DATOS FICTICIOS — no representa una membresía real.',
                )
                cobro = PaymentSchedule.objects.create(
                    member=perfil, subscription=suscripcion, due_date=inicio,
                    period_start=inicio, period_end=fin, is_active=not vigente,
                    auto_generate_next=False, grace_period_days=0,
                )
                PaymentRecord.objects.create(
                    schedule=cobro, amount=importe, status='paid' if vigente else 'pending',
                    paid_at=timezone.now() if vigente else None,
                    notes='DATOS FICTICIOS — no representa un pago real.',
                )
        self.stdout.write(self.style.SUCCESS('Casos ficticios locales creados: 3 entrenadores y 10 clientes.'))
