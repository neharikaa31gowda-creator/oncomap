"""Cohort metadata and the curated gene-to-cohort map.

The six cohorts and their marker genes are the curated educational map from
the original OncoMap project (NeetaMCavalay777/oncomap), which this project
rebuilds and extends. Marker lists are a small educational index, not a
comprehensive or clinically reviewed reference.
"""

COHORTS = [
    {
        "id": "BRCA",
        "name": "Breast cancer",
        "tcga_name": "Breast invasive carcinoma (TCGA-BRCA)",
        "organ": "Breast tissue",
        "color": "#f17ca7",
        "site": "Breast",
        "description": (
            "Breast invasive carcinoma. Frequently studied subtypes include "
            "hormone-receptor-positive, HER2-positive and triple-negative disease."
        ),
        "markers": ["BRCA1", "BRCA2", "ESR1", "ERBB2", "PIK3CA"],
    },
    {
        "id": "KIRC",
        "name": "Kidney cancer",
        "tcga_name": "Kidney renal clear cell carcinoma (TCGA-KIRC)",
        "organ": "Kidneys",
        "color": "#ffc36e",
        "site": "Kidney",
        "description": (
            "Clear cell renal cell carcinoma, the most common type of kidney "
            "cancer, frequently driven by VHL-pathway alterations."
        ),
        "markers": ["VHL", "PBRM1", "SETD2", "BAP1", "TP53"],
    },
    {
        "id": "COAD",
        "name": "Colon cancer",
        "tcga_name": "Colon adenocarcinoma (TCGA-COAD)",
        "organ": "Colon",
        "color": "#b69aff",
        "site": "Colon",
        "description": (
            "Colon adenocarcinoma. Common drivers include APC, KRAS and BRAF, "
            "with mismatch-repair deficiency in a subset of tumours."
        ),
        "markers": ["APC", "KRAS", "BRAF", "TP53", "PIK3CA"],
    },
    {
        "id": "LUAD",
        "name": "Lung cancer",
        "tcga_name": "Lung adenocarcinoma (TCGA-LUAD)",
        "organ": "Lungs",
        "color": "#52d4e8",
        "site": "Lung",
        "description": (
            "Lung adenocarcinoma. Actionable drivers such as EGFR and ALK are "
            "a major focus of targeted-therapy research."
        ),
        "markers": ["EGFR", "KRAS", "ALK", "STK11", "TP53"],
    },
    {
        "id": "PRAD",
        "name": "Prostate cancer",
        "tcga_name": "Prostate adenocarcinoma (TCGA-PRAD)",
        "organ": "Prostate",
        "color": "#78dfb5",
        "site": "Prostate",
        "description": (
            "Prostate adenocarcinoma, driven in many cases by androgen-receptor "
            "signalling and PTEN loss."
        ),
        "markers": ["AR", "FOXA1", "PTEN", "SPOP", "TP53"],
    },
    {
        "id": "SARC",
        "name": "Sarcoma",
        "tcga_name": "Sarcoma (TCGA-SARC)",
        "organ": "Soft tissue / bone",
        "color": "#edaa78",
        "site": "Soft tissue / bone",
        "description": (
            "Sarcoma — a diverse group of cancers of soft tissue and bone, "
            "often with complex genomic rearrangements."
        ),
        "markers": ["TP53", "RB1", "ATRX", "MDM2", "CDK4"],
    },
]

COHORT_IDS = [c["id"] for c in COHORTS]
COHORT_BY_ID = {c["id"]: c for c in COHORTS}

