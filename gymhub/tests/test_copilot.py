import json
import subprocess
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from ai_chat.agentes_administracion import generar_analisis_administrativo
from ai_chat.proveedor_copilot import consultar_copilot


@override_settings(
    AI_PROVIDER='copilot_hybrid',
    COPILOT_GITHUB_TOKEN='token-ficticio',
    OPENROUTER_API_KEY='router-ficticio',
    COPILOT_TIMEOUT_SECONDS=45,
)
class PruebasCopilot(SimpleTestCase):
    @patch('ai_chat.agentes_administracion.get_admin_overview', return_value={})
    @patch('ai_chat.agentes_administracion.consultar_openrouter')
    @patch('ai_chat.agentes_administracion.consultar_copilot')
    def test_api_rapida_evitar_arranque_copilot(self, copilot, router, resumen):
        router.return_value = {'content': 'Revisar cobros.'}
        resultado = generar_analisis_administrativo(None, 'Revisa pagos')
        self.assertEqual(resultado['fuente'], 'openrouter')
        copilot.assert_not_called()
        self.assertEqual(router.call_args.kwargs['plazo_segundos'], 8)

    @patch('ai_chat.agentes_administracion.get_admin_overview', return_value={})
    @patch('ai_chat.agentes_administracion.consultar_openrouter')
    @patch('ai_chat.agentes_administracion.consultar_copilot')
    def test_fallo_api_rapida_activa_copilot(self, copilot, router, resumen):
        router.side_effect = ValueError('Cuota')
        copilot.return_value = ('Respuesta de respaldo.', [])
        resultado = generar_analisis_administrativo(None, 'Revisa pagos')
        self.assertEqual(resultado['fuente'], 'copilot')
        self.assertEqual(router.call_count, 1)
        self.assertLessEqual(copilot.call_args.kwargs['plazo_segundos'], 18)
        self.assertEqual(len(copilot.call_args.args), 1)

    @patch('ai_chat.agentes_administracion.get_admin_overview', return_value={})
    @patch('ai_chat.agentes_administracion.consultar_openrouter', side_effect=ValueError('Sin cuota'))
    @patch('ai_chat.agentes_administracion.consultar_copilot', side_effect=ValueError('Sin cuota'))
    def test_fallo_ambos_proveedores_devuelve_reglas(self, copilot, router, resumen):
        self.assertTrue(generar_analisis_administrativo(None, 'Revisa pagos')['respaldo_activo'])

    @patch('ai_chat.proveedor_copilot.subprocess.Popen')
    def test_proceso_no_recibe_secretos_ni_token_por_argumentos(self, ejecutar):
        ejecutar.return_value.returncode = 0
        ejecutar.return_value.communicate.return_value = (json.dumps({'respuesta': 'Listo', 'consultados': []}), None)
        with patch.dict('os.environ', {'DATABASE_URL': 'secreto-db', 'VERCEL_TOKEN': 'secreto-vercel'}):
            self.assertEqual(consultar_copilot('Hola')[0], 'Listo')
        opciones = ejecutar.call_args.kwargs
        self.assertNotIn('DATABASE_URL', opciones['env'])
        self.assertNotIn('VERCEL_TOKEN', opciones['env'])
        self.assertNotIn('token-ficticio', str(ejecutar.call_args.args))
        comunicacion = ejecutar.return_value.communicate.call_args
        self.assertNotIn('token-ficticio', comunicacion.args[0])
        self.assertEqual(comunicacion.kwargs['timeout'], 45)

    @patch('ai_chat.proveedor_copilot.subprocess.Popen', side_effect=subprocess.TimeoutExpired('sdk', 45))
    def test_timeout_no_expone_excepcion_del_proveedor(self, ejecutar):
        with self.assertRaisesMessage(ValueError, 'Copilot no disponible'):
            consultar_copilot('Hola')
