import requests
import psycopg2
import socket
import time
import threading
from psycopg2 import sql, extras
from concurrent.futures import ThreadPoolExecutor, as_completed
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import math

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

db_config = {
    "host": "localhost",
    "database": "superset",
    "user": "superset",
    "password": "superset",
    "port": 5432,
}

base_url = "https://dhis.moh.gov.et/api/40/"
auth = ("publicdb", "Ba6i@Jr5")

TARGET_OU_NAMES = [
    "Gondar Town",
    "Central Gondar Zone",
]

TARGET_GROUPS = {
    "01 - Reproductive and Maternal Health",
    "04 - Child Health",
    "05 - Nutrition",
    "10 - Malaria",
}

PUBLIC_DNS_SERVERS = [
    "8.8.8.8",
    "8.8.4.4",
    "1.1.1.1",
    "1.0.0.1",
]

MAX_WORKERS = 20
REQUEST_TIMEOUT = 90  # seconds
BATCH_INSERT_SIZE = 1000

# Ethiopian month to numerical mapping
ETHIOPIAN_MONTH_MAP = {
   "Meskerem": "/01",
    "Tikemet": "/02",
    "Hidar": "/03",
    "Tahesas": "/04",
    "Tir": "/05",
    "Yekatit": "/06",
    "Megabit": "/07",
    "Miazia": "/08",
    "Ginbot": "/09",
    "Sene": "/10",
    "Hamle": "/11",
    "Nehase": "/12"
}

# -----------------------------------------------------------------------------
# Helper functions
# -----------------------------------------------------------------------------

def create_session() -> requests.Session:
    """Return a Session with retries & connection pooling enabled."""
    retry_strategy = Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy, pool_connections=100, pool_maxsize=100)
    session = requests.Session()
    session.mount("https://", adapter)
    return session


def custom_resolve(host: str) -> str:
    """Try to resolve a DNS name using public resolvers (UDP) before falling back."""
    for dns_server in PUBLIC_DNS_SERVERS:
        try:
            resolver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            resolver.sendto(f"{host}\n".encode(), (dns_server, 53))
            resolver.settimeout(2)
            data, _ = resolver.recvfrom(1024)
            return data.decode().strip()
        except Exception:
            continue
    return socket.gethostbyname(host)


def convert_ethiopian_period(period_str: str) -> str:
    """Convert Ethiopian month names to numerical representation"""
    parts = period_str.split()
    if not parts:
        return period_str
    
    month_part = parts[0]
    year_part = parts[-1] if len(parts) > 1 else ""
    
    if month_part in ETHIOPIAN_MONTH_MAP:
        return    year_part + ETHIOPIAN_MONTH_MAP[month_part]
    return period_str


# -----------------------------------------------------------------------------
# Database helpers
# -----------------------------------------------------------------------------

def setup_database(conn: psycopg2.extensions.connection) -> None:
    """Drop & recreate the target table with the new schema (incl. period & value)."""
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS dhis2_mch_indicators;")
        cur.execute(
            """
            CREATE TABLE dhis2_mch_indicators (
                region             TEXT,
                zone               TEXT,
                woreda             TEXT,
                health_center      TEXT,
                health_post        TEXT,
                region_id          TEXT,
                zone_id            TEXT,
                woreda_id          TEXT,
                health_center_id   TEXT,
                health_post_id     TEXT,
                indicators_group   TEXT,
                indicators         TEXT,
                indicators_id      TEXT,
                period             TEXT,
                value              NUMERIC,
                ownership          TEXT
            )
            """
        )
        conn.commit()
    print("✅ Database table structure updated")


# -----------------------------------------------------------------------------
# DHIS2 – Indicator metadata
# -----------------------------------------------------------------------------

