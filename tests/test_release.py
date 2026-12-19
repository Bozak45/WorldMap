"""Contrôle du paquet diffusé et du modèle créé localement."""
import unittest
from pathlib import Path
import zipfile
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
class Release(unittest.TestCase):
    def test_zip(self):
        names = {'generator.py','horizons.py','lighting.py','requirements.txt','Lancer.cmd','LIRE-MOI.txt','schema.sql'}
        with zipfile.ZipFile(ROOT/'docs/WorldMap-0.3.zip') as archive:
            self.assertEqual(sorted(archive.namelist()),sorted('WorldMap/'+n for n in names))
            for p in archive.namelist():
                self.assertEqual(archive.read(p),(ROOT/p).read_bytes())
                archive.read(p).decode('utf-8')
    def test_template(self):
        db = sqlite3.connect(':memory:')
        try:
            db.executescript((ROOT/'WorldMap/schema.sql').read_text(encoding='utf-8'))
            for table in ('FullData','Legacy_FullData_V1','ChunkHash','BeaconBeam'):
                self.assertEqual(db.execute('SELECT count(*) FROM '+table).fetchone(),(0,))
        finally:
            db.close()
    def test_site(self):
        expected={'assets/xaero.jpg','assets/miniature.jpg','assets/survol.jpg','assets/cite.jpg','assets/port.jpg','assets/forets.jpg','assets/volcan.jpg','assets/vallee.jpg','assets/marais.jpg','assets/logo.svg','index.html','demo.js','site.css','.nojekyll','WorldMap-0.3.zip'}
        self.assertEqual(expected,{p.relative_to(ROOT/'docs').as_posix() for p in (ROOT/'docs').rglob('*') if p.is_file()})
    def test_gallery(self):
        import hashlib
        approved = {
            'xaero.jpg':'44f87710eb4204937401eaa32fbb7ef015e7b01f57d39d5eaa1a032622a405e8',
            'miniature.jpg':'ba01e622ae5f8ea624698bf03077616d263edb7efc33b60d41b087eeb6d2c89a',
            'survol.jpg':'ff7e183a02138f53fa6f4d1a3f40df998050bf9065cd3233f3973f54bec877c6',
            'cite.jpg':'3bc000c4c32e79433dbb9a442cff42e0e06b35c85b0d3bea5333522500b63b60',
            'port.jpg':'33cc22804d488f036bccda9dcca2f95e3f87d19851ad3bb95c86b13fbba41fce',
            'forets.jpg':'021793038ed1f0de376861f4a5cddd3378e0d9e575ecad75505ff8c941683d1a',
            'volcan.jpg':'d0b05933b99f642c2bc2433767a49d60801ef7d1448519464de1206c2ebd9d45',
            'marais.jpg':'99af5c1c27df8281d631434567a8c69d09551e75ad343129a3cc5e2a4666deb9',
            'vallee.jpg':'d851d7f33cd611940527fe776f02fb3ec90d4ec20e66ef95cc8d9f38074b8a65',
        }
        for name, digest in approved.items():
            self.assertEqual(hashlib.sha256((ROOT/'docs/assets'/name).read_bytes()).hexdigest(),digest)
