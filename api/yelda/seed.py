"""Synthetic KSP-shaped seed data.

10,000 FIRs. Deterministic (fixed RNG seed) so the demo is identical on every
machine and every run.

Three things are deliberately engineered rather than random, because a demo
against uniformly healthy data finds nothing worth showing:

  * a realistic section distribution — property crime dominates, as it does in
    the real NCRB tables, so aggregate answers look plausible to a KSP officer;
  * injected evidence gaps concentrated in the offence classes where Karnataka
    actually loses cases (crimes against women, SC/ST atrocities);
  * a cohort of cases sitting 1-6 days from a statutory breach, so the Breach
    Horizon has something on it and the escalation ladder fires.

Every row carries data_source='synthetic'. The API surfaces it and the UI is
required to render it.
"""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta

from . import reference as ref
from .db import DB_PATH, connect, init_schema
from .engines.clock import (
    applicable_rules,
    effective_deadline,
    state_for,
    statutory_deadline,
)

SEED = 20260726
FIR_COUNT = 10_000
NOW = datetime(2026, 7, 26, 11, 0, 0)

# Section weights. Property crime dominates the register, sexual offences and
# atrocities are a smaller share of volume but carry the heaviest clocks — which
# is exactly why they are where cases are lost.
SECTION_WEIGHTS = {
    "BNS 303": 150, "BNS 305": 70, "BNS 304": 55, "BNS 309": 30, "BNS 310": 6,
    "BNS 331": 28, "BNS 324": 34,
    "BNS 115": 90, "BNS 117": 42, "BNS 118": 20, "BNS 351": 46,
    "BNS 103": 9, "BNS 105": 6, "BNS 109": 12, "BNS 137": 14, "BNS 140": 3,
    "BNS 85": 62, "BNS 74": 48, "BNS 75": 26, "BNS 79": 18, "BNS 80": 8,
    "BNS 64": 16, "BNS 65": 5, "BNS 70": 3,
    "BNS 318": 58, "BNS 316": 22,
    "BNS 189": 14, "BNS 191": 11,
    "SC/ST(PoA) 3(1)": 24, "SC/ST(PoA) 3(2)(v)": 7,
    "POCSO 4": 9, "POCSO 8": 12,
    "NDPS 20": 17, "NDPS 21": 8,
    "KMMCR 42": 13, "KFA 24": 9,
}

# Probability an artefact required by statute is actually on file, by class.
# Calibrated so the demo reproduces the shape of the problem: the classes with
# the worst conviction rates have the worst artefact completeness.
ARTEFACT_PRESENT_P = {
    "women": 0.55,
    "sc_st": 0.48,
    "body": 0.72,
    "property": 0.78,
    "economic": 0.70,
    "narcotics": 0.83,
    "environment": 0.61,
    "public_order": 0.74,
}


def _sha(*parts: object) -> str:
    return hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()


def _iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat()