# Gene -> {cohort_id: role note}. Curated educational associations.
GENE_ROLES = {
    "EGFR": {"LUAD": "Receptor tyrosine kinase; activating mutations are a classic LUAD driver."},
    "KRAS": {
        "LUAD": "Oncogene; a frequent driver in lung adenocarcinoma.",
        "COAD": "Oncogene; a frequent driver in colon adenocarcinoma.",
    },
    "ALK": {"LUAD": "Receptor tyrosine kinase; ALK fusions define a LUAD subtype."},
    "STK11": {"LUAD": "Tumour suppressor; loss is common in LUAD and linked to immune evasion."},
    "TP53": {
        "LUAD": "Tumour suppressor; the most commonly mutated gene across cancers.",
        "COAD": "Tumour suppressor; late event in the adenoma-to-carcinoma sequence.",
        "KIRC": "Tumour suppressor; mutated in a subset of clear-cell kidney cancers.",
        "PRAD": "Tumour suppressor; loss is associated with aggressive prostate cancer.",
        "SARC": "Tumour suppressor; frequently altered in sarcomas.",
    },
    "BRCA1": {"BRCA": "DNA-repair gene; germline mutations strongly raise breast cancer risk."},
    "BRCA2": {"BRCA": "DNA-repair gene; germline mutations strongly raise breast cancer risk."},
    "ESR1": {"BRCA": "Oestrogen receptor alpha; defines hormone-receptor-positive breast cancer."},
    "ERBB2": {"BRCA": "HER2 receptor; amplification defines HER2-positive breast cancer."},
    "PIK3CA": {
        "BRCA": "PI3K catalytic subunit; frequently mutated in breast cancer.",
        "COAD": "PI3K catalytic subunit; mutated in a subset of colon cancers.",
    },
    "APC": {"COAD": "Tumour suppressor; loss is the classic initiating event in colon cancer."},
    "BRAF": {"COAD": "Kinase; V600E mutations occur in a subset of colon cancers."},
    "VHL": {"KIRC": "Tumour suppressor; loss is the hallmark of clear-cell kidney cancer."},
    "PBRM1": {"KIRC": "Chromatin-remodelling gene; frequently mutated in clear-cell kidney cancer."},
    "SETD2": {"KIRC": "Histone methyltransferase; mutated in a subset of kidney cancers."},
    "BAP1": {"KIRC": "Deubiquitinase and tumour suppressor in kidney cancer."},
    "AR": {"PRAD": "Androgen receptor; the central driver of prostate cancer growth."},
    "FOXA1": {"PRAD": "Pioneer transcription factor in prostate lineage and AR signalling."},
    "PTEN": {"PRAD": "Tumour suppressor; loss activates PI3K signalling in prostate cancer."},
    "SPOP": {"PRAD": "Ubiquitin-ligase adaptor; mutations define a molecular subtype of prostate cancer."},
    "RB1": {"SARC": "Tumour suppressor and cell-cycle gatekeeper, altered in sarcomas."},
    "ATRX": {"SARC": "Chromatin remodeler; loss is linked to alternative telomere lengthening."},
    "MDM2": {"SARC": "Negative regulator of TP53; amplification is common in liposarcoma."},
    "CDK4": {"SARC": "Cell-cycle kinase; amplification co-occurs with MDM2 in sarcomas."},
}

