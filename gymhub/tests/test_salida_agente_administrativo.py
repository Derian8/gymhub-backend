from unittest.mock import patch
from datetime import timedelta

import pytest
from django.utils import timezone

from django.test import SimpleTestCase, override_settings

from ai_chat.agentes_administracion import generar_analisis_administrativo


@override_settings(AI_PROVIDER='rules')
class PruebasSalidaAdministrativa(SimpleTestCase):
    @override_settings(AI_PROVIDER='copilot_hybrid', COPILOT_GITHUB_TOKEN='ficticio')
    @patch('ai_chat.agentes_administracion.consultar_openrouter', side_effect=ValueError('Sin cuota'))
    @patch('ai_chat.agentes_administracion.consultar_copilot', return_value=('Análisis', []))
    @patch('ai_chat.agentes_administracion.get_admin_overview', return_value={'payments_overdue': 1})
    def test_cache_reutiliza_solo_pregunta_usuario_y_datos_identicos(self, resumen, copilot, router):
        from types import SimpleNamespace

        usuario = SimpleNamespace(pk=11)
        generar_analisis_administrativo(usuario, 'Hoy')
        self.assertTrue(generar_analisis_administrativo(usuario, 'Hoy')['desde_cache'])
        self.assertEqual(copilot.call_count, 1)
        resumen.return_value = {'payments_overdue': 0}
        self.assertFalse(generar_analisis_administrativo(usuario, 'Hoy')['desde_cache'])
        generar_analisis_administrativo(SimpleNamespace(pk=12), 'Hoy')
        self.assertEqual(copilot.call_count, 3)
        self.assertIn('"cobros_vencidos": 0', copilot.call_args.args[0])

    @patch('ai_chat.agentes_administracion.get_admin_overview')
    def test_evidencias_pertenecen_a_consulta_y_no_al_modelo(self, consultar):
        consultar.return_value = {
            'members_inactive_30d': 4,
            'pending_alerts': 3,
            'miembros_en_riesgo': [{'id': 7, 'full_name': 'Privado'}, {'id': '//externo'}],
            'revenue_this_month': 90000.0,
            'estimated_mrr': 82000.0,
        }
        resultado = generar_analisis_administrativo(None, 'Revisar')
        retencion = resultado['agentes'][1]
        self.assertIn('máximo 5', retencion['hallazgo'])
        self.assertEqual(retencion['acciones'][1]['url'], '/members/7')
        self.assertEqual(len(retencion['acciones']), 2)
        self.assertNotIn('Privado', str(resultado))
        self.assertIn('₡90 000,00', resultado['agentes'][3]['hallazgo'])
        self.assertTrue(resultado['generado_en'])
        self.assertIn('### Retención', resultado['respuesta'])
        self.assertIn('**Acción recomendada:**', resultado['respuesta'])

    @patch('ai_chat.agentes_administracion.get_admin_overview', return_value={})
    def test_todas_las_areas_incluyen_destino_y_criterio(self, consultar):
        resultado = generar_analisis_administrativo(None, 'Revisar')
        for agente in resultado['agentes']:
            self.assertTrue(agente['acciones'])
            for accion in agente['acciones']:
                self.assertTrue(accion['url'].startswith('/'))
                self.assertTrue(accion['criterio'])
        self.assertIn('21 días', resultado['agentes'][2]['hallazgo'])


@pytest.mark.django_db
def test_indicadores_sin_ia_y_con_casos_exactos(admin_client, member_profile):
    from attendance.models import Attendance
    from progress.models import ProgressLog

    with patch('ai_chat.agentes_administracion.consultar_copilot') as proveedor:
        respuesta = admin_client.get('/api/ai-chat/agente-administracion/')
        proveedor.assert_not_called()
    assert respuesta.status_code == 200
    indicadores = {item['id']: item for item in respuesta.data['indicadores']}
    assert indicadores['sin_plan']['valor'] == 1
    assert indicadores['sin_plan']['casos'][0]['url'] == f'/routines/assign?member={member_profile.pk}'
    assert indicadores['sin_asistencia']['valor'] == 1
    assert indicadores['sin_progreso']['valor'] == 1
    for indicador in indicadores.values():
        assert indicador['valor'] == len(indicador['casos'])

    Attendance.objects.create(member=member_profile)
    ProgressLog.objects.create(member=member_profile, recorded_at=timezone.now() - timedelta(days=20))
    actualizados = {item['id']: item for item in admin_client.get('/api/ai-chat/agente-administracion/').data['indicadores']}
    assert actualizados['sin_asistencia']['valor'] == 0
    assert actualizados['sin_progreso']['valor'] == 0
    ProgressLog.objects.update(recorded_at=timezone.now() - timedelta(days=21))
    assert next(item for item in admin_client.get('/api/ai-chat/agente-administracion/').data['indicadores'] if item['id'] == 'sin_progreso')['valor'] == 1
    member_profile.is_active = False
    member_profile.save(update_fields=['is_active'])
    assert all(item['valor'] == 0 for item in admin_client.get('/api/ai-chat/agente-administracion/').data['indicadores'])


@pytest.mark.django_db
def test_cliente_no_puede_leer_indicadores_ni_consultar_agente(member_client, api_client):
    assert member_client.get('/api/ai-chat/agente-administracion/').status_code == 403
    assert member_client.post('/api/ai-chat/agente-administracion/', {'pregunta': 'Hoy'}).status_code == 403
    assert api_client.get('/api/ai-chat/agente-administracion/').status_code in (401, 403)


@pytest.mark.django_db
def test_indicador_cobro_cambia_al_registrar_pago(admin_client, payment_schedule_and_record):
    from billing.models import PaymentRecord, PaymentSchedule

    calendario, pago = payment_schedule_and_record
    calendario.due_date = timezone.localdate() - timedelta(days=1)
    calendario.save(update_fields=['due_date'])
    pago.status = 'late'
    pago.save(update_fields=['status'])
    futuro = PaymentSchedule.objects.create(
        member=calendario.member, plan=calendario.plan,
        due_date=timezone.localdate() + timedelta(days=20), is_active=True,
    )
    PaymentRecord.objects.create(schedule=futuro, amount=50, status='pending')
    indicadores = {item['id']: item for item in admin_client.get('/api/ai-chat/agente-administracion/').data['indicadores']}
    assert indicadores['cobros_vencidos']['valor'] == 1
    assert indicadores['cobros_vencidos']['casos'][0]['url'] == f'/billing?member={calendario.member_id}&payment={pago.id}'
    pago.status = 'paid'
    pago.save(update_fields=['status'])
    actuales = {item['id']: item for item in admin_client.get('/api/ai-chat/agente-administracion/').data['indicadores']}
    assert actuales['cobros_vencidos']['valor'] == 0


@pytest.mark.django_db
def test_prescripcion_incompleta_abre_el_plan_real(admin_client, member_profile, trainer_profile):
    from plans.models import TrainingPlan

    plan = TrainingPlan.objects.create(
        member=member_profile, trainer=trainer_profile,
        name='Plan sin ejercicios', status='active',
        start_date=timezone.localdate(), weeks_duration=8, days_per_week=3,
    )
    indicadores = {item['id']: item for item in admin_client.get('/api/ai-chat/agente-administracion/').data['indicadores']}
    assert indicadores['sin_plan']['valor'] == 0
    assert indicadores['prescripcion_incompleta']['valor'] == 1
    assert indicadores['prescripcion_incompleta']['casos'][0]['url'] == f'/plans/{plan.id}'
