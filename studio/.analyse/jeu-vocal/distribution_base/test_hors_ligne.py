"""Tests sans GPU ni réseau, sur quelques octets factices exclusivement."""
from pathlib import Path
from unittest import TestCase, main, mock
import contextlib
import hashlib
import io
import json
import socket
import subprocess
import sys
import tempfile
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import preparer as p

class Response(io.BytesIO):
    def __init__(self, body, status=200, byte_range=""):
        super().__init__(body)
        self.status = status
        self.headers = {"Content-Length":str(len(body)), "Content-Range":byte_range}

class Offline(TestCase):
    def setUp(self):
        for target in ("socket.socket.connect", "socket.create_connection", "urllib.request.urlopen",
                       "urllib.request.OpenerDirector.open", "subprocess.run", "subprocess.Popen"):
            blocking = mock.patch(target, side_effect=AssertionError(target + " interdit dans ces tests"))
            blocking.start()
            self.addCleanup(blocking.stop)
        work = HERE/"tmp"
        work.mkdir(exist_ok=True)
        td = tempfile.TemporaryDirectory(prefix="vérification locale ", dir=work)
        self.addCleanup(td.cleanup)
        self.root = Path(td.name).resolve()
        self.assertEqual(self.root.parent, work.resolve())
        reset = mock.patch.object(p, "ROOT", self.root)
        reset.start()
        self.addCleanup(reset.stop)
        self.model = {"repo":"exemple/essai", "revision":"a"*40, "folder":".analyse/modele",
                      "requires":[], "total_bytes":6}
        self.raw = b"abcdef"
        self.info = {"path":"partie/factice.txt","sha256":hashlib.sha256(self.raw).hexdigest(),"bytes":6}
        self.model["files"] = [self.info]
        self.dst = self.root/self.model["folder"]/self.info["path"]
        self.part = self.dst.with_name(self.dst.name+".part-"+self.info["sha256"][:12])

    def test_lecture_sans_effet(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(p.main(["verifier", "--express"]), 1)
            self.assertEqual(p.main(["modeles","--profil","tout"]), 0)
            self.assertEqual(p.main(["paquets"]), 0)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_actions_uniquement_explicites(self):
        for argv in [["--telecharger"], ["modeles","--telecharger"], ["paquets","--telecharger"],
                     ["modeles","--installer"], ["--installer"], ["paquets","--inst"],
                     ["verifier","--modeles-seuls","--paquets-seuls"]]:
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                p.parse(argv)
        self.assertFalse(p.parse([]).telecharger)
        self.assertFalse(p.parse(["paquets"]).installer)

    def test_groupes(self):
        catalog = p.manifest("modeles.json")
        self.assertEqual(p.choose(p.parse(["--profil","rapide"]),catalog), ["qwen","ctc"])
        self.assertEqual(p.choose(p.parse(["--modeles","design","qwen"]),catalog), ["qwen","design"])
        self.assertEqual(p.choose(p.parse(["--profil","bilingue"]), catalog), ["qwen","ctc","ctc_en"])
        self.assertEqual(p.choose(p.parse(["--modeles","ctc_en"]), catalog), ["ctc_en"])
        self.assertEqual(set(p.choose(p.parse(["--profil","tout"]), catalog)), set(catalog))
        self.assertEqual(catalog["ctc_en"]["total_bytes"], 377_614_378)
        self.assertEqual(sum(v["total_bytes"] for v in catalog.values()), 19_062_071_584)
        for k in ("vox","ctc"):
            body = p.source_json(catalog[k])
            self.assertEqual(json.loads(body)["revision"], catalog[k]["revision"])

    def test_chemins(self):
        for rel in ("../../c", "/b", "d:/test", "\\\\serveur", "test/", "nul:stream", "répertoire /b", "NUL", "con.txt", "path/<x>", "a*.wav"):
            with self.subTest(rel=rel), self.assertRaises(p.Refus):
                p.inside(self.root, rel)

    def test_fichier_factice(self):
        server = mock.Mock()
        server.open.return_value = Response(self.raw)
        p.fetch(self.model,self.info,self.dst,None,server)
        self.assertEqual(self.dst.read_bytes(),self.raw)
        self.assertFalse(self.part.exists())
        self.assertIn("/resolve/"+self.model["revision"]+"/partie/",server.open.call_args.args[0].full_url)
        self.dst.write_bytes(b"bbbbbb")
        self.assertEqual(p.status(self.dst,self.info,True),"SHA-256")
        with self.assertRaises(p.Refus):
            p.fetch(self.model,self.info,self.dst,None,server)
        self.assertEqual(self.dst.read_bytes(),b"bbbbbb")

    def test_reprise(self):
        self.part.parent.mkdir(parents=True)
        self.part.write_bytes(self.raw[:3])
        server = mock.Mock()
        server.open.return_value = Response(self.raw[3:],206,"bytes 3-5/6")
        p.fetch(self.model,self.info,self.dst,None,server)
        self.assertEqual(server.open.call_args.args[0].get_header("Range"), "bytes=3-")
        self.assertEqual(self.dst.read_bytes(),self.raw)

    def test_reprise_refusee(self):
        self.part.parent.mkdir(parents=True)
        self.part.write_bytes(self.raw[:3])
        server = mock.Mock()
        server.open.return_value = Response(self.raw[3:],206,"bytes 1-3/6")
        with self.assertRaises(p.Refus):
            p.fetch(self.model,self.info,self.dst,None,server)
        self.assertFalse(self.dst.exists())
        self.assertEqual(self.part.read_bytes(),self.raw[:3])

    def test_octets_incorrects(self):
        server = mock.Mock()
        server.open.return_value = Response(b"xxxxxx")
        with self.assertRaises(p.Refus):
            p.fetch(self.model,self.info,self.dst,None,server)
        self.assertFalse(self.dst.exists())

    def test_rejet_redirection(self):
        opener = p.safe_redirects()
        handler = next(item for item in opener.handlers if isinstance(item,urllib.request.HTTPRedirectHandler))
        for target in ["https://huggingface.co.example.org/x", "http://huggingface.co/x", "file:///example"]:
            with self.subTest(target=target), self.assertRaises(p.Refus):
                handler.redirect_request(urllib.request.Request("https://huggingface.co/x"),None,302,"",{},target)

    def test_paquets_de_reference(self):
        pkgs = p.manifest("paquets.json")
        groups = p.requirement_sets(pkgs,p.manifest("outils.json"))
        self.assertEqual(sum(map(len,groups.values())),62)
        for k,items in groups.items():
            self.assertEqual((HERE/("requirements-"+k+".txt")).read_text("utf8"),p.lock_text(items))
            self.assertEqual({v["archive"]["type"] for v in items.values()},
                             {"sdist"} if k=="sox" else {"bdist_wheel"})

    def test_liste_d_installation_modifiee(self):
        pkgs=p.manifest("paquets.json")
        original=Path.read_text
        def fault(path,*a,**kw):
            raw=original(path,*a,**kw)
            return raw+"commande" if path.name=="requirements-qwen.txt" else raw
        with mock.patch.object(Path,"read_text",fault), self.assertRaises(p.Refus):
            p.check_locks(pkgs)

    def test_sous_processus_simules_en_utf8(self):
        if p.os.name!="nt" or sys.version_info[:2]!=(3,11) or "amd64" not in sys.version.lower():
            self.skipTest("Cible Windows avec CPython 3.11 AMD64")
        runner=mock.Mock()
        free=mock.Mock(free=16*2**30)
        with mock.patch.object(p.shutil,"disk_usage",return_value=free), \
             mock.patch.object(p,"verify_packages",return_value=0), \
             contextlib.redirect_stdout(io.StringIO()):
            p.install(p.manifest("paquets.json"),True,runner=runner)
        self.assertEqual(runner.call_count,5)
        for call in runner.call_args_list:
            command=call.args[0]
            self.assertEqual(command[1:5],["-I","-B","-X","utf8"])
            self.assertEqual(call.kwargs["cwd"],self.root)
            self.assertTrue(Path(call.kwargs["env"]["TEMP"]).is_relative_to(self.root))
            if "pip" in command:
                self.assertIn("--require-hashes",command)
                self.assertIn("--no-cache-dir",command)
                self.assertIn("--no-index",command)
                self.assertEqual(command[command.index("--progress-bar")+1],"off")

    def test_empreinte_catalogue(self):
        with mock.patch.object(Path,"read_bytes",return_value=b"{}"), self.assertRaises(p.Refus):
            p.manifest("modeles.json")

    def test_metadata(self):
        di = self.root/"exemple-1.0.dist-info"
        di.mkdir()
        (di/"METADATA").write_bytes(b"Name: Exemple\nVersion: 1.0\n\n")
        self.assertEqual(p.info_dirs(self.root)["exemple"],(di,"1.0"))
        other=self.root/"exemple-1.1.dist-info"
        other.mkdir()
        (other/"METADATA").write_bytes(b"Name: exemple\nVersion: 1.1\n\n")
        with self.assertRaises(p.Refus):
            p.info_dirs(self.root)

    def test_partial_complet(self):
        self.part.parent.mkdir(parents=True)
        self.part.write_bytes(self.raw)
        server=mock.Mock()
        p.fetch(self.model,self.info,self.dst,None,server)
        server.open.assert_not_called()
        self.assertEqual(self.dst.read_bytes(),self.raw)

    def test_fichier_present_different(self):
        self.dst.parent.mkdir(parents=True)
        self.dst.write_bytes(b"xxxxxx")
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(p.Refus):
            p.retrieve(["essai"],{"essai":self.model},False)
        self.assertEqual(self.dst.read_bytes(),b"xxxxxx")

    def test_requete_sans_ecriture(self):
        self.info["bytes"]=8
        server=mock.Mock()
        server.open.return_value=Response(self.raw)
        with self.assertRaises(p.Refus):
            p.fetch(self.model,self.info,self.dst,None,server)
        self.assertFalse(self.part.exists())
        self.assertFalse(self.dst.exists())

    def test_empreinte_locale(self):
        di = self.root/"exemple-1.0.dist-info"
        di.mkdir()
        f = self.root/"test_module.py"
        f.write_bytes(b"# rien\n")
        (di/"RECORD").write_bytes(b"test_module.py,,7\n../bin/exemple.exe,,100\n")
        first=p.fingerprint(self.root,di,"exemple")
        self.assertEqual((first["files"],first["bytes"]),(1,7))
        f.write_bytes(b"# test\n")
        self.assertNotEqual(first,p.fingerprint(self.root,di,"exemple"))

if __name__=="__main__":
    main()
