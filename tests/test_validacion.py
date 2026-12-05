"""Pruebas §11: datos académicos y casos con solución exacta conocida."""
import csv
import shutil
import tempfile
import unittest
from pathlib import Path
from fractions import Fraction as F

from bicentenario.data import Dataset, DEFAULT_DATA, convert, load
from bicentenario.network import Graph, Pipe
from bicentenario.structures import HashTable
from bicentenario.simulation import Simulation, Options, State, Frame, category
from bicentenario.report import export, summary


def pipe(key, a, b, length=60, cap=1):
    return Pipe(key, a, b, F(10), F(1), F(".015"), F(".01"), F(cap), "OK", F(length))


def model(pipes, sources=("A",), sinks=("Z",)):
    g = Graph()
    for p in pipes:
        g.add(p)
    # Referencia analítica: 2 m³/s de lluvia.
    return Dataset(g, sources, sinks, F(1), F(2)/F(".00278"), {"1": (F(1), "Ensayo")})


class Validation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()
        cls.original = DEFAULT_DATA.parent / "original" / "DataSetBicentenario.xlsx"

    def test_01_csv_and_excel(self):
        x = load(self.original)
        with tempfile.TemporaryDirectory() as tmp:
            convert(self.original, tmp)
            for clean in DEFAULT_DATA.glob("*.csv"):
                self.assertEqual(clean.read_bytes(), (Path(tmp)/clean.name).read_bytes())
        self.assertEqual((len(x.graph.nodes), len(x.graph.pipes)), (46, 59))
        self.assertEqual(dict(x.graph.pipes.items()), dict(self.data.graph.pipes.items()))
        self.assertEqual(set(x.sources), set("1 6 9 17 18 19 20 27".split()))
        self.assertEqual(x.sinks, ("31",))
        self.assertEqual((x.area,x.coefficient,x.scenarios,x.sources,x.sinks),
                         (self.data.area,self.data.coefficient,self.data.scenarios,self.data.sources,self.data.sinks))

    def test_02_traversals(self):
        g = self.data.graph
        for n in g.nodes:
            path = g.path(n, "31")
            self.assertEqual((path[0], path[-1]), (n, "31"))
            for a, b in zip(path, path[1:]):
                self.assertIn(b, [p.end for p in g.nodes[a]])
            self.assertEqual(set(g.bfs(n)), set(g.dfs(n)))
        cycle = model([pipe("1","A","B"),pipe("2","B","A"),pipe("3","B","Z")]).graph
        self.assertEqual(cycle.bfs("A"), ["A","B","Z"])
        self.assertEqual(len(cycle.dfs("A")), 3)
        self.assertEqual(cycle.path("Z","A"), [])

    def test_03_sources(self):
        for k, total in zip(self.data.scenarios, ("0","8.0898","24.2694","48.5388","80.898")):
            r = Simulation(self.data,k,Options(interval=1))
            f = r.step()
            self.assertEqual(r.rain_flow, F(total))
            for n in self.data.sources:
                self.assertEqual(r.source_weights[n]*self.data.area, F("48.5"))
                self.assertEqual(sum(f.states[p.id].incoming for p in self.data.graph.nodes[n]), F(total)/8)
            self.assertEqual(f.supplied, F(total))

    def test_04_delay_retention_and_release(self):
        d = model([pipe("p","A","Z",61)])
        r = Simulation(d, "1", Options(200,60,60,speeds={"p":1}))
        frames = [r.step() for _ in range(4)]
        self.assertEqual([f.time for f in frames], [60,120,180,200])
        states = [f.states["p"] for f in frames]
        self.assertEqual([s.transit for s in states], [120,0,0,0])
        self.assertEqual([s.released for s in states], [0,60,60,0])
        self.assertEqual([s.retained for s in states], [0,60,0,0])
        self.assertEqual(frames[-1].discharged,120)
        self.assertEqual(states[0].utilization,200)
        self.assertEqual(states[1].outgoing,1)
        with self.assertRaises(StopIteration):
            r.step()

    def test_05_color_boundaries_and_ranking(self):
        for v, limit in [(0,25),(25,25),(25.01,50),(50,50),(50.01,75),(75,75),
                         (75.01,100),(100,100),(100.01,float("inf"))]:
            self.assertEqual(category(v)[0],limit)
        self.assertEqual(100*F(".06")/F(".08"),75)
        f = Frame(1, {k: State(utilization=F(o)) for k,o in [("B",100),("C",101),("A",100)]},0,0,0,0,0)
        self.assertEqual(f.ranked(),["C","A","B"])

    def test_06_configurable_overload(self):
        d = model([pipe("p","A","Z")])
        r = Simulation(d,"1",Options(60,60,60,speeds={"p":1},discharge_factor="0.5"))
        s = r.step().states["p"]
        self.assertEqual((s.incoming,s.utilization,s.outgoing,s.released,s.retained),(2,200,F(".5"),30,90))

    def test_07_local_and_global_balance(self):
        d = model([pipe("ab","A","B",1,2),pipe("ac","A","C",1,4),
                   pipe("cb","C","B",1,3),pipe("bz","B","Z",1,1)])
        options = Options(180,60,75,outlet_weights={"A":{"ab":".25","ac":".75"}},
                          speeds={key:1 for key in d.graph.pipes})
        r = Simulation(d,"1",options)
        while r.current.time < options.duration:
            previous = r.current
            f = r.step()
            dt = f.time-previous.time
            self.assertEqual(f.supplied,f.discharged+f.transit+f.retained)
            self.assertEqual(f.states["bz"].incoming*dt, f.states["ab"].released+f.states["cb"].released)
            for k, s in f.states.items():
                old = previous.states[k]
                self.assertEqual(old.transit+old.retained+s.incoming*dt,
                                 s.transit+s.retained+s.released)
        self.assertEqual(r.current.supplied,150)

    def test_08_repeat_and_export(self):
        a,b = (Simulation(self.data,"2",Options(180,60,90)) for _ in range(2))
        for _ in range(3):
            self.assertEqual(a.step(),b.step())
        self.assertEqual(list(a.history),list(b.history))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"reporte.csv"
            export(a,p)
            with p.open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows),59*4)
            self.assertTrue(any(row["excedida"]=="1" for row in rows))
        self.assertGreater(summary(a)[0],100)

    def test_invalid_input(self):
        for edit in (lambda s:s.replace("Lenght (m)","X"),lambda s:s.replace(",P1,",",P10,"),
                     lambda s:s.replace(",P1,",",,"),lambda s:s.replace("0.05376692579493171","NaN")):
            with tempfile.TemporaryDirectory() as tmp:
                shutil.copytree(DEFAULT_DATA,tmp,dirs_exist_ok=True)
                p = Path(tmp)/"tuberias.csv"
                p.write_text(edit(p.read_text(encoding="utf-8-sig")),encoding="utf-8-sig")
                with self.assertRaises(ValueError):
                    load(tmp)
        for opt in (Options(interval=0), Options(discharge_factor="1.2"), Options(speeds={"P1":0}),
                    Options(source_weights={"1":"1"}), Options(outlet_weights={"7":{"P10":".3","P15":".3"}})):
            with self.assertRaises(ValueError):
                Simulation(self.data,"1",opt)

    def test_hash_collisions(self):
        table = HashTable(2)
        for k in ("A","C","E","G","I"):
            table[k] = k.lower()
        table["C"] = "actualizado"
        self.assertEqual(len(table),5)
        self.assertEqual(table["C"],"actualizado")
        self.assertEqual(table["G"],"g")
