"""Karnataka reference data.

Station names, officer ranks, BNS sections and BNSS clock rules are real.
Case records generated from them are synthetic and always carry
data_source='synthetic'. See RESEARCH.md for the sourcing of every statute
reference in CLOCK_RULES and EVIDENCE_RULES.
"""

# --- Stations -------------------------------------------------------------
# code, name, name_kn, district, division, sanctioned, actual, lat, lon
#
# Strength figures are synthetic but calibrated to the Karnataka HC finding of
# roughly 25% vacancy in Bengaluru city policing (RESEARCH.md 2.1).

STATIONS = [
    ("ULS", "Ulsoor Gate", "ಅಲಸೂರು ಗೇಟ್", "Bengaluru City", "Central", 118, 88, 12.9784, 77.6408),
    ("CBP", "Cubbon Park", "ಕಬ್ಬನ್ ಪಾರ್ಕ್", "Bengaluru City", "Central", 104, 79, 12.9763, 77.5929),
    ("UPT", "Upparpet", "ಉಪ್ಪಾರಪೇಟೆ", "Bengaluru City", "Central", 132, 91, 12.9779, 77.5713),
    ("CKP", "Chickpet", "ಚಿಕ್ಕಪೇಟೆ", "Bengaluru City", "Central", 96, 64, 12.9698, 77.5766),
    ("JYN", "Jayanagar", "ಜಯನಗರ", "Bengaluru City", "South", 121, 97, 12.9250, 77.5938),
    ("BSK", "Banashankari", "ಬನಶಂಕರಿ", "Bengaluru City", "South", 128, 89, 12.9250, 77.5468),
    ("BSV", "Basavanagudi", "ಬಸವನಗುಡಿ", "Bengaluru City", "South", 110, 86, 12.9422, 77.5760),
    ("MDW", "Madiwala", "ಮಡಿವಾಳ", "Bengaluru City", "South-East", 139, 94, 12.9226, 77.6174),
    ("KRM", "Koramangala", "ಕೋರಮಂಗಲ", "Bengaluru City", "South-East", 117, 92, 12.9352, 77.6245),
    ("IND", "Indiranagar", "ಇಂದಿರಾನಗರ", "Bengaluru City", "East", 108, 83, 12.9784, 77.6408),
    ("WFD", "Whitefield", "ವೈಟ್‌ಫೀಲ್ಡ್", "Bengaluru City", "East", 145, 98, 12.9698, 77.7500),
    ("KRP", "K R Puram", "ಕೆ ಆರ್ ಪುರಂ", "Bengaluru City", "East", 126, 84, 13.0074, 77.6960),
    ("RJN", "Rajajinagar", "ರಾಜಾಜಿನಗರ", "Bengaluru City", "West", 113, 90, 12.9917, 77.5551),
    ("MLW", "Malleswaram", "ಮಲ್ಲೇಶ್ವರಂ", "Bengaluru City", "West", 102, 81, 13.0035, 77.5647),
    ("YLH", "Yelahanka", "ಯಲಹಂಕ", "Bengaluru City", "North", 134, 88, 13.1007, 77.5963),
    ("HBL", "Hebbal", "ಹೆಬ್ಬಾಳ", "Bengaluru City", "North", 119, 79, 13.0358, 77.5970),
    ("MYS", "Devaraja", "ದೇವರಾಜ", "Mysuru", "Mysuru City", 94, 71, 12.3072, 76.6497),
    ("MNG", "Mangaluru North", "ಮಂಗಳೂರು ಉತ್ತರ", "Dakshina Kannada", "Mangaluru City", 88, 66, 12.8703, 74.8431),
    ("HBD", "Hubballi Town", "ಹುಬ್ಬಳ್ಳಿ ಟೌನ್", "Dharwad", "Hubballi-Dharwad", 91, 68, 15.3647, 75.1240),
    ("BLG", "Belagavi City", "ಬೆಳಗಾವಿ ನಗರ", "Belagavi", "Belagavi", 86, 61, 15.8497, 74.4977),
    ("KLB", "Kalaburagi", "ಕಲಬುರಗಿ", "Kalaburagi", "Kalaburagi", 82, 54, 17.3297, 76.8343),
    ("BLR", "Ballari", "ಬಳ್ಳಾರಿ", "Ballari", "Ballari", 79, 52, 15.1394, 76.9214),
    ("TMK", "Tumakuru Town", "ತುಮಕೂರು ಟೌನ್", "Tumakuru", "Tumakuru", 77, 58, 13.3392, 77.1140),
    ("VJP", "Vijayapura", "ವಿಜಯಪುರ", "Vijayapura", "Vijayapura", 74, 49, 16.8302, 75.7100),
]

