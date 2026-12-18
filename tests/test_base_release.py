"""La base fuera de git: primero la copia local y, si no está, la del release (sin red: requests simulado)."""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import utils  # noqa: E402

XLSX = b'PK' + b'x' * 1_200_000   # un .xlsx es un zip: empieza con PK


class Respuesta:
    def __init__(self, estado, contenido=b'', etag='"v1"'):
        self.status_code, self._contenido, self.headers = estado, contenido, {'ETag': etag}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def iter_content(self, _tamano):
        yield self._contenido


class BaseReleaseTests(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(self.carpeta.cleanup)
        self.local = os.path.join(self.carpeta.name, 'bds', 'BD.xlsx')
        self.cache = os.path.join(self.carpeta.name, 'cache', 'BD.xlsx')
        for nombre, valor in (('FILE_PATH', self.local), ('BASE_CACHE_PATH', self.cache)):
            parche = mock.patch.object(utils, nombre, valor)
            parche.start()
            self.addCleanup(parche.stop)

    def test_la_copia_local_manda_y_no_se_consulta_el_release(self):
        os.makedirs(os.path.dirname(self.local))
        open(self.local, 'wb').write(XLSX)
        with mock.patch('requests.get') as get:
            self.assertEqual(utils.base_path(), self.local)
        get.assert_not_called()

    def test_sin_copia_local_baja_el_release_y_despues_usa_la_cache(self):
        with mock.patch('requests.get', return_value=Respuesta(200, XLSX)) as get:
            self.assertEqual(utils.base_path(), self.cache)
            self.assertEqual(utils.base_path(), self.cache)   # dentro de la hora: no vuelve a pedir
        self.assertEqual(get.call_count, 1)
        self.assertEqual(open(self.cache, 'rb').read(2), b'PK')

    def test_pasada_la_hora_pregunta_con_etag_y_un_304_conserva_la_copia(self):
        with mock.patch('requests.get', return_value=Respuesta(200, XLSX)):
            utils.base_path()
        os.utime(self.cache + '.revisada', (0, 0))   # vieja
        with mock.patch('requests.get', return_value=Respuesta(304)) as get:
            self.assertEqual(utils.base_path(), self.cache)
        self.assertEqual(get.call_args.kwargs['headers'], {'If-None-Match': '"v1"'})

    def test_release_caido_sin_copia_devuelve_none_y_con_copia_la_usa(self):
        with mock.patch('requests.get', side_effect=OSError('sin red')):
            self.assertIsNone(utils.base_path())
        with mock.patch('requests.get', return_value=Respuesta(200, XLSX)):
            utils.base_path()
        os.utime(self.cache + '.revisada', (0, 0))
        with mock.patch('requests.get', side_effect=OSError('sin red')):
            self.assertEqual(utils.base_path(), self.cache)

    def test_una_respuesta_que_no_es_xlsx_no_pisa_la_copia(self):
        with mock.patch('requests.get', return_value=Respuesta(200, b'<html>error</html>')):
            self.assertIsNone(utils.base_path())
        self.assertFalse(os.path.exists(self.cache))


if __name__ == '__main__':
    unittest.main()