# Short plain-language notes for well-known panel genes beyond the curated map.
GENE_NOTES = {
    "MYC": "Transcription factor and oncogene amplified in many cancers.",
    "CDKN2A": "Tumour suppressor encoding p16/p14; cell-cycle control.",
    "SMAD4": "TGF-beta pathway tumour suppressor, often lost in GI cancers.",
    "CTNNB1": "Beta-catenin; Wnt signalling effector mutated in several cancers.",
    "NF1": "Tumour suppressor; negative regulator of RAS signalling.",
    "KEAP1": "Regulator of the NRF2 oxidative-stress response.",
    "NFE2L2": "NRF2 transcription factor; oxidative-stress and drug-resistance gene.",
    "ATM": "DNA-damage response kinase; germline risk gene.",
    "CHEK2": "DNA-damage checkpoint kinase; germline risk gene.",
    "PALB2": "DNA-repair gene; partner of BRCA2.",
    "MLH1": "Mismatch-repair gene; loss causes microsatellite instability.",
    "MSH2": "Mismatch-repair gene; loss causes microsatellite instability.",
    "POLE": "DNA polymerase epsilon; proofreading mutations cause hypermutation.",
    "FGFR3": "Receptor tyrosine kinase altered in bladder and other cancers.",
    "IDH1": "Metabolic enzyme; mutations define glioma and leukaemia subtypes.",
    "TERT": "Telomerase reverse transcriptase; promoter mutations reactivate telomerase.",
    "NOTCH1": "Signalling receptor with context-dependent oncogenic/tumour-suppressor roles.",
    "JAK2": "Kinase central to cytokine signalling and myeloid neoplasms.",
    "FLT3": "Receptor tyrosine kinase frequently mutated in acute leukaemia.",
    "DNMT3A": "DNA methyltransferase; epigenetic regulator mutated in leukaemia.",
    "TET2": "Epigenetic regulator of DNA demethylation.",
    "EZH2": "Histone methyltransferase; Polycomb repressive complex component.",
    "KMT2D": "Histone methyltransferase frequently mutated in lymphoma.",
    "ARID1A": "SWI/SNF chromatin-remodelling complex subunit.",
    "SMARCA4": "SWI/SNF ATPase; tumour suppressor in several cancers.",
    "CDH1": "E-cadherin; cell-adhesion tumour suppressor.",
    "GATA3": "Transcription factor important in breast lineage.",
    "RUNX1": "Transcription factor frequently altered in leukaemia.",
    "MTOR": "Central growth-signalling kinase; target of rapamycin drugs.",
    "AKT1": "PI3K-pathway kinase promoting cell survival.",
    "MAP2K1": "MEK1; MAPK signalling cascade kinase.",
    "MET": "Receptor tyrosine kinase; MET amplification/exon-14 skipping in lung cancer.",
    "RET": "Receptor tyrosine kinase; fusions targetable in lung and thyroid cancer.",
    "ROS1": "Receptor tyrosine kinase; fusions targetable in lung cancer.",
    "NTRK1": "Neurotrophic receptor kinase; fusions are tumour-agnostic drug targets.",
    "CCND1": "Cyclin D1; cell-cycle driver frequently amplified.",
    "CDK6": "Cell-cycle kinase; target of CDK4/6 inhibitors.",
    "MDM4": "TP53 regulator related to MDM2.",
    "DICER1": "MicroRNA-processing enzyme; germline tumour-predisposition gene.",
    "SF3B1": "Splicing factor frequently mutated in myeloid and other cancers.",
    "U2AF1": "Splicing factor mutated in myeloid neoplasms.",
    "SRSF2": "Splicing factor mutated in myeloid neoplasms.",
    "KDM6A": "Histone demethylase; tumour suppressor in bladder cancer.",
    "EP300": "Histone acetyltransferase and transcriptional co-activator.",
    "CREBBP": "Histone acetyltransferase frequently mutated in lymphoma.",
    "FAT1": "Atypical cadherin and tumour suppressor.",
    "CASP8": "Apoptosis initiator caspase.",
    "FBXW7": "Ubiquitin-ligase component; tumour suppressor targeting oncoproteins.",
    "SOX9": "Transcription factor involved in lineage and stemness.",
    "TCF7L2": "Wnt-pathway transcription factor.",
    "HRAS": "RAS-family oncogene.",
    "NRAS": "RAS-family oncogene, frequently mutated in melanoma and leukaemia.",
    "PIK3R1": "PI3K regulatory subunit.",
    "ERBB3": "HER3 receptor; PI3K-pathway signalling partner.",
    "MAPK1": "ERK2; MAPK signalling effector.",
    "TSC1": "Tuberous sclerosis complex tumour suppressor.",
    "TSC2": "Tuberous sclerosis complex tumour suppressor.",
    "WT1": "Transcription factor and tumour suppressor in kidney development.",
    "NF2": "Tumour suppressor; loss causes schwannomas and meningiomas.",
    "SMARCB1": "SWI/SNF complex subunit; loss defines rhabdoid tumours.",
    "H3F3A": "Histone H3.3; mutations define paediatric glioma subtypes.",
}


def cohorts_for_gene(symbol: str) -> list[dict]:
    """Return the cohorts a gene is curatedly linked to, with role notes."""
    symbol = symbol.upper()
    roles = GENE_ROLES.get(symbol, {})
    out = []
    for cohort_id, role in roles.items():
        cohort = COHORT_BY_ID[cohort_id]
        out.append(
            {
                "cohort_id": cohort_id,
                "cohort_name": cohort["name"],
                "organ": cohort["organ"],
                "color": cohort["color"],
                "role": role,
            }
        )
    return out