def get_all_indicators() -> list[tuple[str, str, str]]:
    """Return list of (group_name, indicator_id, indicator_name)."""
    indicators: list[tuple[str, str, str]] = []
    session = create_session()

    # Pull indicator groups
    try:
        groups_resp = session.get(
            f"{base_url}indicatorGroups",
            params={"fields": "id,name", "paging": "false"},
            auth=auth,
            timeout=30,
        )
        groups_resp.raise_for_status()
    except Exception as exc:
        print(f"❌ Failed to fetch indicator groups: {exc}")
        return []

    normalized_targets = {g.lower() for g in TARGET_GROUPS}
    target_group_ids: dict[str, str] = {}

    for group in groups_resp.json().get("indicatorGroups", []):
        name = group.get("name", "")
        if name.lower() in normalized_targets:
            target_group_ids[group["id"]] = name
            print(f"🔍 Found target group: {name} (ID: {group['id']})")

    if not target_group_ids:
        print("❌ No target groups found in DHIS2!")
        return []

    # For each target group, pull its indicators (paginated)
    for group_id, group_name in target_group_ids.items():
        page = 1
        while True:
            params = {
                "fields": "indicators[id,name]",
                "page": page,
                "pageSize": 100,
            }
            grp_resp = session.get(
                f"{base_url}indicatorGroups/{group_id}",
                params=params,
                auth=auth,
                timeout=30,
            )
            grp_resp.raise_for_status()
            data = grp_resp.json()
            inds = data.get("indicators", [])
            print(f"📊 {group_name}: page {page} -> {len(inds)} indicators")

            for ind in inds:
                indicators.append((group_name, ind["id"], ind["name"]))

            pager = data.get("pager")
            if pager and pager.get("page", 1) < pager.get("pageCount", 1):
                page += 1
            else:
                break

    print(f"✅ Total indicators fetched: {len(indicators)}")
    return indicators


# -----------------------------------------------------------------------------
# DHIS2 – Org‑unit hierarchy helpers
# -----------------------------------------------------------------------------

def get_leaf_ous() -> list[dict]:
    """Return list of leaf organisation units + their full path (level 2‑6)."""
    session = create_session()
    try:
        resp = session.get(
            f"{base_url}organisationUnits",
            params={"level": 2, "fields": "id,name,children[id,name]", "paging": "false"},
            auth=auth,
            timeout=30,
        )
        resp.raise_for_status()
    except Exception as exc:
        print(f"❌ Failed to fetch top-level OUs: {exc}")
        return []

    # Find Amhara region (level 2)
    root = next(
        (ou for ou in resp.json()["organisationUnits"] if "amhara" in ou.get("name", "").lower()),
        None,
    )
    if not root:
        print("❌ Amhara region not found in DHIS2!")
        return []

    # Select target zone(s) & town(s) (level 3)
    targets = [child for child in root.get("children", []) if child.get("name") in TARGET_OU_NAMES]
    if not targets:
        print("❌ Target zones/towns not found under Amhara!")
        return []

    leaf_ous: list[dict] = []

    def recurse(parent_ou: dict, current_path: list[dict]):
        """Depth‑first traversal until level 6 or leaf."""
        try:
            child_sess = create_session()
            r = child_sess.get(
                f"{base_url}organisationUnits/{parent_ou['id']}",
                params={"fields": "children[id,name]", "paging": "false"},
                auth=auth,
                timeout=30,
            )
            r.raise_for_status()
            children = r.json().get("children", [])
        except Exception as exc:
            print(f"⚠️ Failed children fetch for OU {parent_ou['id']}: {exc}")
            children = []

        new_path = current_path + [{"id": parent_ou["id"], "name": parent_ou["name"], "level": len(current_path) + 2}]

        if not children:
            leaf_ous.append({"id": parent_ou["id"], "name": parent_ou["name"], "path": new_path})
        else:
            for ch in children:
                recurse(ch, new_path)

    # Start DFS for each target zone/town
    for zone in targets:
        print(f"🌳 Traversing OU subtree: {zone['name']}")
        recurse(zone, [{"id": root["id"], "name": root["name"], "level": 2}])

    print(f"📦 Leaf OUs collected: {len(leaf_ous)}")
    return leaf_ous


# -----------------------------------------------------------------------------
# OU hierarchy → tuple of fields helper
# -----------------------------------------------------------------------------