RANKS = [
    ("PC", 1, "Police Constable"),
    ("HC", 2, "Head Constable"),
    ("ASI", 3, "Assistant Sub-Inspector"),
    ("SI", 4, "Sub-Inspector"),
    ("PI", 5, "Police Inspector"),
    ("DySP", 6, "Deputy Superintendent of Police"),
    ("SP", 7, "Superintendent of Police"),
]

OFFICER_NAMES = [
    ("Ravikumar B N", "ರವಿಕುಮಾರ್ ಬಿ ಎನ್"), ("Shobha Hiremath", "ಶೋಭಾ ಹಿರೇಮಠ"),
    ("Manjunath Gowda", "ಮಂಜುನಾಥ್ ಗೌಡ"), ("Prakash Naik", "ಪ್ರಕಾಶ್ ನಾಯ್ಕ್"),
    ("Sunitha Rao", "ಸುನೀತಾ ರಾವ್"), ("Girish Patil", "ಗಿರೀಶ್ ಪಾಟೀಲ್"),
    ("Nagaraj Hegde", "ನಾಗರಾಜ್ ಹೆಗಡೆ"), ("Kavitha Shetty", "ಕವಿತಾ ಶೆಟ್ಟಿ"),
    ("Basavaraj Kulkarni", "ಬಸವರಾಜ್ ಕುಲಕರ್ಣಿ"), ("Anitha Devi", "ಅನಿತಾ ದೇವಿ"),
    ("Srinivas Murthy", "ಶ್ರೀನಿವಾಸ್ ಮೂರ್ತಿ"), ("Latha Kumari", "ಲತಾ ಕುಮಾರಿ"),
    ("Vishwanath Desai", "ವಿಶ್ವನಾಥ್ ದೇಸಾಯಿ"), ("Roopa Moudgil", "ರೂಪಾ ಮೌದ್ಗಿಲ್"),
    ("Chandrashekar M", "ಚಂದ್ರಶೇಖರ್ ಎಂ"), ("Pushpa Latha", "ಪುಷ್ಪಾ ಲತಾ"),
    ("Harish Kumar", "ಹರೀಶ್ ಕುಮಾರ್"), ("Savitha Bai", "ಸವಿತಾ ಬಾಯಿ"),
    ("Mahantesh Angadi", "ಮಹಾಂತೇಶ್ ಅಂಗಡಿ"), ("Deepa Chandran", "ದೀಪಾ ಚಂದ್ರನ್"),
]

# --- Statute --------------------------------------------------------------
# code, title, title_kn, max_years (99 = life/death), cognizable, class, special_act
#
# Bharatiya Nyaya Sanhita 2023 section numbers.

