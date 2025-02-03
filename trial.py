import requests
import logging
import traceback
import csv
import pandas as pd
from sqlalchemy import create_engine, Table, MetaData, Column, Integer, String, Float, ForeignKey
from sqlalchemy import text
import json
from urllib.parse import urlencode
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import time
# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Define API credentials and endpoints
BASE_URL = "http://localhost"
USERNAME = "admin"  # Set your username here
PASSWORD = "district"  # Set your password here

# Create a session object to maintain the login session
session = requests.Session()
session.auth = (USERNAME, PASSWORD)  # Basic authentication for the session

# Function to fetch organization units using the Analytics API
def fetch_org_units():
    url = f"{BASE_URL}/api/organisationUnits.json"
    org_units = []    
    while url:
        response = session.get(url)
        response.raise_for_status()        
        # Get the organization units from the current page
        page_data = response.json()
        org_units.extend(page_data.get('organisationUnits', []))       
        
        # Update the url to the next page if available
        url = page_data.get('pager', {}).get('nextPage')
    
    logger.info(f"Fetched a total of {len(org_units)} organization units.")
    return org_units


# Function to fetch data elements using the Analytics API
def fetch_data_elements():
    de_url = f"{BASE_URL}/api/dataElements.json"
    data_elements = []
    
    while de_url:
        response = session.get(de_url)
        response.raise_for_status()        
        # Get the data elements from the current page
        page_data = response.json()
        data_elements.extend(page_data.get('dataElements', []))    
               
        # Update the de_url to the next page if available
        de_url = page_data.get('pager', {}).get('nextPage')
    
    logger.info(f"Fetched a total of {len(data_elements)} data elements.")
    return data_elements

# Function to fetch indicators using the Analytics API
def fetch_indicators():
    url = f"{BASE_URL}/api/indicators.json"
    indicators = []
    
    while url:
        response = session.get(url, params={'fields': 'id,name'})
        response.raise_for_status()
        
        # Get the indicator data from the current page
        page_data = response.json()
        indicators.extend(page_data.get('indicators', []))
        # Update the url to the next page if available
        url = page_data.get('pager', {}).get('nextPage')
    
    logger.info(f"Fetched a total of {len(indicators)} indicators.")
    return indicators

# Function to get the start and end dates
def get_start_end_dates(datasets):
    # Set the current date to a fixed value 
    current_date = datetime(2024, 1, 30)
    start_date = current_date
    end_date = current_date - relativedelta(years=2)

    return start_date, end_date

# Function to generate periods in monthly format (e.g., 2024-01, 2024-02, etc.)
def fetch_periods(start_date, end_date):
    periods = []
    # Generate periods in monthly format (e.g., 2024-01, 2024-02, ..., 2024-12)
    current_date = start_date
    while current_date >= end_date:
        periods.append(current_date.strftime('%Y%m'))  # Format as 'YYYY-MM'
        # Move to the previous month
        current_date = current_date - relativedelta(months=1)  # Subtract one month
    return periods
# Function to fetch datasets using the Analytics API
def fetch_data_sets():
    url = f"{BASE_URL}/api/dataSets.json"
    data_sets = []
    
    while url:
        response = session.get(url)
        response.raise_for_status()        
        # Get the data sets from the current page
        page_data = response.json()
        data_sets.extend(page_data.get('dataSets', []))  
        # Update the url to the next page if available
        url = page_data.get('pager', {}).get('nextPage')
    
    logger.info(f"Fetched a total of {len(data_sets)} datasets.")
    return data_sets

# Function to check data availability
def check_data_availability(data_elements, org_units, periods):
    analytics_url = f"{BASE_URL}/api/40/analytics"  # Define the analytics URL here
    for org_unit in org_units:
        for data_element in data_elements:
            for period in periods:
                # Construct the dimensions string
                dimensions = [
                    f'dx:{data_element["id"]}',  # Data element ID
                    f'pe:{period}',              # Period ID
                    f'ou:{org_unit["id"]}'       # Organization unit ID
                ]
                params = {
                    'dimension': ','.join(dimensions),  # Join dimensions with commas
                    'filter': f'ou:{org_unit["id"]}',  # Filter for organization unit
                    'displayProperty': 'NAME',         # Display property
                    'includeNumDen': 'true',          # Include numerator and denominator
                    'skipMeta': 'true',               # Skip metadata
                    'skipData': 'false',              # Don't skip data
                    'outputType': 'json'              # Output in JSON format
                }
                try:
                    response = session.get(analytics_url, params=params)
                    if response.status_code == 200:
                        data = response.json()
                        if 'rows' in data and data['rows']:
                            logger.info(f"Data exists for data element {data_element['id']}, org unit {org_unit['id']}, period {period}.")
                        else:
                            logger.warning(f"No data found for data element {data_element['id']}, org unit {org_unit['id']}, period {period}.")
                    else:
                        logger.error(f"Failed to check data availability: {response.status_code} - {response.content}")
                except requests.exceptions.RequestException as e:
                    logger.error(f"Error checking data availability for data element {data_element['id']}, org unit {org_unit['id']}, period {period}: {e}")