def get_ou_hierarchy_fields(ou_path: list[dict]) -> tuple:
    """Return a 10‑element tuple aligning with the first 10 columns."""
    # Extract names and IDs for each level
    region = next((p['name'] for p in ou_path if p.get('level') == 2), None)
    region_id = next((p['id'] for p in ou_path if p.get('level') == 2), None)
    
    zone = next((p['name'] for p in ou_path if p.get('level') == 3), None)
    zone_id = next((p['id'] for p in ou_path if p.get('level') == 3), None)
    
    # Initialize fields
    woreda = None
    woreda_id = None
    health_center = None
    health_center_id = None
    health_post = None
    health_post_id = None

    leaf = ou_path[-1]
    leaf_level = leaf.get('level')
    
    # Special handling for Gondar Town
    if zone == "Gondar Town":
        if leaf_level == 4:
            # Level 4 in Gondar Town is health center
            health_center = leaf['name']
            health_center_id = leaf['id']
        elif leaf_level == 5:
            # Level 5 in Gondar Town is health post
            health_post = leaf['name']
            health_post_id = leaf['id']
            # Parent at level 4 is health center
            parent = next((p for p in ou_path if p.get('level') == 4), None)
            if parent:
                health_center = parent['name']
                health_center_id = parent['id']
    else:
        # Default handling for other zones
        if leaf_level == 4:
            # Woreda-level leaf (no children) → store as health_center
            health_center = leaf['name']
            health_center_id = leaf['id']
        elif leaf_level == 5:
            # Health center → store as health_center
            health_center = leaf['name']
            health_center_id = leaf['id']
            # Parent woreda exists → store as woreda
            woreda_node = next((p for p in ou_path if p.get('level') == 4), None)
            if woreda_node:
                woreda = woreda_node['name']
                woreda_id = woreda_node['id']
        elif leaf_level == 6:
            # Health post → store as health_post
            health_post = leaf['name']
            health_post_id = leaf['id']
            # Parent health center exists → store as health_center
            health_center_node = next((p for p in ou_path if p.get('level') == 5), None)
            if health_center_node:
                health_center = health_center_node['name']
                health_center_id = health_center_node['id']
            # Grandparent woreda exists → store as woreda
            woreda_node = next((p for p in ou_path if p.get('level') == 4), None)
            if woreda_node:
                woreda = woreda_node['name']
                woreda_id = woreda_node['id']
    
    return (
        region,
        zone,
        woreda,
        health_center,
        health_post,
        region_id,
        zone_id,
        woreda_id,
        health_center_id,
        health_post_id,
    )


# -----------------------------------------------------------------------------
# Ownership fetching
# -----------------------------------------------------------------------------

