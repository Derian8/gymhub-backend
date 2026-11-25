import json
import os
import subprocess
import sys


def test_pool_vercel_admite_peticiones_durante_operaciones_largas():
    entorno = {**os.environ, 'VERCEL': '1', 'DB_POOL_ENABLED': 'True'}
    entorno.pop('DB_POOL_MIN_SIZE', None)
    entorno.pop('DB_POOL_MAX_SIZE', None)
    salida = subprocess.check_output([
        sys.executable, '-c',
        "import json; from gymhub.settings import DATABASES; "
        "print(json.dumps(DATABASES['default']['OPTIONS']['pool']))",
    ], env=entorno, text=True)
    assert json.loads(salida) == {'min_size': 0, 'max_size': 4, 'timeout': 10}
