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

# Database configuration
db_config = {
    "host": "localhost",
    "database": "superset",
    "user": "superset",
    "password": "superset",
    "port": 5432
}

# API configurations
base_url = "https://dhis.moh.gov.et/api/"
auth = ("publicdb", "Ba6i@Jr5")
TARGET_OU_NAMES = ["Gondar Town", "Central Gondar Zone"]

# DNS configuration
PUBLIC_DNS_SERVERS = ["8.8.8.8", "8.8.4.4", "1.1.1.1", "1.0.0.1"]

# Performance tuning parameters
MAX_WORKERS = 20
ELEMENT_CHUNK_SIZE = 50
REQUEST_TIMEOUT = 90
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

def create_session():
    retry_strategy = Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )
    adapter = HTTPAdapter(max_retries=retry_strategy, pool_connections=100, pool_maxsize=100)
    session = requests.Session()
    session.mount("https://", adapter)
    return session

def custom_resolve(host):
    for dns_server in PUBLIC_DNS_SERVERS:
        try:
            resolver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            resolver.sendto(f"{host}\n".encode(), (dns_server, 53))
            resolver.settimeout(2)
            data, _ = resolver.recvfrom(1024)
            return data.decode().strip()
        except:
            continue
    return socket.gethostbyname(host)

def setup_database(conn):
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS dhis2_mch_dataElements;")
        cur.execute("""
            CREATE TABLE dhis2_mch_dataElements (
                region TEXT,
                zone TEXT,
                woreda TEXT,
                health_center TEXT,
                health_post TEXT,
                region_id TEXT,
                zone_id TEXT,
                woreda_id TEXT,
                health_center_id TEXT,
                health_post_id TEXT,
                data_element_group TEXT,
                data_element TEXT,
                detail TEXT,
                period TEXT,
                value FLOAT,
                data_completeness INTEGER,
                ownership TEXT
            )
        """)
        conn.commit()

def get_all_data_elements():
    target_groups = {
        "01 - Reproductive and Maternal Health",
        "04 - Neonatal and Child Health",
        "05 - Nutrition",
        "10 - Malaria Prevention and Control"
    }
    elements = []

    try:
        session = create_session()
        groups_response = session.get(
            f"{base_url}dataElementGroups",
            params={"fields": "id,name", "paging": "false"},
            auth=auth, timeout=30
        )
        groups_response.raise_for_status()

        target_group_ids = {}
        for group in groups_response.json().get('dataElementGroups', []):
            if group.get('name') in target_groups:
                target_group_ids[group['id']] = group['name']
                print(f"🔍 Found target group: {group['name']} (ID: {group['id']})")

        if not target_group_ids:
            print("❌ No target groups found!")
            return []

        for group_id, group_name in target_group_ids.items():
            page = 1
            while True:
                params = {
                    "fields": "dataElements[id,name]",
                    "page": page,
                    "pageSize": 100
                }
                group_response = session.get(
                    f"{base_url}dataElementGroups/{group_id}",
                    params=params,
                    auth=auth, timeout=30
                )
                group_response.raise_for_status()
                data = group_response.json()

                group_elements = data.get('dataElements', [])
                print(f"📊 Group {group_name}: Page {page} has {len(group_elements)} elements")

                for element in group_elements:
                    if 'id' in element and 'name' in element:
                        elements.append((group_name, element['id'], element['name']))

                pager = data.get('pager')
                if pager and pager.get('page') < pager.get('pageCount'):
                    page += 1
                else:
                    break

        print(f"✅ Total data elements fetched: {len(elements)}")
        return elements
    except Exception as e:
        print(f"Error fetching elements: {e}")
        return []

def get_leaf_ous():
    try:
        session = create_session()
        response = session.get(
            f"{base_url}organisationUnits",
            params={"level": 2, "fields": "id,name,children[id,name]", "paging": "false"},
            auth=auth, timeout=30
        )
        response.raise_for_status()
        custom_resolve("dhis.moh.gov.et")
        amhara = next(ou for ou in response.json()['organisationUnits'] if "amhara" in ou.get('name', '').lower())

        target_parent_ous = [
            child for child in amhara.get('children', [])
            if child.get('name') in TARGET_OU_NAMES
        ]

        leaf_ous = []
        
        def fetch_leaf_ous(parent_ou, current_path):
            try:
                child_session = create_session()
                response = child_session.get(
                    f"{base_url}organisationUnits/{parent_ou['id']}",
                    params={"fields": "children[id,name]", "paging": "false"},
                    auth=auth, timeout=20
                )
                response.raise_for_status()
                children = response.json().get('children', [])
            except Exception as e:
                print(f"Error fetching children for {parent_ou['id']}: {e}")
                children = []
                
            if not children:
                # This is a leaf OU - add it with full path
                leaf_ous.append({
                    'id': parent_ou['id'],
                    'name': parent_ou['name'],
                    'path': current_path + [{
                        'id': parent_ou['id'],
                        'name': parent_ou['name'],
                        'level': len(current_path) + 2
                    }]
                })
            else:
                # Process children recursively
                for child in children:
                    new_path = current_path + [{
                        'id': parent_ou['id'],
                        'name': parent_ou['name'],
                        'level': len(current_path) + 2
                    }]
                    fetch_leaf_ous(child, new_path)

        for ou in target_parent_ous:
            print(f"🌳 Processing hierarchy for: {ou['name']}")
            fetch_leaf_ous(ou, [
                {'id': amhara['id'], 'name': amhara['name'], 'level': 2}
            ])

        print(f"📦 Total leaf OUs to process: {len(leaf_ous)}")
        return leaf_ous
    except Exception as e:
        print(f"Error in OU hierarchy: {e}")
        return []

