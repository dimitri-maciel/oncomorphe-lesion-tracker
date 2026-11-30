#!/usr/bin/env python3
"""Construye los catálogos con metadatos y decisiones del proyecto local."""

import argparse
import csv
import re
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[2]
THESIS = ROOT / "output/thesis"
MAMMO = THESIS / "Suplemento_OncoMorphe_Mastografia"
LIVER = THESIS / "Revision_sistematica_OncoMorphe_Suplemento"
BIBLIO = ROOT / "vault/bibliografia"
W = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def cell(value):
    return " ".join(value.split()).replace("|", r"\|").replace("<", "&lt;")


def doi_url(doi):
    doi = doi.strip().removeprefix("https://doi.org/")
    return "https://doi.org/" + doi if re.fullmatch(r"10\.\d{4,9}/[^\s<>]+", doi) else ""


def url_link(doi="", pmid="", fallback=""):
    url = doi_url(doi)
    if not url and pmid.strip().isdigit():
        url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid.strip()}/"
    if not url and fallback.startswith("https://"):
        parts = urlsplit(fallback)
        if parts.hostname in {"pubmed.ncbi.nlm.nih.gov", "europepmc.org", "pmc.ncbi.nlm.nih.gov", "doi.org"}:
            url = fallback
    return f"[Fuente](<{url}>)" if url else "—"


def table(title, about, columns, records):
    header = f"# {title}\n\n[Volver a bibliografía](README.md)\n\n{about}\n"
    grid = ["| " + " | ".join(columns) + " |", "| " + " | ".join(["---"] * len(columns)) + " |"]
    grid.extend("| " + " | ".join(record) + " |" for record in records)
    return header + "\n" + "\n".join(grid) + "\n"


def thesis_references():
    document = THESIS / "Tesis_Dimitri_Maciel_OncoMorphe_Mastografia.docx"
    with ZipFile(document) as doc:
        xml = ET.fromstring(doc.read("word/document.xml"))
    paragraphs = [
        "".join(node.text or "" for node in p.findall(".//w:t", W))
        for p in xml.findall(".//w:p", W)
    ]
    start = paragraphs.index("Referencias") + 1
    references = []
    for paragraph in paragraphs[start:]:
        match = re.fullmatch(r"\[(\d+)\]\s+(.+)", paragraph)
        if match is None:
            continue
        number, citation = match.groups()
        if int(number) != len(references) + 1:
            raise ValueError("La bibliografía del manuscrito no es continua")
        references.append(citation)
    if not references:
        raise ValueError("La bibliografía está vacía")
    result = ["# Referencias de la tesis de mastografía", "", "[Volver a bibliografía](README.md)",
              "", "Orden de la entrega en Word. Incluye artículos, datos, estándares y software.", ""]
    for i, ref in enumerate(references, 1):
        plain = re.search(r"https://[^\s<>]+", ref)
        doi = re.search(r"\b(10\.\d{4,9}/[^\s<>]+)", ref)
        url = plain.group(0).rstrip(".") if plain else doi_url(doi.group(1).rstrip(".")) if doi else ""
        link = f" [Fuente](<{url}>)." if url else ""
        result.append(f"{i}. {ref}{link}")
    return "\n".join(result) + "\n"


def search_mammography():
    search = rows(MAMMO / "02_decisiones_por_registro.csv")
    return table(
        "Búsqueda de mastografía",
        f"{len(search)} registros del flujo de búsqueda del suplemento. El destino reproduce la clasificación original.",
        ("Registro", "Año", "Publicación", "Destino", "Enlace"),
        ((cell(r["indice"]), cell(r["año"]), cell(r["título"]), cell(r["destino"]),
          url_link(r["DOI"], r["PMID"])) for r in search),
    )


def recent():
    records = rows(MAMMO / "Articulos_recientes.csv")
    return table(
        "Artículos recientes citados en mastografía",
        f"{len(records)} artículos de revista que el suplemento relaciona con el manuscrito. El número remite a las referencias de la tesis.",
        ("Ref.", "Tema", "Año", "Ficha", "Enlace"),
        ((cell(r["Referencia en la tesis"]), cell(r["Tema"]), cell(r["Año"]),
          cell(r["Ficha bibliográfica"]), url_link(r["DOI"])) for r in records),
    )


def search_liver():
    records = rows(LIVER / "01_registros_identificados.csv")
    screened = {r["record_id"]: r for r in rows(LIVER / "02_cribado_titulo_resumen.csv")}
    full_text = {r["record_id"]: r for r in rows(LIVER / "03_decisiones_texto_completo.csv")}
    groups = {"include": [], "exclude": [], "not_retrieved": [], "title_exclude": []}
    sections = {
        "include": "Informes incluidos",
        "exclude": "Textos completos excluidos",
        "not_retrieved": "Textos completos sin recuperar",
        "title_exclude": "Registros excluidos por título y resumen",
    }
    if set(screened) != {r["record_id"] for r in records}:
        raise ValueError("Los registros bibliográficos no coinciden con el cribado")
    for r in records:
        key = r["record_id"]
        decision = full_text[key]["decision"] if key in full_text else "title_exclude"
        if key not in full_text and screened[key]["decision"] != "exclude":
            raise ValueError("Registro sin decisión final")
        groups[decision].append((
            cell(key), cell(r["año"]), cell(r["titulo"]), cell(r["autores"]),
            cell(r["revista"]), url_link(r["doi"], r["pmid"], r["url"]),
        ))
    return {
        f"hcc-{kind.replace('_', '-')}.md": table(
            title, f"{len(groups[kind])} registros del corpus hepático de noviembre de 2026.",
            ("Registro", "Año", "Título", "Autores", "Fuente", "Enlace"), groups[kind],
        )
        for kind, title in sections.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Comprueba que coinciden con las fuentes")
    args = parser.parse_args()
    documents = {
        "referencias-mastografia.md": thesis_references(),
        "busqueda-mastografia.md": search_mammography(),
        "articulos-recientes-mastografia.md": recent(),
        **search_liver(),
    }
    for name, contents in documents.items():
        path = BIBLIO / name
        if args.check:
            if path.read_text(encoding="utf-8") != contents:
                raise SystemExit(f"Fuera de fecha: {path.name}")
        else:
            path.write_text(contents, encoding="utf-8")
    print(f"Catálogos comprobados: {len(documents)}" if args.check else f"Catálogos generados: {len(documents)}")


if __name__ == "__main__":
    main()