BNS_SECTIONS = [
    ("BNS 103", "Murder", "ಕೊಲೆ", 99, 1, "body", None),
    ("BNS 105", "Culpable homicide not amounting to murder", "ಕೊಲೆಯಲ್ಲದ ಮಾನವಹತ್ಯೆ", 10, 1, "body", None),
    ("BNS 109", "Attempt to murder", "ಕೊಲೆ ಯತ್ನ", 99, 1, "body", None),
    ("BNS 115", "Voluntarily causing hurt", "ಸ್ವಇಚ್ಛೆಯಿಂದ ಗಾಯಗೊಳಿಸುವಿಕೆ", 1, 0, "body", None),
    ("BNS 117", "Voluntarily causing grievous hurt", "ಗಂಭೀರ ಗಾಯ", 7, 1, "body", None),
    ("BNS 118", "Hurt by dangerous weapon", "ಅಪಾಯಕಾರಿ ಆಯುಧದಿಂದ ಗಾಯ", 10, 1, "body", None),
    ("BNS 137", "Kidnapping", "ಅಪಹರಣ", 7, 1, "body", None),
    ("BNS 140", "Kidnapping for ransom", "ಸುಲಿಗೆಗಾಗಿ ಅಪಹರಣ", 99, 1, "body", None),
    ("BNS 64", "Rape", "ಅತ್ಯಾಚಾರ", 99, 1, "women", None),
    ("BNS 65", "Rape on woman under sixteen years", "ಹದಿನಾರು ವರ್ಷದೊಳಗಿನ ಮಹಿಳೆಯ ಮೇಲೆ ಅತ್ಯಾಚಾರ", 99, 1, "women", None),
    ("BNS 70", "Gang rape", "ಸಾಮೂಹಿಕ ಅತ್ಯಾಚಾರ", 99, 1, "women", None),
    ("BNS 74", "Assault to outrage modesty of woman", "ಮಹಿಳೆಯ ಘನತೆಗೆ ಧಕ್ಕೆ", 5, 1, "women", None),
    ("BNS 75", "Sexual harassment", "ಲೈಂಗಿಕ ಕಿರುಕುಳ", 3, 1, "women", None),
    ("BNS 79", "Word or gesture to insult modesty", "ಘನತೆಗೆ ಅವಮಾನ", 3, 1, "women", None),
    ("BNS 80", "Dowry death", "ವರದಕ್ಷಿಣೆ ಸಾವು", 99, 1, "women", None),
    ("BNS 85", "Cruelty by husband or relatives", "ಪತಿ ಅಥವಾ ಸಂಬಂಧಿಕರಿಂದ ಕ್ರೌರ್ಯ", 3, 1, "women", None),
    ("BNS 303", "Theft", "ಕಳ್ಳತನ", 3, 1, "property", None),
    ("BNS 304", "Snatching", "ಕಸಿದುಕೊಳ್ಳುವಿಕೆ", 3, 1, "property", None),
    ("BNS 305", "Theft in dwelling house", "ವಾಸದ ಮನೆಯಲ್ಲಿ ಕಳ್ಳತನ", 7, 1, "property", None),
    ("BNS 309", "Robbery", "ದರೋಡೆ", 10, 1, "property", None),
    ("BNS 310", "Dacoity", "ಡಕಾಯಿತಿ", 99, 1, "property", None),
    ("BNS 316", "Criminal breach of trust", "ಕ್ರಿಮಿನಲ್ ನಂಬಿಕೆ ದ್ರೋಹ", 5, 1, "economic", None),
    ("BNS 318", "Cheating", "ವಂಚನೆ", 7, 1, "economic", None),
    ("BNS 324", "Mischief", "ಹಾನಿ", 5, 1, "property", None),
    ("BNS 331", "House trespass", "ಮನೆ ಅತಿಕ್ರಮಣ", 7, 1, "property", None),
    ("BNS 351", "Criminal intimidation", "ಕ್ರಿಮಿನಲ್ ಬೆದರಿಕೆ", 2, 1, "body", None),
    ("BNS 189", "Unlawful assembly", "ಕಾನೂನುಬಾಹಿರ ಸಭೆ", 2, 1, "public_order", None),
    ("BNS 191", "Rioting", "ಗಲಭೆ", 5, 1, "public_order", None),
    ("SC/ST(PoA) 3(1)", "Atrocity against SC/ST member", "ಪ.ಜಾ/ಪ.ಪಂ ಮೇಲಿನ ದೌರ್ಜನ್ಯ", 5, 1, "sc_st", "SC/ST (PoA) Act 1989"),
    ("SC/ST(PoA) 3(2)(v)", "Aggravated atrocity", "ಉಲ್ಬಣಗೊಂಡ ದೌರ್ಜನ್ಯ", 99, 1, "sc_st", "SC/ST (PoA) Act 1989"),
    ("POCSO 4", "Penetrative sexual assault on child", "ಮಗುವಿನ ಮೇಲೆ ಲೈಂಗಿಕ ದೌರ್ಜನ್ಯ", 99, 1, "women", "POCSO Act 2012"),
    ("POCSO 8", "Sexual assault on child", "ಮಗುವಿನ ಮೇಲೆ ಲೈಂಗಿಕ ಹಲ್ಲೆ", 5, 1, "women", "POCSO Act 2012"),
    ("NDPS 20", "Contravention re cannabis", "ಗಾಂಜಾ ಸಂಬಂಧಿತ ಉಲ್ಲಂಘನೆ", 10, 1, "narcotics", "NDPS Act 1985"),
    ("NDPS 21", "Contravention re manufactured drugs", "ತಯಾರಿಸಿದ ಮಾದಕ ವಸ್ತು ಉಲ್ಲಂಘನೆ", 10, 1, "narcotics", "NDPS Act 1985"),
    ("KMMCR 42", "Illegal mining of minor minerals", "ಅಕ್ರಮ ಗಣಿಗಾರಿಕೆ", 5, 1, "environment", "Karnataka Minor Mineral Concession Rules 1994"),
    ("KFA 24", "Forest land encroachment", "ಅರಣ್ಯ ಭೂಮಿ ಅತಿಕ್ರಮಣ", 3, 1, "environment", "Karnataka Forest Act 1963"),
]

