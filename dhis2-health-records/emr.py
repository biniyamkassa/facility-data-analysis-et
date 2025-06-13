import requests
import psycopg2
import json
import warnings
import datetime
from dateutil.relativedelta import relativedelta
from requests.packages.urllib3.exceptions import InsecureRequestWarning

# Suppress SSL warnings
warnings.filterwarnings('ignore', category=InsecureRequestWarning)

# API Configuration
api_url = "https://10.139.8.80/openmrs/ws/rest/v1/bahmnicore/sql"

# Database Configuration
db_config = {
    'host': 'localhost',
    'database': 'superset',
    'user': 'superset',
    'password': 'superset',
    'port': 5432
}

def fetch_data(endpoint, start_date, end_date):
    params = {
        'q': endpoint,
        'startdate': start_date,
        'enddate': end_date
    }
    try:
        response = requests.get(api_url, params=params, verify=False)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching {endpoint} data: {e}")
        return None

def insert_data(data, period_str, period_id, table_name):
    if data is None:
        print("No data to process")
        return

    conn = None
    try:
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor()

        # Create table if not exists
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS {table_name} (
                period_id INTEGER NOT NULL,
                period TEXT NOT NULL,
                indicator TEXT NOT NULL,
                value BIGINT NOT NULL,
                PRIMARY KEY (period_id, indicator)
            );
        """)

        aggregated_counts = {}
        for record in data:
            indicator = record.get('Disaggregation') or record.get('Indicator', '').strip()
            raw_count = record.get('Count', 0)

            if not indicator:
                continue

            try:
                count = int(raw_count)
                if table_name == 'triage' and indicator == "Visits of type 127":
                    count = 0
            except (ValueError, TypeError):
                count = 0

            aggregated_counts[indicator] = aggregated_counts.get(indicator, 0) + count

        for indicator, total_count in aggregated_counts.items():
            cursor.execute(f"""
                INSERT INTO {table_name} (period_id, period, indicator, value)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (period_id, indicator)
                DO UPDATE SET period = EXCLUDED.period, value = EXCLUDED.value;
            """, (period_id, period_str, indicator, total_count))

        conn.commit()
        print(f"Successfully processed {len(aggregated_counts)} records for {period_str} in {table_name}")

    except psycopg2.Error as e:
        print(f"Database error ({table_name}): {e}")
        if conn:
            conn.rollback()
    except Exception as e:
        print(f"General error in {table_name}: {e}")
    finally:
        if conn:
            cursor.close()
            conn.close()

def process_endpoint(endpoint, table_name):
    today = datetime.date.today()
    conn = None
    try:
        conn = psycopg2.connect(**db_config)
        cursor = conn.cursor()

        # Ensure table exists before attempting delete
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS {table_name} (
                period_id INTEGER NOT NULL,
                period TEXT NOT NULL,
                indicator TEXT NOT NULL,
                value BIGINT NOT NULL,
                PRIMARY KEY (period_id, indicator)
            );
        """)
        conn.commit()

        # Clear existing data
        cursor.execute(f"DELETE FROM {table_name};")
        conn.commit()
        print(f"Cleared existing data from {table_name}")

    except psycopg2.Error as e:
        print(f"Database error clearing {table_name}: {e}")
        if conn:
            conn.rollback()
        return
    except Exception as e:
        print(f"Error clearing {table_name}: {e}")
        return
    finally:
        if conn:
            cursor.close()
            conn.close()

    # Daily periods (1-7)
    for days_ago in range(7):
        end_date = today - datetime.timedelta(days=days_ago)
        start_date = end_date - datetime.timedelta(days=1)
        period_id = days_ago + 1
        period_str = f"{period_id} {end_date.strftime('%A')}"

        json_data = fetch_data(endpoint, start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))
        if json_data:
            insert_data(json_data, period_str, period_id, table_name)

    # Weekly periods (8-11)
    for week_num in range(1, 5):
        end_date_week = today - datetime.timedelta(weeks=(week_num - 1))
        start_date_week = end_date_week - datetime.timedelta(weeks=1)
        period_str = f"Week {week_num}"
        period_id = 7 + week_num

        json_data = fetch_data(endpoint, start_date_week.strftime('%Y-%m-%d'), end_date_week.strftime('%Y-%m-%d'))
        if json_data:
            insert_data(json_data, period_str, period_id, table_name)

    # Monthly period (12)
    end_date_month = today.replace(day=21)
    start_date_month = (end_date_month - relativedelta(months=1)).replace(day=20)
    period_str = end_date_month.strftime('%B')
    period_id = 12

    json_data = fetch_data(endpoint, start_date_month.strftime('%Y-%m-%d'), end_date_month.strftime('%Y-%m-%d'))
    if json_data:
        insert_data(json_data, period_str, period_id, table_name)

    # Quarterly periods (13-16)
    for quarter_num in range(1, 5):
        end_date_quarter = today.replace(day=21) - relativedelta(months=3 * (quarter_num - 1))
        start_date_quarter = (end_date_quarter - relativedelta(months=3)).replace(day=20)
        period_str = f"Quarter {quarter_num}"
        period_id = 12 + quarter_num

        json_data = fetch_data(endpoint, start_date_quarter.strftime('%Y-%m-%d'), end_date_quarter.strftime('%Y-%m-%d'))
        if json_data:
            insert_data(json_data, period_str, period_id, table_name)

    # Yearly period (17)
    end_date_year = today
    start_date_year = end_date_year - relativedelta(years=1)
    period_str = "Yearly"
    period_id = 17

    json_data = fetch_data(endpoint, start_date_year.strftime('%Y-%m-%d'), end_date_year.strftime('%Y-%m-%d'))
    if json_data:
        insert_data(json_data, period_str, period_id, table_name)

if __name__ == "__main__":
    process_endpoint('emrapi.dhis2.anc', 'anc')
    process_endpoint('emrapi.dhis2.laborTriage', 'triage')
    process_endpoint('emrapi.dhis2.delivery', 'delivery')