def extract_periods_from_analytics(analytics_url, data_elements, org_units):
    
    periods = set()  # Using a set to avoid duplicates
    try:
        for data_element in data_elements:
            for org_unit in org_units:
                # Construct the dimension string
                dimensions = [
                    f'dx:{data_element}',  # Data element ID
                    f'ou:{org_unit}',       # Organization unit ID
                ]
                
                params = {
                    'dimension': ','.join(dimensions),  # Join dimensions with commas
                    'outputType': 'json',               # Set output type to JSON
                    'skipMeta': 'false',                # Don't skip metadata (for periods)
                    'skipData': 'true',                 # Skip actual data, only need metadata
                }
                # Request data from the API
                response = requests.get(analytics_url, params=params)
                response.raise_for_status()  # Raise an error for 4xx and 5xx responses
                logger.info(f"Response status code: {response.status_code}")
                logger.info(f"Raw response: {response.text}")
                data = response.json()

                # Check if the metadata contains periods (this is where the periods are typically found)
                if 'metaData' in data and 'dimensions' in data['metaData']:
                    # Extract periods from the dimensions part of the metadata
                    if 'pe' in data['metaData']['dimensions']:
                        periods.update(data['metaData']['dimensions']['pe'])  # Assuming 'pe' is the period key

                # Logging the available periods for this data element and org unit
                logger.info(f"Available periods for data element {data_element} and org unit {org_unit}: {periods}")
        
        # Convert the set to a sorted list
        return sorted(list(periods))

    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching data from the analytics endpoint: {e}")
        return []

