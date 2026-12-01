"""The ~90-gene demo expression panel.

The panel combines the 24 curated genes from the original OncoMap map with
additional realistic cancer/biology genes, so the classifier works on a
meaningful feature space. All expression values in this project are synthetic
demo data (see app/synthetic.py) — never real TCGA measurements.
"""

from app.cohorts import GENE_NOTES, GENE_ROLES

EXTRA_GENES = [
    "MYC", "CDKN2A", "SMAD4", "CTNNB1", "NF1", "KEAP1", "NFE2L2", "ATM",
    "CHEK2", "PALB2", "RAD51", "MLH1", "MSH2", "POLE", "POLD1", "FGFR3",
    "HRAS", "NRAS", "IDH1", "TERT", "NOTCH1", "JAK2", "FLT3", "NPM1",
    "DNMT3A", "TET2", "ASXL1", "EZH2", "KMT2D", "ARID1A", "SMARCA4",
    "CDH1", "GATA3", "RUNX1", "WT1", "NF2", "TSC1", "TSC2", "MTOR",
    "PIK3R1", "AKT1", "MAP2K1", "MAPK1", "ERBB3", "MET", "RET", "ROS1",
    "NTRK1", "CCND1", "CDK6", "MDM4", "H3F3A", "SMARCB1", "DICER1",
    "SF3B1", "U2AF1", "SRSF2", "KDM6A", "EP300", "CREBBP", "FAT1",
    "CASP8", "NSD1", "FBXW7", "SOX9", "TCF7L2",
]

# Curated genes first (in cohort order), then the rest alphabetically.
_CURATED_ORDER = [
    "EGFR", "KRAS", "ALK", "STK11", "TP53",
    "BRCA1", "BRCA2", "ESR1", "ERBB2", "PIK3CA",
    "APC", "BRAF", "VHL", "PBRM1", "SETD2", "BAP1",
    "AR", "FOXA1", "PTEN", "SPOP", "RB1", "ATRX", "MDM2", "CDK4",
]

GENES: list[str] = sorted(set(_CURATED_ORDER) | set(EXTRA_GENES))
GENE_SET = set(GENES)


def gene_info(symbol: str) -> dict | None:
    """Full lookup record for a gene symbol, or None if not in the panel."""
    symbol = symbol.upper()
    if symbol not in GENE_SET:
        return None
    from app.cohorts import cohorts_for_gene

    cohorts = cohorts_for_gene(symbol)
    note = GENE_NOTES.get(symbol)
    if note is None and cohorts:
        note = cohorts[0]["role"]
    if note is None:
        note = "Cancer-associated gene included in the demo expression panel."
    return {
        "symbol": symbol,
        "note": note,
        "curated": symbol in GENE_ROLES,
        "cohorts": cohorts,
    }


def search_genes(query: str) -> list[str]:
    """Case-insensitive substring search over the panel."""
    q = query.strip().upper()
    if not q:
        return GENES
    return [g for g in GENES if q in g]
