"""ORNL nuclear & research data MCP server (ornl-demo).

Read-only tools over public, unclassified data:
  - IAEA Nuclear Data Section, LiveChart of Nuclides API (nds.iaea.org): half-lives, decay modes,
    decay radiation (gamma, alpha, beta lines) and every known isotope of an element
  - OSTI.gov (DOE Office of Scientific and Technical Information) records API: research reports,
    filtered to Oak Ridge National Laboratory by default

No API keys. Transport: MCP streamable HTTP on :8000/mcp
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import time
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

UA = {"User-Agent": "Mozilla/5.0 (compatible; ornl-demo-mcp/1.0; OpenShift AI demo)"}
TTL = int(os.environ.get("CACHE_TTL_SECONDS", "3600"))

IAEA_API = "https://nds.iaea.org/relnsd/v1/data"
OSTI_API = "https://www.osti.gov/api/v1/records"
OSTI_BIBLIO = "https://www.osti.gov/biblio/{id}"

ELEMENTS = (
    "H Hydrogen,He Helium,Li Lithium,Be Beryllium,B Boron,C Carbon,N Nitrogen,O Oxygen,F Fluorine,Ne Neon,"
    "Na Sodium,Mg Magnesium,Al Aluminium,Si Silicon,P Phosphorus,S Sulfur,Cl Chlorine,Ar Argon,K Potassium,Ca Calcium,"
    "Sc Scandium,Ti Titanium,V Vanadium,Cr Chromium,Mn Manganese,Fe Iron,Co Cobalt,Ni Nickel,Cu Copper,Zn Zinc,"
    "Ga Gallium,Ge Germanium,As Arsenic,Se Selenium,Br Bromine,Kr Krypton,Rb Rubidium,Sr Strontium,Y Yttrium,Zr Zirconium,"
    "Nb Niobium,Mo Molybdenum,Tc Technetium,Ru Ruthenium,Rh Rhodium,Pd Palladium,Ag Silver,Cd Cadmium,In Indium,Sn Tin,"
    "Sb Antimony,Te Tellurium,I Iodine,Xe Xenon,Cs Caesium,Ba Barium,La Lanthanum,Ce Cerium,Pr Praseodymium,Nd Neodymium,"
    "Pm Promethium,Sm Samarium,Eu Europium,Gd Gadolinium,Tb Terbium,Dy Dysprosium,Ho Holmium,Er Erbium,Tm Thulium,Yb Ytterbium,"
    "Lu Lutetium,Hf Hafnium,Ta Tantalum,W Tungsten,Re Rhenium,Os Osmium,Ir Iridium,Pt Platinum,Au Gold,Hg Mercury,"
    "Tl Thallium,Pb Lead,Bi Bismuth,Po Polonium,At Astatine,Rn Radon,Fr Francium,Ra Radium,Ac Actinium,Th Thorium,"
    "Pa Protactinium,U Uranium,Np Neptunium,Pu Plutonium,Am Americium,Cm Curium,Bk Berkelium,Cf Californium,Es Einsteinium,Fm Fermium,"
    "Md Mendelevium,No Nobelium,Lr Lawrencium,Rf Rutherfordium,Db Dubnium,Sg Seaborgium,Bh Bohrium,Hs Hassium,Mt Meitnerium,Ds Darmstadtium,"
    "Rg Roentgenium,Cn Copernicium,Nh Nihonium,Fl Flerovium,Mc Moscovium,Lv Livermorium,Ts Tennessine,Og Oganesson"
)
SYMBOL: dict[str, str] = {}   # lower-case symbol or name -> symbol
NAME: dict[str, str] = {}     # symbol -> name
for z, pair in enumerate(ELEMENTS.split(","), start=1):
    sym, name = pair.split()
    SYMBOL[sym.lower()] = sym
    SYMBOL[name.lower()] = sym
    NAME[sym] = name
SYMBOL.update({"aluminum": "Al", "cesium": "Cs", "sulphur": "S"})

DECAY = {"A": "alpha", "B-": "beta-minus", "B+": "beta-plus", "EC": "electron capture", "EC+B+": "electron capture + beta-plus",
         "SF": "spontaneous fission", "IT": "isomeric transition", "N": "neutron emission", "P": "proton emission",
         "2B-": "double beta-minus", "B-N": "beta-delayed neutron", "ECP": "electron capture + proton"}
RAD = {"gamma": "g", "alpha": "a", "beta-": "bm", "beta+": "bp", "electron": "e", "x-ray": "x"}

mcp = FastMCP(
    "ornl-data",
    instructions=(
        "Tools for public nuclear data (IAEA LiveChart of Nuclides: half-lives, decay modes, decay radiation, isotopes "
        "of an element) and DOE research reports (OSTI.gov, Oak Ridge National Laboratory by default). "
        "Only state facts present in tool results, give units, and cite only the exact source URLs returned by the tools."
    ),
    host="0.0.0.0",
    port=int(os.environ.get("PORT", "8000")),
)

_cache: dict[str, tuple[float, Any]] = {}
_http = httpx.Client(headers=UA, timeout=30, follow_redirects=True)


def _get(url: str, params: dict[str, Any] | None = None, accept: str = "*/*") -> bytes:
    key = url + "?" + "&".join(f"{k}={v}" for k, v in sorted((params or {}).items()))
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < TTL:
        return hit[1]
    r = _http.get(url, params=params, headers={"Accept": accept})
    r.raise_for_status()
    _cache[key] = (time.time(), r.content)
    return r.content


def _iaea(params: dict[str, str]) -> list[dict[str, str]]:
    text = _get(IAEA_API, params).decode("utf-8", errors="replace")
    if not text.strip() or "," not in text.splitlines()[0]:   # IAEA answers a bare code (e.g. "0") for no data
        return []
    return list(csv.DictReader(io.StringIO(text)))


def _parse_nuclide(s: str) -> tuple[str, int] | None:
    """'Cf-252', 'californium-252', '252Cf', 'cf 252', 'U235' -> ('Cf', 252)."""
    t = s.strip().lower().replace("‑", "-")
    m = re.fullmatch(r"(\d{1,3})\s*-?\s*([a-z]+)", t) or None
    if m:
        a, el = int(m.group(1)), m.group(2)
    else:
        m = re.fullmatch(r"([a-z]+)\s*-?\s*(\d{1,3})", t)
        if not m:
            return None
        el, a = m.group(1), int(m.group(2))
    sym = SYMBOL.get(el)
    return (sym, a) if sym else None


def _num(v: str) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _half_life(r: dict[str, str]) -> dict[str, Any]:
    if r.get("half_life", "").upper() == "STABLE":
        return {"stable": True}
    return {"stable": False, "value": r.get("half_life"), "unit": r.get("unit_hl") or None,
            "uncertainty": r.get("unc_hl") or None, "seconds": _num(r.get("half_life_sec", ""))}


def _decays(r: dict[str, str]) -> list[dict[str, Any]]:
    out = []
    for i in (1, 2, 3):
        mode = r.get(f"decay_{i}")
        if mode:
            out.append({"mode": mode, "meaning": DECAY.get(mode, mode), "percent": _num(r.get(f"decay_{i}_%", ""))})
    return out


@mcp.tool()
def get_nuclide(nuclide: str) -> dict[str, Any]:
    """Ground-state nuclear data for one nuclide from the IAEA LiveChart of Nuclides:
    half-life, decay modes with branching percentages, spin/parity, natural abundance, mass.

    Args:
        nuclide: e.g. "Cf-252", "californium-252", "252Cf", "U-235", "Co-60", "Mo-99"
    """
    if re.search(r"\d\s*m$|^\s*\d+m[a-z]", nuclide.strip().lower()):
        return {"error": f"'{nuclide}' is a metastable (isomeric) state; this tool only covers ground states. "
                         "Do not substitute the ground-state value: say the isomer's data is not available from this tool."}
    p = _parse_nuclide(nuclide)
    if not p:
        return {"error": f"Could not parse nuclide '{nuclide}'. Use forms like 'Cf-252' or 'uranium-235'."}
    sym, a = p
    params = {"fields": "ground_states", "nuclides": f"{a}{sym.lower()}"}
    rows = _iaea(params)
    if not rows:
        return {"error": f"No IAEA data for {sym}-{a}.", "source": f"{IAEA_API}?fields=ground_states&nuclides={a}{sym.lower()}"}
    r = rows[0]
    return {
        "nuclide": f"{sym}-{a}", "element": NAME[sym], "Z": int(r["z"]), "N": int(r["n"]),
        "half_life": _half_life(r),
        "decay_modes": _decays(r),
        "spin_parity": r.get("jp") or None,
        "natural_abundance_percent": _num(r.get("abundance", "")),
        "atomic_mass_micro_u": _num(r.get("atomic_mass", "")),
        "binding_energy_per_nucleon_keV": _num(r.get("binding", "")),
        "source": f"{IAEA_API}?fields=ground_states&nuclides={a}{sym.lower()}",
    }


@mcp.tool()
def get_decay_radiation(nuclide: str, radiation: str = "gamma", limit: int = 10) -> dict[str, Any]:
    """Strongest decay radiation lines of a radioactive nuclide (IAEA): energies in keV and intensities in %.
    Useful for detection, shielding and medical/industrial use questions.

    Args:
        nuclide: e.g. "Co-60", "Cs-137", "Cf-252"
        radiation: "gamma" (default), "alpha", "beta-", "beta+", "electron" or "x-ray"
        limit: max number of lines, strongest first (default 10, max 30)
    """
    p = _parse_nuclide(nuclide)
    if not p:
        return {"error": f"Could not parse nuclide '{nuclide}'."}
    rt = RAD.get(radiation.strip().lower())
    if not rt:
        return {"error": f"Unknown radiation '{radiation}'", "known": sorted(RAD)}
    sym, a = p
    src = f"{IAEA_API}?fields=decay_rads&nuclides={a}{sym.lower()}&rad_types={rt}"
    rows = _iaea({"fields": "decay_rads", "nuclides": f"{a}{sym.lower()}", "rad_types": rt})
    rows = [r for r in rows if (_num(r.get("p_energy", "")) or 0) == 0]   # decays of the ground state only
    if not rows:
        return {"nuclide": f"{sym}-{a}", "radiation": radiation, "lines": [], "note": "No lines of this type in the IAEA data.", "source": src}
    energy_col = "energy" if rt in ("g", "x", "a") else ("mean_energy" if "mean_energy" in rows[0] else "energy")
    lines = [{"energy_keV": _num(r.get(energy_col, "")), "intensity_percent": _num(r.get("intensity", "")), "decay_mode": r.get("decay")}
             for r in rows]
    lines = [l for l in lines if l["energy_keV"] is not None]
    lines.sort(key=lambda l: l["intensity_percent"] or 0, reverse=True)
    return {"nuclide": f"{sym}-{a}", "radiation": radiation, "count": len(lines), "lines": lines[:max(1, min(limit, 30))],
            "energy_basis": "mean energy" if energy_col == "mean_energy" else "line energy", "source": src}


@mcp.tool()
def list_isotopes(element: str, min_half_life_seconds: float = 0, limit: int = 40) -> dict[str, Any]:
    """Every known isotope of an element (IAEA ground states), lightest first, with half-life and main decay mode.

    Args:
        element: element name or symbol, e.g. "californium", "Cf", "molybdenum"
        min_half_life_seconds: only isotopes at least this long-lived (stable ones always included); e.g. 86400 for >= 1 day
        limit: max isotopes returned (default 40)
    """
    sym = SYMBOL.get(element.strip().lower())
    if not sym:
        return {"error": f"Unknown element '{element}'."}
    rows = [r for r in _iaea({"fields": "ground_states", "nuclides": "all"}) if r.get("symbol") == sym]
    out = []
    for r in sorted(rows, key=lambda r: int(r["n"])):
        hl = _half_life(r)
        if not hl["stable"] and (hl.get("seconds") or 0) < min_half_life_seconds:
            continue
        d = _decays(r)
        out.append({"nuclide": f"{sym}-{int(r['z']) + int(r['n'])}", "half_life": hl,
                    "main_decay": d[0] if d else None, "natural_abundance_percent": _num(r.get("abundance", ""))})
    return {"element": NAME[sym], "symbol": sym, "count": len(out), "isotopes": out[:max(1, limit)],
            "source": f"{IAEA_API}?fields=ground_states&nuclides=all"}


def _osti_brief(rec: dict[str, Any]) -> dict[str, Any]:
    authors = [re.sub(r"\s*\[.*?\]|\s*\(ORCID.*?\)", "", a).strip() for a in rec.get("authors", [])]
    links = {l.get("rel"): l.get("href") for l in rec.get("links", [])}
    return {
        "osti_id": rec.get("osti_id"),
        "title": re.sub(r"<[^>]+>", "", rec.get("title", "")),
        "authors": authors[:5] + (["et al."] if len(authors) > 5 else []),
        "published": (rec.get("publication_date") or "")[:10],
        "type": rec.get("product_type"),
        "research_orgs": rec.get("research_orgs", [])[:3],
        "doi": rec.get("doi"),
        "url": OSTI_BIBLIO.format(id=rec.get("osti_id")),
        "fulltext": links.get("fulltext"),
    }


@mcp.tool()
def search_osti(query: str, ornl_only: bool = True, newest_first: bool = True, rows: int = 5,
                since_year: int | None = None) -> dict[str, Any]:
    """Search DOE research reports and papers on OSTI.gov. Defaults to Oak Ridge National Laboratory work, newest first.

    Args:
        query: keywords, e.g. "californium-252 HFIR", "isotope production", "molten salt reactor"
        ornl_only: only records with ORNL as a research organization (default true)
        newest_first: sort by publication date (default true); false sorts by relevance
        rows: number of records (default 5, max 20)
        since_year: optional, only records published in or after this year
    """
    params: dict[str, Any] = {"q": query, "rows": max(1, min(rows, 20))}
    if ornl_only:
        params["research_org"] = "ORNL"
    if newest_first:
        params["sort"] = "publication_date desc"
    if since_year:
        params["publication_date_start"] = f"01/01/{since_year}"
    data = json.loads(_get(OSTI_API, params, accept="application/json"))
    recs = [_osti_brief(r) for r in data]
    src = str(httpx.URL(OSTI_API, params=params))
    return {"query": query, "ornl_only": ornl_only, "count": len(recs), "records": recs, "source": src}


@mcp.tool()
def get_osti_record(osti_id: str) -> dict[str, Any]:
    """Full OSTI.gov record for one report: title, all authors, abstract, subjects, sponsor and links.

    Args:
        osti_id: the OSTI identifier, e.g. "17430479"
    """
    oid = re.sub(r"\D", "", str(osti_id))
    if not oid:
        return {"error": f"Invalid OSTI id '{osti_id}'."}
    try:
        data = json.loads(_get(f"{OSTI_API}/{oid}", accept="application/json"))
    except httpx.HTTPStatusError as e:
        return {"error": f"OSTI record {oid} not found (HTTP {e.response.status_code})."}
    if not data:
        return {"error": f"OSTI record {oid} not found."}
    rec = data[0]
    out = _osti_brief(rec)
    out["authors"] = [re.sub(r"\s*\[.*?\]|\s*\(ORCID.*?\)", "", a).strip() for a in rec.get("authors", [])]
    out["abstract"] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", rec.get("description", "") or "")).strip()[:2500] or None
    out["subjects"] = rec.get("subjects", [])[:10]
    out["sponsor_orgs"] = rec.get("sponsor_orgs", [])
    out["publisher"] = rec.get("publisher")
    out["source"] = out["url"]
    return out


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