def get_ou_hierarchy_fields(ou_path):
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
        region, zone, woreda, health_center, health_post,
        region_id, zone_id, woreda_id, health_center_id, health_post_id
    )

def fetch_bulk_analytics_data(element_ids, ou_id):
    try:
        session = create_session()
        dx_param = ';'.join(element_ids)
        response = session.get(
            f"{base_url}analytics",
            params={
                "dimension": [f"dx:{dx_param}", "pe:LAST_12_MONTHS", "co"],
                "filter": f"ou:{ou_id}",
                "displayProperty": "NAME",
                "includeNumDen": "false",
                "skipMeta": "false",
                "skipData": "false",
                "includeMetadataDetails": "true",
                "includeZeroValues": "true"  # Ensure we get all elements
            },
            auth=auth, timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"API Error for OU {ou_id}: {str(e)[:200]}")
        return None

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

def convert_ethiopian_period(period_str):
    """Convert Ethiopian month names to numerical representation"""
    parts = period_str.split()
    if not parts:
        return period_str
    
    month_part = parts[0]
    year_part = parts[-1] if len(parts) > 1 else ""
    
    if month_part in ETHIOPIAN_MONTH_MAP:
        return   year_part + ETHIOPIAN_MONTH_MAP[month_part]
    return period_str

def process_ou(ou_entry, elements, conn_params, ownership_cache, lock):
    conn = psycopg2.connect(**conn_params)
    cur = conn.cursor()
    ou_path = ou_entry['path']
    ou_hierarchy = get_ou_hierarchy_fields(ou_path)
    ou_id = ou_entry['id']
    ou_name = ou_entry['name']
    total_inserts = 0
    
    # Extract health_center_id from hierarchy tuple (index 8)
    health_center_id = ou_hierarchy[8]
    
    # Get ownership from cache or fetch it
    with lock:
        if health_center_id in ownership_cache:
            ownership = ownership_cache[health_center_id]
        else:
            ownership = get_ownership(health_center_id)
            ownership_cache[health_center_id] = ownership
    
    element_chunks = [elements[i:i + ELEMENT_CHUNK_SIZE] 
                      for i in range(0, len(elements), ELEMENT_CHUNK_SIZE)]
    
    batch_records = []
    
    for chunk_idx, element_chunk in enumerate(element_chunks):
        element_ids = [elem[1] for elem in element_chunk]
        element_map = {elem[1]: (elem[0], elem[2]) for elem in element_chunk}
        
        data = None
        for attempt in range(3):
            data = fetch_bulk_analytics_data(element_ids, ou_id)
            if data:
                break
            print(f"Retrying chunk {chunk_idx+1}/{len(element_chunks)} for {ou_name} ({attempt+1}/3)")
            time.sleep(2 ** attempt)

        if not data:
            print(f"Skipping after failures: chunk {chunk_idx+1} for {ou_name}")
            # Insert empty records for all elements in this chunk
            for group, _, elem_name in element_chunk:
                for period in range(1, 13):  # LAST_12_MONTHS
                    # Convert period to numerical format
                    period_str = f"Period {period}"
                    converted_period = convert_ethiopian_period(period_str)
                    
                    record = ou_hierarchy + (
                        group,
                        elem_name,
                        "default",  # detail
                        converted_period,
                        0.0,        # value
                        0,          # data_completeness
                        ownership   # ownership
                    )
                    batch_records.append(record)
            
            # Insert batch if we have many empty records
            if len(batch_records) >= BATCH_INSERT_SIZE:
                extras.execute_values(
                    cur,
                    "INSERT INTO dhis2_mch_dataElements VALUES %s",
                    batch_records,
                    template=None,
                    page_size=BATCH_INSERT_SIZE
                )
                total_inserts += len(batch_records)
                conn.commit()
                batch_records = []
            continue

        meta = data.get('metaData', {})
        items = meta.get('items', {})
        dimensions = meta.get('dimensions', {})
        
        # Create lookups
        pe_lookup = {k: convert_ethiopian_period(items.get(k, {}).get('name', f'Period {k}')) 
                     for k in dimensions.get('pe', [])}
        
        co_lookup = {k: items.get(k, {}).get('name', 'default') 
                     for k in dimensions.get('co', [])} or {'default': 'default'}
        
        rows = data.get('rows', [])
        
        # Create a set of found element IDs to track which we've processed
        found_elements = set()
        
        for row in rows:
            element_id = row[0]
            co_id = row[1]
            pe_id = row[2]
            value = row[3]
            
            group_name, element_name = element_map.get(element_id, (None, None))
            if not group_name:
                continue
                
            found_elements.add(element_id)
            detail = co_lookup.get(co_id, 'default')
            period = pe_lookup.get(pe_id, f'Period {pe_id}')
            
            if value is not None:
                try:
                    num_value = float(value)
                    data_completeness = 100
                except (ValueError, TypeError):
                    num_value = 0.0
                    data_completeness = 0
            else:
                num_value = 0.0
                data_completeness = 0
                
            record = ou_hierarchy + (
                group_name,
                element_name,
                detail,
                period,
                num_value,
                data_completeness,
                ownership  # Add ownership
            )
            batch_records.append(record)
            
            if len(batch_records) >= BATCH_INSERT_SIZE:
                extras.execute_values(
                    cur,
                    "INSERT INTO dhis2_mch_dataElements VALUES %s",
                    batch_records,
                    template=None,
                    page_size=BATCH_INSERT_SIZE
                )
                total_inserts += len(batch_records)
                conn.commit()
                batch_records = []
        
        # Add missing elements with zero values
        for element_id in element_ids:
            if element_id not in found_elements:
                group_name, element_name = element_map.get(element_id, (None, None))
                if not group_name:
                    continue
                    
                # Create records for each period
                for period in pe_lookup.values():
                    record = ou_hierarchy + (
                        group_name,
                        element_name,
                        "default",  # detail
                        period,
                        0.0,        # value
                        0,          # data_completeness
                        ownership   # ownership
                    )
                    batch_records.append(record)
    
    # Insert any remaining records
    if batch_records:
        extras.execute_values(
            cur,
            "INSERT INTO dhis2_mch_dataElements VALUES %s",
            batch_records,
            template=None,
            page_size=BATCH_INSERT_SIZE
        )
        total_inserts += len(batch_records)
        conn.commit()
    
    cur.close()
    conn.close()
    return total_inserts