def get_ownership(health_center_id: str) -> str:
    """Determine ownership type based on health_center_id"""
    if not health_center_id:
        return "Private"
    
    try:
        session = create_session()
        url = f"{base_url}orgUnitAnalytics?ou={health_center_id}&ougs=qxGrmOo1l71&columns=qxGrmOo1l71"
        response = session.get(url, auth=auth, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        rows = data.get("rows", [])
        if not rows:
            return "Private"
        
        # Get the first row (should be the only one)
        row = rows[0]
        
        # Check each ownership column
        if row[1] and str(row[1]).strip():
            return "OGA"
        if row[2] and str(row[2]).strip():
            return "Public"
        if row[3] and str(row[3]).strip():
            return "Private"
        if row[4] and str(row[4]).strip():
            return "NGO"
        
        return "Private"
    except Exception as e:
        print(f"⚠️ Ownership fetch failed for {health_center_id}: {e}")
        return "Private"


# -----------------------------------------------------------------------------
# Analytics fetch → insert rows
# -----------------------------------------------------------------------------

def process_ou(ou_entry: dict, indicators: list[tuple[str, str, str]], conn_params: dict, ownership_cache: dict, lock: threading.Lock) -> int:
    """Fetch analytics for one OU + all indicators; insert rows; return #rows inserted."""

    conn = psycopg2.connect(**conn_params)
    cur = conn.cursor()
    hierarchy_tuple = get_ou_hierarchy_fields(ou_entry["path"])
    ou_id = ou_entry["id"]
    ou_name = ou_entry["name"]
    
    # Extract health_center_id from hierarchy tuple (index 8)
    health_center_id = hierarchy_tuple[8]
    
    # Get ownership from cache or fetch it
    with lock:
        if health_center_id in ownership_cache:
            ownership = ownership_cache[health_center_id]
        else:
            ownership = get_ownership(health_center_id)
            ownership_cache[health_center_id] = ownership

    session = create_session()
    batch_records: list[tuple] = []
    total_inserted = 0

    for group, indicator_id, indicator_name in indicators:
        try:
            url = (
                f"{base_url}analytics"
                f"?dimension=dx:{indicator_id}"
                f"&dimension=pe:LAST_12_MONTHS"
                f"&filter=ou:{ou_id}"
                f"&displayProperty=NAME&includeNumDen=false&skipMeta=false&skipData=false"
            )

            resp = session.get(url, auth=auth, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            data = resp.json()

            # Get metadata for period names
            meta = data.get("metaData", {})
            items = meta.get("items", {})
            periods = meta.get("dimensions", {}).get("pe", [])
            
            # Create period name lookup
            period_lookup = {}
            for period_id in periods:
                period_name = items.get(period_id, {}).get("name", period_id)
                # Convert Ethiopian month to numerical format
                converted_period = convert_ethiopian_period(period_name)
                period_lookup[period_id] = converted_period

            # Extract values
            period_values: dict[str, float] = {}
            for row in data.get("rows", []):
                if len(row) > 2:
                    period_id = row[1]
                    try:
                        period_values[period_id] = float(row[2])
                    except (ValueError, TypeError):
                        period_values[period_id] = 0.0

            # Create records for all periods
            for period_id in periods:
                value = period_values.get(period_id, 0.0)
                record = hierarchy_tuple + (
                    group,
                    indicator_name,
                    indicator_id,
                    period_lookup[period_id],  # Use converted period
                    value,
                    ownership,  # Add ownership
                )
                batch_records.append(record)

                if len(batch_records) >= BATCH_INSERT_SIZE:
                    extras.execute_values(
                        cur,
                        "INSERT INTO dhis2_mch_indicators VALUES %s",
                        batch_records,
                        template=None,
                        page_size=BATCH_INSERT_SIZE,
                    )
                    conn.commit()
                    total_inserted += len(batch_records)
                    batch_records.clear()

        except Exception as exc:
            print(f"⚠️ Analytics fetch failed (OU={ou_id}, IND={indicator_id}): {exc}")
            continue

    # Flush remainder
    if batch_records:
        extras.execute_values(
            cur,
            "INSERT INTO dhis2_mch_indicators VALUES %s",
            batch_records,
            template=None,
            page_size=BATCH_INSERT_SIZE,
        )
        conn.commit()
        total_inserted += len(batch_records)

    cur.close()
    conn.close()
    return total_inserted


# -----------------------------------------------------------------------------
# Main orchestration
# -----------------------------------------------------------------------------

def main() -> None:
    # 1. (Re)create table
    conn = psycopg2.connect(**db_config)
    setup_database(conn)
    conn.close()

    # 2. Resolve domain once (warm‑up DNS)
    try:
        custom_resolve("dhis.moh.gov.et")
    except Exception:
        print("⚠️ Initial DNS resolution failed – continuing…")

    # 3. Metadata look‑ups
    leaf_ous = get_leaf_ous()
    if not leaf_ous:
        print("❌ No leaf OUs → aborting")
        return

    indicators = get_all_indicators()
    if not indicators:
        print("❌ No indicators → aborting")
        return

    print(f"🏥 Facilities       : {len(leaf_ous)}")
    print(f"📊 Indicators       : {len(indicators)}")
    print("--------------------------------------------------")

    # Create ownership cache and lock for thread safety
    ownership_cache = {}
    ownership_lock = threading.Lock()

    # 4. Thread‑pool processing per OU
    start = time.time()
    total_rows = 0
    completed = 0

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(process_ou, ou, indicators, db_config, ownership_cache, ownership_lock): ou for ou in leaf_ous}
        for fut in as_completed(futures):
            ou = futures[fut]
            try:
                inserted = fut.result()
                total_rows += inserted
            except Exception as exc:
                print(f"❌ OU processing failed for {ou['id']}: {exc}")
                inserted = 0
            completed += 1

            # Progress log every 30s or 10% facilities
            elapsed = time.time() - start
            if elapsed == 0:
                elapsed = 0.001
            rate = completed / elapsed
            remaining = len(leaf_ous) - completed
            eta = remaining / rate if rate > 0 else float("inf")

            if completed % 10 == 0 or time.time() - start < 1:
                print(
                    f"⏱️ {completed}/{len(leaf_ous)} facilities ({completed/len(leaf_ous)*100:.1f}%) – "
                    f"rows: {total_rows} – ETA: {eta/60:.1f} min"
                )

    duration = time.time() - start
    print("==================================================")
    print(f"🎉 Finished in {duration/60:.1f} minutes – rows inserted: {total_rows}")


if __name__ == "__main__":
    main()