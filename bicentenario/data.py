# creado por:
# Uber Banquez Martinez 6902510040
# Luifer De Aguas 6902510032


"""Lectura común y validación de tablas XLSX/CSV. Todas las unidades son SI salvo ha, in y mm/h."""
import argparse
import csv
import re
from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path
from openpyxl import load_workbook
from .network import Graph, Pipe

TABLES = {
    "fuentes": ("Source(s)", ("Node(s)",)),
    "sumideros": ("Sink(s)", ("Node(s)",)),
    "tuberias": ("Pipe(s)", ("From(i)", "To(i)", "⌀ (in)", "⌀ (m)", "n", "S", "Q", "OK", "PIPE", "Lenght (m)")),
    "cuenca": ("Drainage Basin", ("C", "A")),
    "escenarios": ("Precipitation Scenarios", ("Scenario", "Intensity", "Condition")),
}
DEFAULT_DATA = Path(__file__).resolve().parents[1] / "datos" / "csv"


@dataclass
class Dataset:
    graph: Graph
    sources: tuple
    sinks: tuple
    coefficient: F
    area: F
    scenarios: dict


def number(text, field, minimum=0, allow_equal=False):
    try:
        value = F(str(text))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"{field}: valor numérico inválido {text!r}") from exc
    if value < minimum or (value == minimum and not allow_equal):
        raise ValueError(f"{field}: fuera del rango permitido ({text})")
    return value


def footer(row):
    """Reconoce las formas concretas del pie del libro, aun cuando cambie su posición."""
    a, b, *rest = row
    if b.startswith(("https://", "http://")) and a in ("", "Source:"):
        return not any(rest)
    if b == "PIPES" and not a:
        return not any(rest)
    return (a.isdigit() and b in ("", "OK") and not any(rest[:-1])
            and bool(re.fullmatch(r"[0-9]+(?:[.][0-9]+)?", rest[-1])))


def clean(name, rows):
    label, fields = TABLES[name]
    header = [str(v).strip() for v in next(rows, ())]
    indices = []
    for field in fields:
        if header.count(field) != 1:
            raise ValueError(f"{label}: se esperaba una columna {field!r}")
        indices.append(header.index(field))
    result = []
    for line, raw in enumerate(rows, 2):
        row = tuple(str(raw[i]).strip() if i < len(raw) and raw[i] is not None else "" for i in indices)
        if not any(row) or (name == "tuberias" and footer(row)):
            continue
        for field, value in zip(fields, row):
            if not value or value.startswith("#"):
                raise ValueError(f"{label}, fila {line}, {field}: valor vacío o inválido")
        result.append((line, row))
    if not result:
        raise ValueError(f"{label}: tabla vacía")
    return result


def tables_from(path):
    path = Path(path)
    tables = {}
    if path.is_dir():
        for name in TABLES:
            with (path / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
                tables[name] = clean(name, csv.reader(stream, strict=True))
    else:
        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            for name, (sheet, _) in TABLES.items():
                if sheet not in workbook.sheetnames:
                    raise ValueError(f"Falta la hoja {sheet}")
                tables[name] = clean(name, iter(workbook[sheet].values))
        finally:
            workbook.close()
    return tables


def build(tables):
    graph = Graph()
    for line, row in tables["tuberias"]:
        a, b, inch, diam, n, slope, q, mark, key, length = row
        try:
            graph.add(Pipe(key, a, b, number(inch, "⌀ (in)"), number(diam, "⌀ (m)"),
                           number(n, "n"), number(slope, "S", allow_equal=True),
                           number(q, "Q"), mark, number(length, "Lenght (m)")))
        except ValueError as exc:
            raise ValueError(f"Pipe(s), fila {line}: {exc}") from exc
    def node_ids(name):
        ids = []
        for line, (node,) in tables[name]:
            if node not in graph.nodes or node in ids:
                raise ValueError(f"{name}, fila {line}, Node(s): ID desconocido o duplicado {node}")
            ids.append(node)
        return tuple(ids)
    sources, sinks = node_ids("fuentes"), node_ids("sumideros")
    for node, edges in graph.nodes.items():
        if (not edges) != (node in sinks):
            raise ValueError(f"Salidas incompatibles con el catálogo de sumideros en {node}")
    if len(tables["cuenca"]) != 1:
        raise ValueError("Drainage Basin: se esperaba una cuenca")
    line, (c, area) = tables["cuenca"][0]
    c = number(c, f"Drainage Basin, fila {line}, C", allow_equal=True)
    if c > 1:
        raise ValueError(f"Drainage Basin, fila {line}, C superior a 1")
    scenarios = {}
    for line, (key, intensity, condition) in tables["escenarios"]:
        match = re.fullmatch(r"([0-9]+(?:[.,][0-9]+)?)\s*mm/h", intensity)
        if not match or key in scenarios:
            raise ValueError(f"Precipitation Scenarios, fila {line}: verificar Scenario e Intensity")
        scenarios[key] = F(match[1].replace(",", ".")), condition
    return Dataset(graph, sources, sinks, c, number(area, f"Drainage Basin, fila {tables['cuenca'][0][0]}, A"), scenarios)


def load(path=DEFAULT_DATA):
    return build(tables_from(path))


def convert(source, destination):
    tables = tables_from(source)
    build(tables)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for name, (_, fields) in TABLES.items():
        with (destination / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(fields)
            writer.writerows(row for _, row in tables[name])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Convertir el XLSX validado en cinco CSV")
    parser.add_argument("libro", type=Path)
    parser.add_argument("destino", type=Path)
    args = parser.parse_args()
    convert(args.libro, args.destino)