def main():
    conn = psycopg2.connect(**db_config)
    setup_database(conn)
    conn.close()
    
    print("✅ Database structure updated")

    try:
        custom_resolve("dhis.moh.gov.et")
    except:
        print("⚠️ Initial DNS resolution failed, continuing anyway...")

    start_time = time.time()
    
    leaf_ous = get_leaf_ous()
    if not leaf_ous:
        print("No leaf organization units found!")
        return

    elements = get_all_data_elements()
    if not elements:
        print("❌ No data elements found!")
        return
        
    print(f"📊 Total data elements to process: {len(elements)}")
    print(f"🏥 Total facilities to process: {len(leaf_ous)}")
    
    # Count elements per group
    element_counts = {}
    for group, _, _ in elements:
        element_counts[group] = element_counts.get(group, 0) + 1
    
    for group, count in element_counts.items():
        print(f"   - {group}: {count} elements")
    
    total_inserts = 0
    completed_ous = 0
    last_log_time = time.time()
    
    # Create ownership cache and lock for thread safety
    ownership_cache = {}
    ownership_lock = threading.Lock()
    
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(process_ou, ou, elements, db_config, ownership_cache, ownership_lock): ou for ou in leaf_ous}
        
        for future in as_completed(futures):
            try:
                inserts = future.result()
                total_inserts += inserts
                completed_ous += 1
                
                current_time = time.time()
                elapsed = current_time - start_time
                rate = completed_ous / elapsed if elapsed > 0 else 0
                remaining = len(leaf_ous) - completed_ous
                eta = remaining / rate if rate > 0 else float('inf')
                
                if current_time - last_log_time > 30 or completed_ous == len(leaf_ous):
                    print(f"⏱️ Completed {completed_ous}/{len(leaf_ous)} facilities "
                          f"({completed_ous/len(leaf_ous)*100:.1f}%), "
                          f"{total_inserts} records, "
                          f"ETA: {eta//60:.0f}m {eta%60:.0f}s")
                    last_log_time = current_time
                
            except Exception as e:
                print(f"OU processing failed: {e}")

    total_time = time.time() - start_time
    print(f"🚀 Processing completed in {total_time//60:.0f}m {total_time%60:.2f}s")
    print(f"🎉 Total records inserted: {total_inserts}")

if __name__ == "__main__":
    main()