# --- E1 clock rules -------------------------------------------------------
# Every offset and escalation ladder here is a data row, not code.
# `applies_when` is evaluated by engines/clock.py against a small, closed
# predicate vocabulary — it is NOT eval'd.
#
# code, statute, label, label_kn, trigger, days, applies_when,
# escalation, extension, in_force_from, notification_status, owner, note

CLOCK_RULES = [
    (
        "CHARGESHEET_90", "BNSS 187(3)",
        "Chargesheet — 90 day", "ಆರೋಪಪಟ್ಟಿ — ೯೦ ದಿನ",
        "arrest", 90, "max_punishment_years >= 10",
        "SHO@14,DySP@7,SP@3", "None. Absolute right to default bail on breach.",
        "2024-07-01", "in_force", "Legal Cell, DGP Office",
        "Computed from date of arrest, not FIR registration. Kerala HC: e-filing "
        "after 5pm on the last day is deemed filed the next working day.",
    ),
    (
        "CHARGESHEET_60", "BNSS 187(3)",
        "Chargesheet — 60 day", "ಆರೋಪಪಟ್ಟಿ — ೬೦ ದಿನ",
        "arrest", 60, "max_punishment_years < 10",
        "SHO@14,DySP@7,SP@3", "None. Absolute right to default bail on breach.",
        "2024-07-01", "in_force", "Legal Cell, DGP Office",
        "Offences with a 10-year maximum and no minimum fall here, per Kerala HC.",
    ),
    (
        "VICTIM_INTIMATION_90", "BNSS 193(3)",
        "Victim intimation", "ಸಂತ್ರಸ್ತರಿಗೆ ಮಾಹಿತಿ",
        "fir_registration", 90, "always",
        "SHO@14,DySP@7", "None.",
        "2024-07-01", "in_force", "Legal Cell, DGP Office",
        "Progress of investigation to be communicated to victim or informant, "
        "including by electronic means.",
    ),
    (
        "SEXUAL_OFFENCE_60", "BNSS 193(4)",
        "Investigation completion — sexual offence", "ತನಿಖೆ ಪೂರ್ಣಗೊಳಿಸುವಿಕೆ",
        "fir_registration", 60, "offence_class == women",
        "SHO@14,DySP@7,SP@3", "None.",
        "2024-07-01", "in_force", "Legal Cell, DGP Office",
        "Two months from recording of information for BNS 64-71 and POCSO matters.",
    ),
    (
        "PRELIM_ENQUIRY_14", "BNSS 173(3)",
        "Preliminary enquiry", "ಪ್ರಾಥಮಿಕ ವಿಚಾರಣೆ",
        "fir_registration", 14, "max_punishment_years >= 3 and max_punishment_years < 7",
        "SHO@5,DySP@2", "None.",
        "2024-07-01", "in_force", "Legal Cell, DGP Office",
        "Preliminary enquiry to determine whether a prima facie case exists.",
    ),
    (
        "FORENSIC_MEDICAL_7", "BNSS 184(6)",
        "Forensic medical report", "ವಿಧಿವಿಜ್ಞಾನ ವೈದ್ಯಕೀಯ ವರದಿ",
        "fir_registration", 7, "offence_class == women",
        "SHO@3,DySP@1", "None.",
        "2024-07-01", "in_force", "Legal Cell, DGP Office",
        "Registered medical practitioner to forward the report within seven days.",
    ),
    (
        "CHARGESHEET_COPIES_14", "BNSS 230",
        "Supply of chargesheet copies", "ಆರೋಪಪಟ್ಟಿ ಪ್ರತಿ ಪೂರೈಕೆ",
        "chargesheet_filed", 14, "always",
        "SHO@5", "None.",
        "2024-07-01", "in_force", "Legal Cell, DGP Office",
        "Copies to accused and victim within fourteen days of production or appearance.",
    ),
    (
        "FURTHER_INVESTIGATION_90", "BNSS 193(9)",
        "Further investigation cap", "ಹೆಚ್ಚಿನ ತನಿಖೆ ಮಿತಿ",
        "chargesheet_filed", 90, "always",
        "DySP@14,SP@7", "Extension only with leave of the Court.",
        "2024-07-01", "in_force", "Legal Cell, DGP Office",
        "Further investigation ordinarily to be completed within ninety days.",
    ),
    (
        # The rule that is NOT yet live. Rendered with its status visible.
        "FORENSIC_SCENE_VISIT", "BNSS 176(3)",
        "Forensic team scene visit", "ವಿಧಿವಿಜ್ಞಾನ ತಂಡದ ಸ್ಥಳ ಭೇಟಿ",
        "fir_registration", 3, "max_punishment_years >= 7",
        "SHO@1", "State Government may notify within five years of commencement.",
        None, "awaiting_state_notification", "Legal Cell, DGP Office",
        "Mandatory forensic visit for offences punishable with seven years or more. "
        "Takes effect from a date notified by the State Government within five years. "
        "Karnataka notification status not confirmed — see RESEARCH.md 2.2.",
    ),
]