def save_dict_to_csv(dictionary, filename):
    """Save dictionary to a CSV file with columns 'id' and 'displayname'."""
    try:
        with open(filename, mode='w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(['id', 'displayname'])  # Write header
            for key, value in dictionary.items():
                writer.writerow([key, value])  # Write each key-value pair
        print(f"Dictionary saved to {filename}")
    except Exception as e:
        print(f"Error saving dictionary to {filename}: {e}")


# Function to fetch data value sets using the Analytics API
def fetch_data_value_sets(data_elements, org_units, periods):
    # Validate inputs
    if not data_elements or not org_units or not periods:
        print("Error: Data elements, organization units, and periods must be non-empty lists.")
        return []

    data_value_sets = []
    analytics_url = f"{BASE_URL}/api/40/analytics"  # API URL

    # Prepare dictionaries for display names
    data_elements_dict = {de['id']: de['displayName'] for de in data_elements}
    org_units_dict = {ou['id']: ou['displayName'] for ou in org_units}

    # Save the dictionaries to CSV files
    save_dict_to_csv(data_elements_dict, "data_elements.csv")
    save_dict_to_csv(org_units_dict, "org_units.csv")

    # Prepare the dimensions and filters for the API request
    dimension_strings = [
        f'dx:{de["id"]},pe:{period}' for de in data_elements for period in periods for ou in org_units
    ]
    
    # Fetch data for each dimension combination
    for dimensions in dimension_strings:
        retry_attempts = 5  # Max retries
        attempt = 0
        rows = []  # Initialize rows outside the try block to ensure it always exists
        while attempt < retry_attempts:
            # Here we use the `filter` approach for 'ou' dimension (Option 2)
            for ou in org_units:
                params = {
                    'dimension': dimensions,  # Exclude 'ou' from dimension
                    'filter': f'ou:{ou["id"]}',  # Apply the filter for each org unit
                    'displayProperty': 'NAME',
                    'includeNumDen': 'true',
                    'skipMeta': 'false',
                    'skipData': 'false',
                    'includeMetadataDetails': 'true',
                }

                try:
                    # Prepare the request URL with encoded parameters
                    query_string = urlencode(params)
                    request_url_with_params = f"{analytics_url}?{query_string}"
                    print(f"Request URL: {request_url_with_params}")  # For debugging

                    # Send the request and parse the response
                    response = requests.get(analytics_url, params=params, auth=session.auth)
                    response.raise_for_status()
                    data = response.json()
                    # print(f"Response JSON: {json.dumps(data, indent=2)}")

                    rows = data.get('rows', [])
                    if rows:
                        for row in rows:
                            # Ensure valid row data: check for non-empty 'value' and valid 'dx' and 'pe'
                            if len(row) >= 3 and row[2]:  # row[2] corresponds to 'value'
                                data_value_sets.append({
                                    'data_element_id': row[0],  # 'dx' - Data Element ID
                                    'period': row[1],            # 'pe' - Period
                                    'data_value': row[2],        # 'value' - Data Value
                                    'data_element_display_name': data_elements_dict.get(row[0], 'Unknown Data Element'),
                                    'org_unit_id': ou['id'],     # Use current org unit in the filter
                                    'org_unit_display_name': org_units_dict.get(ou['id'], 'Unknown Organization Unit'),
                                })
                        break  # Exit retry loop if data is found
                    else:
                        print(f"No data found for dimensions {dimensions} and org unit {ou['id']}. Retrying...")
                        attempt += 1
                        time.sleep(1)  # Retry delay

                except requests.exceptions.RequestException as e:
                    print(f"Error fetching data for {dimensions} with org unit {ou['id']}: {e}")
                    if 'response' in locals():
                        print(f"Response content: {response.text}")  # Print raw response text
                    break  # Exit on request failure

                except Exception as e:
                    print(f"Unexpected error: {e}")
                    print(traceback.format_exc())  # Print stack trace for debugging
                    break  # Exit on unexpected errors

            if rows:
                break  # Exit retry loop if data is found

        if not rows:
            print(f"Failed to fetch data for {dimensions} after {retry_attempts} attempts.")

    print(f"Fetched {len(data_value_sets)} data value sets.")
    
    # Optional: Print the data in JSON format
    try:
        if data_value_sets:
            print(json.dumps(data_value_sets, indent=2))
    except Exception as e:
        print(f"Error printing data value sets: {e}")

    return data_value_sets


# Function to check data availability for specific parameters (dataElement, orgunit, period)
def check_specific_data_availability(data_element_id, org_unit_id, period):
    analytics_url = f"{BASE_URL}/api/40/analytics"  # Define the analytics URL here

    # Construct the dimensions string
    dimensions = [
        f'dx:{data_element_id}',  # Data element ID
        f'pe:{period}',            # Period ID
        f'ou:{org_unit_id}'        # Organization unit ID
    ]

    params = {
        'dimension': ','.join(dimensions),  # Join dimensions with commas
        'displayProperty': 'NAME',          # Display property
        'includeNumDen': 'true',           # Include numerator and denominator
        'skipMeta': 'true',                # Skip metadata
        'skipData': 'false',               # Don't skip data (this ensures we get data rows)
        'outputType': 'json'               # Output in JSON format
    }

    try:
        response = session.get(analytics_url, params=params)
        if response.status_code == 200:
            data = response.json()
            if 'rows' in data and data['rows']:
                logger.info(f"Data exists for data element {data_element_id}, org unit {org_unit_id}, period {period}.")
                # Log the actual data rows
                for row in data['rows']:
                    logger.info(f"Data Row: {row}")
            else:
                logger.warning(f"No data found for data element {data_element_id}, org unit {org_unit_id}, period {period}.")
        else:
            logger.error(f"Failed to check data availability: {response.status_code} - {response.content}")
    except requests.exceptions.RequestException as e:
        logger.error(f"Error checking data availability for data element {data_element_id}, org unit {org_unit_id}, period {period}: {e}")


# Call the function to check data availability and print data rows
# data_element_id = "fbfJHSPpUQD"
# org_unit_id = "lc3eMKXaEfw"
# period = "202401"

# check_specific_data_availability(data_element_id, org_unit_id, period)

# Updated function to integrate both data availability check and data fetch
def fetch_data_if_available(data_elements, org_units, periods):
    # Validate inputs
    if not data_elements or not org_units or not periods:
        print("Error: Data elements, organization units, and periods must be non-empty lists.")
        return []

    data_value_sets = []

    # Step 1: Check Data Availability for each combination of data elements, org units, and periods
    for de in data_elements:
        for ou in org_units:
            for period in periods:
                # Check if data exists for this combination
                check_specific_data_availability(de['id'], ou['id'], period)

                # Step 2: If data exists, fetch data using fetch_data_value_sets
                data_value_sets.extend(fetch_data_value_sets([de], [ou], [period]))

    print(f"Fetched {len(data_value_sets)} data value sets.")

    # Optional: Print the data in JSON format
    try:
        if data_value_sets:
            print(json.dumps(data_value_sets, indent=2))
    except Exception as e:
        print(f"Error printing data value sets: {e}")

    return data_value_sets



# Function to create tables in PostgreSQL with Star Schema structure
def create_star_schema_tables(engine):
    metadata = MetaData()
    # Create the period dimension table
    dim_period = Table('dim_period', metadata,
                       Column('period_id', Integer, primary_key=True),
                       Column('period_name', String, unique=True))
    # Create the organization unit dimension table
    dim_org_unit = Table('dim_organization_unit', metadata,
                         Column('org_unit_id', String, primary_key=True),
                         Column('org_unit_name', String))
    # Create the dataset dimension table
    dim_dataset = Table('dim_dataset', metadata,
                        Column('dataset_id', String, primary_key=True),
                        Column('dataset_name', String))
    # Create the fact data table
    fact_data = Table('fact_data', metadata,
                      Column('fact_id', Integer, primary_key=True),
                      Column('data_value', Float),
                      Column('period_id', Integer, ForeignKey('dim_period.period_id')),
                      Column('org_unit_id', String, ForeignKey('dim_organization_unit.org_unit_id')),
                      Column('dataset_id', String, ForeignKey('dim_dataset.dataset_id')))
    # Create all tables in the database
    try:
        metadata.create_all(engine)
        logger.info("Star schema tables created successfully.")
    except Exception as e:
        logger.error(f"Error creating star schema tables: {e}")
# Function to load data into the database
def load_to_database(data_value_sets, org_units, engine):
    with engine.connect() as conn:
        with conn.begin():
            try:
                periods_to_insert = []
                org_units_to_insert = []
                datasets_to_insert = []
                fact_data_to_insert = []
                # Populate org_units_to_insert
                for org_unit in org_units:
                    org_unit_id = org_unit.get('id')
                    org_unit_name = org_unit.get('displayName')
                    if org_unit_id and org_unit_name:
                        org_units_to_insert.append((org_unit_id, org_unit_name))

                for data_value_set in data_value_sets:
                    # Collect unique values for dimension tables
                    periods_to_insert.append((data_value_set['period'],))
                    datasets_to_insert.append((data_value_set['data_element_id'],))  # Assuming data_element_id is used as dataset_id

                    # Validate and prepare data for fact table
                    try:
                        data_value = float(data_value_set['data_value'])  # Ensure it's a float
                        fact_data_to_insert.append((data_value_set['period'], org_unit_id, data_value_set['data_element_id'], data_value))
                    except ValueError:
                        logger.warning(f"Invalid data value encountered: {data_value_set['data_value']}. Skipping this entry.")
                # Insert into dim_period table
                if periods_to_insert:
                    conn.execute(text("""
                        INSERT INTO dim_period (period_name) 
                        VALUES (:period_name)
                        ON CONFLICT (period_name) DO NOTHING
                        """), [{'period_name': period[0]} for period in periods_to_insert])
                else:
                    logger.warning("No periods to insert into dim_period.")
                # Insert into dim_organization_unit table
                if org_units_to_insert:
                    conn.execute(text("""
                        INSERT INTO dim_organization_unit (org_unit_id, org_unit_name) 
                        VALUES (:org_unit_id, :org_unit_name)
                        ON CONFLICT (org_unit_id) DO NOTHING
                        """), [{'org_unit_id': org_unit[0], 'org_unit_name': org_unit[1]} for org_unit in org_units_to_insert])

                # Insert into dim_dataset table
                if datasets_to_insert:
                    conn.execute(text("""
                        INSERT INTO dim_dataset (dataset_id) 
                        VALUES (:dataset_id)
                        ON CONFLICT (dataset_id) DO NOTHING
                        """), [{'dataset_id': dataset[0]} for dataset in datasets_to_insert])
                # Fetch the IDs from the dimension tables
                period_ids = conn.execute(text("SELECT period_name, period_id FROM dim_period")).fetchall()
                org_unit_ids = conn.execute(text("SELECT org_unit_id, org_unit_name FROM dim_organization_unit")).fetchall()
                dataset_ids = conn.execute(text("SELECT dataset_id, dataset_name FROM dim_dataset")).fetchall()

                # Create dictionaries for quick lookup
                period_id_map = {period_name: period_id for period_name, period_id in period_ids}
                org_unit_id_map = {org_unit_id: org_unit_id for org_unit_id, org_unit_name in org_unit_ids}
                dataset_id_map = {dataset_id: dataset_id for dataset_id, dataset_name in dataset_ids}
                # Prepare fact data with foreign keys
                for period_name, org_unit_id, dataset_id, data_value in fact_data_to_insert:
                    period_id = period_id_map.get(period_name)
                    org_unit_id = org_unit_id_map.get(org_unit_id)
                    dataset_id = dataset_id_map.get(dataset_id)

                    if period_id is not None and org_unit_id is not None and dataset_id is not None:
                        fact_data_to_insert.append((data_value, period_id, org_unit_id, dataset_id))
                    else:
                        # Log missing foreign keys
                        missing_keys = []
                        if period_id is None:
                            missing_keys.append('period')
                        if org_unit_id is None:
                            missing_keys.append('org_unit_id')
                        if dataset_id is None:
                            missing_keys.append('dataset_id')
                        logger.warning(f"Skipping data_value_set due to missing foreign key(s): {', '.join(missing_keys)}")

                # Bulk insert into fact_data table
                if fact_data_to_insert:
                    conn.execute(text("""
                        INSERT INTO fact_data (data_value, period_id, org_unit_id, dataset_id) 
                        VALUES (:data_value, :period_id, :org_unit_id, :dataset_id)
                        """), [{'data_value': data[0], 'period_id': data[1], 'org_unit_id': data[2], 'dataset_id': data[3]} for data in fact_data_to_insert])
                else:
                    logger.warning("No valid fact data to insert.")
  
                logger.info("Data loaded into the database successfully.")
            except Exception as e:
                logger.error(f"Error loading data to database: {e}")
                logger.debug(f"Data Value Sets: {data_value_sets}") 

def save_data_value_sets_to_json(data_value_sets, filename):
    try:
        with open(filename, 'w') as json_file:
            json.dump(data_value_sets, json_file, indent=4)  # Write data to JSON file with indentation
        logger.info(f"Data value sets saved to {filename} successfully.")
    except Exception as e:
        logger.error(f"Error saving data value sets to JSON file: {e}")

# Main function
def main(db_host, db_user, db_password, db_name, db_port):
    logger.info("Starting the data extraction process")
    
    # Fetch organization units, data elements, and datasets
    org_units = fetch_org_units()
    data_elements = fetch_data_elements()
    indicators = fetch_indicators()
    datasets = fetch_data_sets()
    
    if not org_units or not datasets:
        logger.error("Failed to fetch necessary data from API.")
        return
    # Get start and end dates from datasets
    start_date, end_date = get_start_end_dates(datasets)
    
    # # Fetch periods based on the determined start and end dates
    periods = fetch_periods(start_date, end_date)
 
    # periods = extract_periods_from_analytics(analytics_url, data_elements, org_units)
    # logger.info(f"Extracted periods: {periods}")
    logger.info("Metadata fetched successfully. Proceeding with database operations.")
    engine = create_engine(f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}")
    create_star_schema_tables(engine)
    check =check_specific_data_availability(data_elements, org_units, periods)
    # Fetch data value sets and process them
    data_value_sets =fetch_data_if_available(data_elements,org_units, periods)
    # data_value_sets = fetch_data_value_sets(data_elements, org_units, periods)
    save_data_value_sets_to_json(data_value_sets, 'data_value_sets.json')
    load_to_database(data_value_sets, org_units, engine)

if __name__ == "__main__":
    
    db_host = 'localhost'
    db_user = 'postgres'
    db_password = 'newpassword'
    db_name = "dhis2_data"
    db_port = 5433
    main(db_host, db_user, db_password, db_name, db_port)