def seed(db_path=None, fir_count: int = FIR_COUNT, verbose: bool = True) -> None:
    path = db_path or DB_PATH
    if hasattr(path, "exists") and path.exists():
        path.unlink()
    conn = connect(path)
    init_schema(conn)
    rng = random.Random(SEED)

    # --- reference tables -------------------------------------------------
    for i, (code, name, name_kn, district, division, sanc, act, lat, lon) in enumerate(
        ref.STATIONS, start=1
    ):
        conn.execute(
            "INSERT INTO station VALUES (?,?,?,?,?,?,?,?,?,?)",
            (i, code, name, name_kn, district, division, sanc, act, lat, lon),
        )

    officers: list[tuple[int, int, int]] = []  # (id, station_id, rank_order)
    oid = 0
    for st_id in range(1, len(ref.STATIONS) + 1):
        st_code = ref.STATIONS[st_id - 1][0]
        # One SP per district-ish, a DySP, a few PI/SI who carry investigations.
        roster = [("SP", 7)] if st_id % 6 == 1 else []
        roster += [("DySP", 6), ("PI", 5), ("PI", 5), ("SI", 4), ("SI", 4), ("SI", 4), ("ASI", 3)]
        for rank, rank_order in roster:
            oid += 1
            name, name_kn = ref.OFFICER_NAMES[oid % len(ref.OFFICER_NAMES)]
            conn.execute(
                "INSERT INTO officer VALUES (?,?,?,?,?,?,?)",
                (oid, f"KSP-{st_code}-{2000 + oid}", name, name_kn, rank, rank_order, st_id),
            )
            officers.append((oid, st_id, rank_order))

    for row in ref.BNS_SECTIONS:
        conn.execute("INSERT INTO bns_section VALUES (?,?,?,?,?,?,?)", row)

    for i, r in enumerate(ref.CLOCK_RULES, start=1):
        (code, statute, label, label_kn, trigger, days, applies, ladder,
         extension, in_force, status, owner, note) = r
        conn.execute(
            "INSERT INTO clock_rule VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (i, code, 1, statute, label, label_kn, trigger, days, applies,
             ladder, extension, in_force, status, owner, note),
        )

    for i, r in enumerate(ref.EVIDENCE_RULES, start=1):
        artefact, label, label_kn, statute, applies, in_force, status, owner, note = r
        conn.execute(
            "INSERT INTO evidence_rule VALUES (?,?,?,?,?,?,?,?,?,?)",
            (i, artefact, label, label_kn, statute, applies, in_force, status, owner, note),
        )
    conn.commit()

    clock_rules = [dict(r) for r in conn.execute("SELECT * FROM clock_rule").fetchall()]
    evidence_rules = [dict(r) for r in conn.execute("SELECT * FROM evidence_rule").fetchall()]
    sections = {s[0]: s for s in ref.BNS_SECTIONS}

    weighted_codes = [c for c, w in SECTION_WEIGHTS.items() for _ in range(w)]

    # --- FIRs -------------------------------------------------------------
    # Registration dates spread over 14 months back from NOW, with a tail of
    # recent cases so live clocks exist.
    fir_rows, section_rows, party_rows = [], [], []
    artefact_rows, clock_rows = [], []
    fir_meta: list[dict] = []
    artefact_id = 0

    for fid in range(1, fir_count + 1):
        st_id = rng.randint(1, len(ref.STATIONS))
        st = ref.STATIONS[st_id - 1]
        station_officers = [o for o in officers if o[1] == st_id and o[2] in (3, 4, 5)]
        io_id = rng.choice(station_officers)[0]

        primary = rng.choice(weighted_codes)
        _, _, _, max_years, cognizable, offence_class, special_act = sections[primary]

        # 30% of cases carry a second section from the same class.
        codes = [primary]
        if rng.random() < 0.30:
            same_class = [c for c, s in sections.items()
                          if s[5] == offence_class and c != primary]
            if same_class:
                codes.append(rng.choice(same_class))

        # Skew registration recent enough that live clocks exist.
        age_days = int(rng.triangular(0, 430, 30))
        registered = NOW - timedelta(days=age_days, hours=rng.randint(0, 23))
        occurrence = registered - timedelta(hours=rng.randint(1, 96))

        year = registered.year
        seq = fid % 9999 or 1
        fir_number = f"{seq:04d}/{year}"
        # Guarantee uniqueness without losing the realistic format.
        fir_number = f"{st[0]}-{seq:04d}/{year}"

        mo_pool = ref.MO_TAGS.get(offence_class, ["prior_dispute"])
        mo = ",".join(rng.sample(mo_pool, min(len(mo_pool), rng.randint(1, 3))))

        template_pool = ref.COMPLAINT_TEMPLATES.get(
            offence_class, ref.COMPLAINT_TEMPLATES["property"]
        )
        en, kn = rng.choice(template_pool)
        locality = rng.choice(ref.LOCALITIES)
        datestr = registered.strftime("%d-%m-%Y")
        complaint = en.format(date=datestr, locality=locality)
        complaint_kn = kn.format(date=datestr, locality=locality)

        # Status. Older cases progress; a slice stays under investigation past
        # its deadline, which is the population the Breach Horizon exists for.
        if age_days > 300:
            status = rng.choices(
                ["disposed", "trial", "chargesheeted", "under_investigation"],
                weights=[28, 34, 26, 12],
            )[0]
        elif age_days > 120:
            status = rng.choices(
                ["trial", "chargesheeted", "under_investigation", "closed_b"],
                weights=[18, 40, 34, 8],
            )[0]
        else:
            status = rng.choices(
                ["under_investigation", "chargesheeted"], weights=[82, 18]
            )[0]

        disposal, disposed_at = None, None
        if status == "disposed":
            # Reproduces the documented Karnataka pattern: acquittal dominates,
            # and is worst in the classes with the worst artefact completeness.
            conviction_p = {"women": 0.06, "sc_st": 0.04}.get(offence_class, 0.19)
            disposal = "convicted" if rng.random() < conviction_p else "acquitted"
            disposed_at = _iso(registered + timedelta(days=rng.randint(240, 400)))

        lat = st[7] + rng.uniform(-0.035, 0.035)
        lon = st[8] + rng.uniform(-0.035, 0.035)

        fir_rows.append((
            fid, fir_number, st_id, _iso(registered), _iso(occurrence),
            complaint, complaint_kn, io_id, status, disposal, disposed_at,
            mo, lat, lon, "synthetic",
        ))
        for c in codes:
            section_rows.append((fid, c))

        # --- parties ------------------------------------------------------
        arrested_at = None
        n_accused = rng.choices([1, 2, 3], weights=[70, 22, 8])[0]
        for a in range(1, n_accused + 1):
            # Not every accused is arrested. No arrest, no S.187 clock.
            is_arrested = rng.random() < (0.62 if max_years >= 7 else 0.34)
            arr = None
            if is_arrested:
                arr_dt = registered + timedelta(days=rng.randint(0, 21))
                if arr_dt < NOW:
                    arr = _iso(arr_dt)
                    if arrested_at is None or arr < arrested_at:
                        arrested_at = arr
            party_rows.append((
                None, fid, "accused", f"A-{a}",
                rng.choice(["18-25", "26-35", "36-45", "46-60", "60+"]),
                rng.choices(["M", "F"], weights=[86, 14])[0],
                arr, "judicial" if arr else "not_arrested",
            ))
        victim_gender = "F" if offence_class == "women" else rng.choice(["M", "F"])
        party_rows.append((
            None, fid, "victim", "V-1",
            rng.choice(["0-17", "18-25", "26-35", "36-45", "46-60"]),
            victim_gender, None, None,
        ))

        # --- evidence artefacts ------------------------------------------
        facts = {
            "max_punishment_years": max_years,
            "offence_class": offence_class,
            "is_cognizable": cognizable,
            "special_act": special_act,
        }
        from .engines.clock import evaluate_predicate

        present_p = ARTEFACT_PRESENT_P[offence_class]
        # Very fresh cases legitimately lack artefacts; do not score them as gaps
        # caused by neglect. Age-taper the presence probability.
        if age_days < 7:
            present_p *= 0.45
        for erule in evidence_rules:
            if erule["notification_status"] != "in_force":
                continue
            if not evaluate_predicate(erule["applies_when"], facts):
                continue
            if rng.random() < present_p:
                artefact_id += 1
                collected = registered + timedelta(days=rng.randint(0, min(age_days + 1, 45)))
                artefact_rows.append((
                    artefact_id, fid, erule["artefact_code"], _iso(collected), io_id,
                    _sha(fid, erule["artefact_code"]), None,
                ))

        # --- clocks -------------------------------------------------------
        events: dict[str, datetime | None] = {
            "fir_registration": registered,
            "arrest": datetime.fromisoformat(arrested_at) if arrested_at else None,
            "chargesheet_filed": None,
        }
        if status in ("chargesheeted", "trial", "disposed"):
            events["chargesheet_filed"] = registered + timedelta(days=rng.randint(20, 110))

        satisfied_map = {
            "CHARGESHEET_60": events["chargesheet_filed"],
            "CHARGESHEET_90": events["chargesheet_filed"],
        }

        for rule in applicable_rules(clock_rules, facts):
            trig = events.get(rule["trigger_event"])
            if trig is None or trig > NOW:
                continue
            due = statutory_deadline(trig, rule["offset_days"])
            eff = effective_deadline(trig, rule["offset_days"])
            sat = satisfied_map.get(rule["code"])
            # Other clocks are satisfied at a plausible rate.
            if sat is None and rng.random() < 0.38:
                sat = trig + timedelta(days=rng.randint(1, max(rule["offset_days"], 2)))
            if sat is not None and sat > NOW:
                sat = None
            st_val = state_for(eff, NOW, sat)
            clock_rows.append((
                None, fid, rule["id"], _iso(trig), _iso(due), _iso(eff),
                _iso(sat) if sat else None, st_val,
            ))

        fir_meta.append({
            "id": fid, "station_id": st_id, "offence_class": offence_class,
            "mo": set(mo.split(",")), "registered": registered, "primary": primary,
        })

        if verbose and fid % 2000 == 0:
            print(f"  generated {fid:,} FIRs")

    conn.executemany(
        "INSERT INTO fir VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", fir_rows
    )
    conn.executemany("INSERT INTO fir_section VALUES (?,?)", section_rows)
    conn.executemany("INSERT INTO party VALUES (?,?,?,?,?,?,?,?)", party_rows)
    conn.executemany("INSERT INTO evidence_artefact VALUES (?,?,?,?,?,?,?)", artefact_rows)
    conn.executemany("INSERT INTO clock_instance VALUES (?,?,?,?,?,?,?,?)", clock_rows)
    conn.commit()

    # --- E3 linkage edges -------------------------------------------------
    # Cases link to cases. Never people. Edges are generated from shared modus
    # operandi within a locality and time window, which is what an officer can
    # actually verify — and every edge carries the sentence that justifies it.
    link_rows = []
    by_bucket: dict[tuple, list[dict]] = {}
    for m in fir_meta:
        key = (m["station_id"], m["offence_class"], m["registered"].isocalendar()[1] // 3)
        by_bucket.setdefault(key, []).append(m)

    for bucket in by_bucket.values():
        if len(bucket) < 2:
            continue
        for i in range(len(bucket)):
            for j in range(i + 1, min(i + 7, len(bucket))):
                a, b = bucket[i], bucket[j]
                shared = a["mo"] & b["mo"]
                if len(shared) < 2:
                    continue
                gap = abs((a["registered"] - b["registered"]).days)
                if gap > 45:
                    continue
                weight = round(min(0.95, 0.35 + 0.18 * len(shared) - 0.004 * gap), 3)
                lo, hi = (a, b) if a["id"] < b["id"] else (b, a)
                link_rows.append((
                    None, lo["id"], hi["id"], "mo_similarity", weight,
                    f"Shares {len(shared)} modus operandi markers "
                    f"({', '.join(sorted(shared))}) within {gap} days at the same station.",
                ))

    rng.shuffle(link_rows)
    link_rows = link_rows[:14_000]
    conn.executemany("INSERT INTO fir_link VALUES (?,?,?,?,?,?)", link_rows)
    conn.commit()

    # --- satellite fixtures ----------------------------------------------
    env_firs = [m for m in fir_meta if m["offence_class"] == "environment"][:40]
    sat_rows = []
    for k, m in enumerate(env_firs, start=1):
        acq = m["registered"] + timedelta(days=rng.randint(3, 30))
        sensor = rng.choice(["Sentinel-2 MSI", "Sentinel-1 SAR", "NISAR S-SAR", "Landsat 9 OLI-2"])
        change = "material_removed" if m["primary"] == "KMMCR 42" else "material_added"
        sat_rows.append((
            k, m["id"], sensor, _iso(acq), "fixture",
            _sha("sat", m["id"], sensor), rng.choice([10.0, 20.0, 6.0, 30.0]),
            change, round(rng.uniform(800, 24_000), 1),
            "75.10,15.30,75.14,15.34",
            "Corroborative — survey trigger, not evidence.", "synthetic",
        ))
    conn.executemany(
        "INSERT INTO satellite_observation VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", sat_rows
    )
    conn.commit()

    _seed_population(conn, rng, verbose)
    _seed_financial(conn, rng, verbose)

    if verbose:
        _report(conn)
    conn.close()


def _seed_financial(conn, rng, verbose: bool) -> None:
    """Synthetic financial accounts and transactions with injected motifs.

    Attached only to economic-offence-class cases. Every motif the detector can
    find is deliberately planted in exactly one case so the demo has real
    findings; the rest is background noise so the detector has to discriminate.
    """
    from .engines.financial import seed_thresholds
    seed_thresholds(conn)

    econ = [m["id"] for m in conn.execute(
        """SELECT DISTINCT f.id FROM fir f JOIN fir_section fs ON fs.fir_id=f.id
           JOIN bns_section s ON s.code=fs.section_code
           WHERE s.offence_class='economic' LIMIT 60""").fetchall()]
    if not econ:
        return

    acc_id, txn_id = 0, 0
    accounts, txns = [], []

    def mk_account(fir_id, kind, reason=None):
        nonlocal acc_id
        acc_id += 1
        accounts.append((acc_id, f"ACC-{acc_id:04d}", fir_id, kind, reason, "synthetic"))
        return acc_id

    def mk_txn(a, b, amt, when, ch="upi"):
        nonlocal txn_id
        txn_id += 1
        txns.append((txn_id, a, b, round(amt, 2), when.replace(microsecond=0).isoformat(),
                     ch, "synthetic"))

    base = NOW - timedelta(days=40)

    # Case 0: fan-in (mule collection) — 6 sources into one hub.
    hub = mk_account(econ[0], "mule_suspect", "receives from many")
    for i in range(6):
        src = mk_account(econ[0], "savings")
        mk_txn(src, hub, rng.uniform(18000, 45000), base + timedelta(hours=i*6))

    # Case 1: layering chain — 4 hops of similar value.
    if len(econ) > 1:
        chain = [mk_account(econ[1], "current") for _ in range(5)]
        amt = 95000
        for i in range(4):
            mk_txn(chain[i], chain[i+1], amt, base + timedelta(days=1, hours=i*4))
            amt *= 0.93

    # Case 2: cycle — money returns to origin.
    if len(econ) > 2:
        ring = [mk_account(econ[2], "wallet") for _ in range(4)]
        for i in range(4):
            mk_txn(ring[i], ring[(i+1) % 4], 60000, base + timedelta(days=2, hours=i*3))

    # Case 3: pass-through — in and straight out.
    if len(econ) > 3:
        thru = mk_account(econ[3], "savings", "rapid pass-through")
        payer = mk_account(econ[3], "current")
        payee = mk_account(econ[3], "current")
        t0 = base + timedelta(days=3)
        mk_txn(payer, thru, 200000, t0)
        mk_txn(thru, payee, 195000, t0 + timedelta(hours=5))

    # Background noise: benign 1-2 txn accounts on other economic cases.
    for fir_id in econ[4:]:
        a = mk_account(fir_id, "savings")
        b = mk_account(fir_id, "current")
        mk_txn(a, b, rng.uniform(5000, 30000), base + timedelta(days=rng.randint(0, 30)))

    conn.executemany("INSERT INTO financial_account VALUES (?,?,?,?,?,?)", accounts)
    conn.executemany("INSERT INTO financial_txn VALUES (?,?,?,?,?,?,?)", txns)
    conn.commit()
    if verbose:
        print(f"    financial accounts  {len(accounts):>8,}")
        print(f"    financial txns      {len(txns):>8,}")


def _seed_population(conn, rng, verbose: bool) -> None:
    """Modelled residential population per 500m cell.

    SYNTHETIC. Shaped like GHS-POP R2023A and WorldPop Global 2 but ingested
    from neither — see DECISIONS.md D-26. The structure that matters is:

      * density decays from a station centroid, as settlement actually does;
      * urban stations carry more built-up surface than district ones;
      * the two model estimates DISAGREE, with divergence deliberately larger
        in low-density and rapidly-changing cells, which is where the published
        literature says gridded population is least reliable.

    That last property is the point. A demo where two population models agree
    everywhere teaches the wrong lesson about what this data is.
    """
    from .population import (
        CELL_DEGREES, DEFAULT_ERROR_BAND_PCT, DIVERGENCE_THRESHOLD_PCT,
        classify_urbanisation,
    )

    rows = []
    cid = 0
    for st_id, st in enumerate(ref.STATIONS, start=1):
        _, _, _, district, _, _, _, lat0, lon0 = st
        is_metro = district == "Bengaluru City"
        # ~7x7 cells of 500m around each station centroid.
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                lat = round((lat0 + dy * CELL_DEGREES) / CELL_DEGREES) * CELL_DEGREES
                lon = round((lon0 + dx * CELL_DEGREES) / CELL_DEGREES) * CELL_DEGREES
                dist = (dx * dx + dy * dy) ** 0.5

                peak = 4200 if is_metro else 1600
                density = peak * (2.718 ** (-0.42 * dist))
                true_pop = max(25.0, density * rng.uniform(0.72, 1.28))

                # Divergence grows as density falls: gridded population is least
                # reliable exactly where there is least of it.
                spread = 0.06 + 0.30 * (1.0 - min(true_pop / peak, 1.0))
                a = true_pop * rng.uniform(1 - spread, 1 + spread)
                b = true_pop * rng.uniform(1 - spread, 1 + spread)
                mean = (a + b) / 2.0
                divergence = 100.0 * abs(a - b) / mean if mean > 0 else 0.0
                confidence = "low" if divergence > DIVERGENCE_THRESHOLD_PCT else "high"
                # A low-confidence cell carries a wider band, not just a label.
                band = DEFAULT_ERROR_BAND_PCT * (1.6 if confidence == "low" else 1.0)

                built = min(250_000.0, mean * rng.uniform(22, 42))
                growth = rng.choice([1.0, 1.05, 1.12, 1.45, 1.9]) if is_metro \
                    else rng.choice([1.0, 1.02, 1.08, 1.6])
                built_prev = built / growth

                cid += 1
                rows.append((
                    cid, lat, lon, 500, st_id,
                    round(a, 1), round(b, 1), round(mean, 1),
                    round(divergence, 2), confidence, round(band, 1),
                    round(built, 1), round(built_prev, 1),
                    2015 if built_prev > 40_000 else 2025,
                    classify_urbanisation(built, built_prev),
                    2025, "synthetic",
                ))

    conn.executemany(
        "INSERT OR REPLACE INTO population_cell VALUES "
        "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    if verbose:
        low = sum(1 for r in rows if r[9] == "low")
        print(f"    population cells    {len(rows):>8,}  ({low} low-confidence)")


def _report(conn) -> None:
    def scalar(sql: str):
        return conn.execute(sql).fetchone()[0]

    print("\n  seeded")
    print(f"    stations            {scalar('SELECT COUNT(*) FROM station'):>8,}")
    print(f"    officers            {scalar('SELECT COUNT(*) FROM officer'):>8,}")
    print(f"    FIRs                {scalar('SELECT COUNT(*) FROM fir'):>8,}")
    print(f"    parties             {scalar('SELECT COUNT(*) FROM party'):>8,}")
    print(f"    evidence artefacts  {scalar('SELECT COUNT(*) FROM evidence_artefact'):>8,}")
    print(f"    clock instances     {scalar('SELECT COUNT(*) FROM clock_instance'):>8,}")
    print(f"    case links          {scalar('SELECT COUNT(*) FROM fir_link'):>8,}")
    print(f"    satellite obs       {scalar('SELECT COUNT(*) FROM satellite_observation'):>8,}")
    print("\n  clock states")
    for row in conn.execute(
        "SELECT state, COUNT(*) c FROM clock_instance GROUP BY state ORDER BY c DESC"
    ):
        print(f"    {row['state']:<20}{row['c']:>8,}")
    breach_30 = scalar(
        "SELECT COUNT(DISTINCT fir_id) FROM clock_instance "
        "WHERE state IN ('urgent','watch') AND satisfied_at IS NULL"
    )
    print(f"\n  cases with a live deadline inside 14 days: {breach_30:,}")
    print(f"  database: {DB_PATH}")


if __name__ == "__main__":
    print("YELDA — seeding synthetic KSP-shaped data")
    seed()