# --- E2 evidence rules ----------------------------------------------------
# artefact, label, label_kn, statute, applies_when, in_force_from, status, owner, note

EVIDENCE_RULES = [
    ("SEIZURE_VIDEO", "Seizure videography", "ವಶಪಡಿಸಿಕೊಳ್ಳುವಿಕೆಯ ವೀಡಿಯೊ", "BNSS 105",
     "always", "2024-07-01", "in_force", "Legal Cell, DGP Office",
     "Search and seizure including panchnama and witness signatures to be recorded "
     "by audio-video electronic means."),
    ("PANCHNAMA", "Panchnama with witnesses", "ಪಂಚನಾಮೆ", "BNSS 105",
     "always", "2024-07-01", "in_force", "Legal Cell, DGP Office", None),
    ("FSL_REPORT", "FSL examination report", "ಎಫ್‌ಎಸ್‌ಎಲ್ ವರದಿ", "BNSS 176(3)",
     "max_punishment_years >= 7", "2024-07-01", "in_force", "FSL Directorate",
     "State FSL turnaround is currently 12-18 months for DNA and digital forensics."),
    ("MEDICAL_EXAM", "Medical examination report", "ವೈದ್ಯಕೀಯ ಪರೀಕ್ಷಾ ವರದಿ", "BNSS 184",
     "offence_class == women", "2024-07-01", "in_force", "Legal Cell, DGP Office", None),
    ("VICTIM_STATEMENT_164", "Statement before Magistrate", "ಮ್ಯಾಜಿಸ್ಟ್ರೇಟ್ ಮುಂದೆ ಹೇಳಿಕೆ", "BNSS 183",
     "offence_class == women", "2024-07-01", "in_force", "Legal Cell, DGP Office",
     "Recorded by Magistrate; audio-video recording required for specified offences."),
    ("SCENE_PHOTOGRAPHY", "Scene of crime photography", "ಅಪರಾಧ ಸ್ಥಳದ ಛಾಯಾಚಿತ್ರ", "BNSS 176(3)",
     "max_punishment_years >= 7", "2024-07-01", "in_force", "Legal Cell, DGP Office", None),
    ("WITNESS_STATEMENTS", "Witness statements", "ಸಾಕ್ಷಿ ಹೇಳಿಕೆಗಳು", "BNSS 180",
     "always", "2024-07-01", "in_force", "Legal Cell, DGP Office", None),
    ("CASTE_CERTIFICATE", "Caste certificate of victim", "ಜಾತಿ ಪ್ರಮಾಣಪತ್ರ", "SC/ST (PoA) Rules 1995 r.7",
     "offence_class == sc_st", "2024-07-01", "in_force", "Social Welfare Cell",
     "Investigation by an officer not below the rank of DySP is also required."),
    ("SPOT_MAHAZAR", "Spot mahazar", "ಸ್ಥಳ ಮಹಜರು", "BNSS 180",
     "always", "2024-07-01", "in_force", "Legal Cell, DGP Office", None),
    ("CHEMICAL_ANALYSIS", "Chemical analysis certificate", "ರಾಸಾಯನಿಕ ವಿಶ್ಲೇಷಣಾ ಪ್ರಮಾಣಪತ್ರ", "NDPS Act s.52A",
     "offence_class == narcotics", "2024-07-01", "in_force", "FSL Directorate", None),
    ("SURVEY_SKETCH", "Survey sketch of encroached area", "ಸಮೀಕ್ಷಾ ನಕ್ಷೆ", "Karnataka Land Revenue Act s.129",
     "offence_class == environment", "2024-07-01", "in_force", "Revenue Liaison Cell",
     "Satellite observation is a survey trigger only. The survey sketch is the evidence."),
]

