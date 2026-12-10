# Procedencia de estáticos locales

Artefactos oficiales compilados, incorporados sin npm, CDN ni build frontend.
Las licencias se conservan junto a cada distribución.

## Bootstrap 5.3.9

- Versión: `5.3.9`.
- Licencia: MIT (`static/vendor/bootstrap/5.3.9/LICENSE`).
- Origen oficial: paquete npm `bootstrap@5.3.9`.
- Tarball: `https://registry.npmjs.org/bootstrap/-/bootstrap-5.3.9.tgz`.
- Integridad npm (sha512): `sha512-20cU0rcfw8WdxtVbmfU+xT2EjvVTw9Ror/h1Qvd7DXCujRg8OO9mdBCsmTHdJFf3BuadmBNJtgIuUXsBqSkk/w==`.
- Archivos incorporados:
  - `static/vendor/bootstrap/5.3.9/css/bootstrap.min.css`.
  - `static/vendor/bootstrap/5.3.9/js/bootstrap.bundle.min.js`.

## Chart.js 4.6.3

- Versión: `4.6.3`.
- Licencia: MIT (`static/vendor/chartjs/4.6.3/LICENSE.md`).
- Origen oficial: paquete npm `chart.js@4.6.3`.
- Tarball: `https://registry.npmjs.org/chart.js/-/chart.js-4.6.3.tgz`.
- Integridad npm (sha512): `sha512-KbF9XJ3USE/eqhh5yNJh5fNIu/yDtVabYaNk2SueG86wpmN4XPAp+EAiOsTMQWdvnhUEDfvqd3RJuM37cWEKXg==`.
- Archivos incorporados:
  - `static/vendor/chartjs/4.6.3/chart.umd.min.js` (build UMD).

## Verificación

`static/vendor/checksums.sha256` contiene el SHA-256 de cada artefacto y
licencia. Las pruebas de `tests/smoke/test_static_assets.py` comprueban
existencia, integridad, versión, licencia y descubrimiento mediante
`django.contrib.staticfiles`.