# --- Modus operandi vocabulary, drives E3 linkage -------------------------

MO_TAGS = {
    "property": ["two_wheeler_used", "night_hours", "lock_broken", "grill_cut", "duplicate_key",
                 "gold_chain_target", "mobile_target", "shutter_lever", "accomplice_lookout"],
    "body": ["sharp_weapon", "blunt_weapon", "group_assault", "prior_dispute", "under_influence",
             "public_place", "night_hours"],
    "women": ["known_to_victim", "workplace", "public_transport", "digital_contact",
              "repeat_harassment", "domestic_setting"],
    "economic": ["forged_document", "otp_fraud", "fake_investment", "impersonation",
                 "digital_transfer", "shell_account"],
    "narcotics": ["courier_method", "concealed_vehicle", "peddler_network", "hostel_supply"],
    "sc_st": ["public_humiliation", "land_dispute", "wage_dispute", "prior_dispute"],
    "environment": ["night_hours", "heavy_machinery", "river_bed", "forest_boundary", "tipper_lorry"],
    "public_order": ["group_assault", "public_place", "prior_dispute"],
}

# --- Kannada complaint templates ------------------------------------------
# Plausible station-diary phrasing, not transliteration.

COMPLAINT_TEMPLATES = {
    "property": [
        ("The complainant states that on the night of {date}, unknown persons broke the lock of "
         "his premises at {locality} and committed theft of gold ornaments and cash.",
         "ದೂರುದಾರರು {date} ರಂದು ರಾತ್ರಿ ಅಪರಿಚಿತ ವ್ಯಕ್ತಿಗಳು {locality} ದಲ್ಲಿರುವ ತಮ್ಮ ಆವರಣದ ಬೀಗ ಮುರಿದು "
         "ಚಿನ್ನಾಭರಣ ಮತ್ತು ನಗದು ಕಳವು ಮಾಡಿರುತ್ತಾರೆ ಎಂದು ತಿಳಿಸಿರುತ್ತಾರೆ."),
        ("The complainant states that while she was walking near {locality}, two persons on a "
         "motorcycle snatched her gold chain and fled towards the main road.",
         "ದೂರುದಾರರು {locality} ಬಳಿ ನಡೆದುಕೊಂಡು ಹೋಗುತ್ತಿದ್ದಾಗ ಮೋಟಾರ್ ಸೈಕಲ್‌ನಲ್ಲಿ ಬಂದ ಇಬ್ಬರು "
         "ವ್ಯಕ್ತಿಗಳು ಚಿನ್ನದ ಸರವನ್ನು ಕಸಿದುಕೊಂಡು ಪರಾರಿಯಾಗಿರುತ್ತಾರೆ ಎಂದು ತಿಳಿಸಿರುತ್ತಾರೆ."),
    ],
    "body": [
        ("The complainant states that on {date} at {locality}, the accused persons assaulted him "
         "with a sharp weapon over a previous dispute causing grievous injuries.",
         "ದೂರುದಾರರು {date} ರಂದು {locality} ದಲ್ಲಿ ಹಿಂದಿನ ವ್ಯಾಜ್ಯದ ಕಾರಣ ಆರೋಪಿಗಳು ಹರಿತವಾದ ಆಯುಧದಿಂದ "
         "ಹಲ್ಲೆ ನಡೆಸಿ ಗಂಭೀರ ಗಾಯಗೊಳಿಸಿರುತ್ತಾರೆ ಎಂದು ತಿಳಿಸಿರುತ್ತಾರೆ."),
    ],
    "women": [
        ("The complainant states that the accused, known to her, repeatedly followed and made "
         "obscene gestures at {locality} despite objection.",
         "ದೂರುದಾರರು ತಮಗೆ ಪರಿಚಿತನಾದ ಆರೋಪಿಯು {locality} ದಲ್ಲಿ ಪದೇ ಪದೇ ಹಿಂಬಾಲಿಸಿ ಆಕ್ಷೇಪದ ನಡುವೆಯೂ "
         "ಅಶ್ಲೀಲ ಸನ್ನೆ ಮಾಡಿರುತ್ತಾನೆ ಎಂದು ತಿಳಿಸಿರುತ್ತಾರೆ."),
        ("The complainant states that her husband and in-laws subjected her to cruelty and "
         "harassment demanding additional dowry.",
         "ದೂರುದಾರರು ತಮ್ಮ ಪತಿ ಮತ್ತು ಅತ್ತೆ ಮಾವಂದಿರು ಹೆಚ್ಚುವರಿ ವರದಕ್ಷಿಣೆಗಾಗಿ ಕ್ರೌರ್ಯ ಮತ್ತು ಕಿರುಕುಳ "
         "ನೀಡಿರುತ್ತಾರೆ ಎಂದು ತಿಳಿಸಿರುತ್ತಾರೆ."),
    ],
    "economic": [
        ("The complainant states that an unknown caller impersonating a bank official obtained "
         "an OTP and transferred funds from his account.",
         "ದೂರುದಾರರು ಬ್ಯಾಂಕ್ ಅಧಿಕಾರಿ ಎಂದು ನಟಿಸಿದ ಅಪರಿಚಿತ ಕರೆದಾರನು ಒಟಿಪಿ ಪಡೆದು ತಮ್ಮ ಖಾತೆಯಿಂದ "
         "ಹಣ ವರ್ಗಾವಣೆ ಮಾಡಿರುತ್ತಾನೆ ಎಂದು ತಿಳಿಸಿರುತ್ತಾರೆ."),
    ],
    "narcotics": [
        ("On credible information, the accused was intercepted near {locality} and contraband "
         "was recovered from his possession in the presence of panchas.",
         "ವಿಶ್ವಾಸಾರ್ಹ ಮಾಹಿತಿಯ ಮೇರೆಗೆ ಆರೋಪಿಯನ್ನು {locality} ಬಳಿ ತಡೆದು ಪಂಚರ ಸಮ್ಮುಖದಲ್ಲಿ ಆತನ "
         "ವಶದಿಂದ ನಿಷೇಧಿತ ವಸ್ತು ವಶಪಡಿಸಿಕೊಳ್ಳಲಾಗಿದೆ."),
    ],
    "sc_st": [
        ("The complainant, a member of a Scheduled Caste, states that the accused abused him by "
         "caste name in public view at {locality} and obstructed his access to common land.",
         "ಪರಿಶಿಷ್ಟ ಜಾತಿಗೆ ಸೇರಿದ ದೂರುದಾರರು ಆರೋಪಿಯು {locality} ದಲ್ಲಿ ಸಾರ್ವಜನಿಕವಾಗಿ ಜಾತಿ ಹೆಸರಿನಿಂದ "
         "ನಿಂದಿಸಿ ಸಾಮಾನ್ಯ ಭೂಮಿಗೆ ಪ್ರವೇಶ ತಡೆದಿರುತ್ತಾನೆ ಎಂದು ತಿಳಿಸಿರುತ್ತಾರೆ."),
    ],
    "environment": [
        ("On inspection it was found that the accused had excavated sand from the river bed at "
         "{locality} using heavy machinery without any valid permit.",
         "ಪರಿಶೀಲನೆಯ ವೇಳೆ ಆರೋಪಿಯು {locality} ದ ನದಿ ಪಾತ್ರದಿಂದ ಯಾವುದೇ ಮಾನ್ಯ ಪರವಾನಗಿ ಇಲ್ಲದೆ ಭಾರೀ "
         "ಯಂತ್ರೋಪಕರಣ ಬಳಸಿ ಮರಳು ಗಣಿಗಾರಿಕೆ ಮಾಡಿರುವುದು ಕಂಡುಬಂದಿದೆ."),
    ],
    "public_order": [
        ("The complainant states that an unlawful assembly gathered at {locality} and members "
         "thereof pelted stones causing damage to public property.",
         "ದೂರುದಾರರು {locality} ದಲ್ಲಿ ಕಾನೂನುಬಾಹಿರ ಸಭೆ ಸೇರಿ ಅದರ ಸದಸ್ಯರು ಕಲ್ಲು ತೂರಾಟ ನಡೆಸಿ "
         "ಸಾರ್ವಜನಿಕ ಆಸ್ತಿಗೆ ಹಾನಿ ಮಾಡಿರುತ್ತಾರೆ ಎಂದು ತಿಳಿಸಿರುತ್ತಾರೆ."),
    ],
}

LOCALITIES = [
    "Ulsoor Lake Road", "Cubbon Park Gate", "Avenue Road", "Chickpet Main Road",
    "Jayanagar 4th Block", "Banashankari 2nd Stage", "Gandhi Bazaar", "Madiwala Market",
    "Koramangala 5th Block", "Indiranagar 100 Feet Road", "Whitefield Main Road",
    "K R Puram Railway Gate", "Rajajinagar 1st Block", "Malleswaram 8th Cross",
    "Yelahanka New Town", "Hebbal Flyover", "Sayyaji Rao Road", "Car Street",
    "Koppikar Road", "Camp Area", "Super Market", "Cowl Bazaar", "B H Road", "Station Road",
]
