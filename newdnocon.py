import requests
import logging
import pandas as pd
from sqlalchemy import create_engine, Table, MetaData, Column, Integer, String, Float, ForeignKey
from datetime import datetime, timedelta
from sqlalchemy import text
import json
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

# Function to fetch organization units with pagination
def fetch_org_units():
    org_units = []  # Initialize list to hold organization units
    url = f"{BASE_URL}/api/organisationUnits.json"  # API endpoint to fetch organization units
    iteration_count = 0  # Counter to track pagination
    
    while url and iteration_count < 100:
        try:
            iteration_count += 1
            logger.info(f"Fetching organization units from URL: {url}")
            response = session.get(url, timeout=30)  # Use session to make the request with a timeout
            response.raise_for_status()  # Check for HTTP errors

            data = response.json()
            
            if 'organisationUnits' in data:
                org_units_on_page = data['organisationUnits']
                logger.info(f"Fetched {len(org_units_on_page)} organization units from page {iteration_count}")
                org_units.extend(org_units_on_page)
            else:
                logger.warning(f"No 'organisationUnits' found in response from page {iteration_count}.")
            
            url = data['pager'].get('nextPage', None)
            
            if not url:
                logger.info("No more pages to fetch for organization units.")
                break
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching organization units from page {iteration_count}: {e}")
            break
    
    logger.info(f"Total organization units fetched: {len(org_units)}")
    return org_units
<<<<<<< HEAD


# Function to fetch all data elements with pagination
def fetch_data_elements():
    data_elements = []  # Initialize list to hold the data elements
    url = f"{BASE_URL}/api/dataElements.json"  # API endpoint to fetch data elements
    iteration_count = 0  # Counter to track pagination
    
    while url and iteration_count < 100:
        try:
            iteration_count += 1
            logger.info(f"Fetching data elements from URL: {url}")
            response = session.get(url)
=======
# Function to fetch all data elements with pagination
def fetch_data_elements():
    data_elements = []  # Initialize list to hold the data elements
    de_url = f"{BASE_URL}/api/dataElements.json"  # API endpoint to fetch data elements
    de_iteration_count = 0  # Counter to track pagination
    
    while de_url and de_iteration_count < 100:
        try:
            de_iteration_count += 1
            logger.info(f"Fetching data elements from URL: {de_url}")
            response = session.get(de_url)
>>>>>>> origin/master
            response.raise_for_status()  # Check for HTTP errors

            data = response.json()
            
            if 'dataElements' in data:
                data_elements_on_page = data['dataElements']
<<<<<<< HEAD
                logger.info(f"Fetched {len(data_elements_on_page)} data elements from page {iteration_count}")
                data_elements.extend(data_elements_on_page)
            else:
                logger.warning(f"No 'dataElements' found in response from page {iteration_count}.")
            
            url = data['pager'].get('nextPage', None)
            
            if not url:
=======
                logger.info(f"Fetched {len(data_elements_on_page)} data elements from page {de_iteration_count}")
                data_elements.extend(data_elements_on_page)
            else:
                logger.warning(f"No 'dataElements' found in response from page {de_iteration_count}.")
            
            de_url = data['pager'].get('nextPage', None)
            
            if not de_url:
>>>>>>> origin/master
                logger.info("No more pages to fetch for data elements.")
                break
        
        except requests.exceptions.RequestException as e:
<<<<<<< HEAD
            logger.error(f"Error fetching data elements from page {iteration_count}: {e}")
=======
            logger.error(f"Error fetching data elements from page {de_iteration_count}: {e}")
>>>>>>> origin/master
            break
    
    logger.info(f"Total data elements fetched: {len(data_elements)}")
    return data_elements
def fetch_indicators():
    indicators = []  # Initialize list to hold indicator data
    url = f"{BASE_URL}/api/indicators.json"  # API endpoint to fetch indicators

    try:
        logger.info(f"Fetching indicators from URL: {url}")
        response = session.get(url, params={
            'fields': 'id,name'  # Request only 'id' and 'name' fields
        })
        response.raise_for_status()  # Raise an error for bad status codes

        data = response.json()  # Parse the response to JSON

        if 'indicators' in data:
            for indicator in data['indicators']:
                indicators.append({
                    'id': indicator.get('id'),  # Indicator ID
                    'name': indicator.get('name')  # Indicator name
                })
            logger.info(f"Fetched {len(indicators)} indicators.")
        else:
            logger.warning("No indicators found in the response.")
    
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching indicators: {e}")
        logger.debug(f"Response content: {response.text}")  # Log the response content for debugging

    return indicators
# Function to generate periods in monthly format (e.g., 2024-01, 2024-02, etc.)
def fetch_periods():
    periods = []
    start_date = datetime(2024, 10, 1)  
    end_date = datetime(2024, 10, 10)  
    # Generate periods in monthly format (e.g., 2024-01, 2024-02, ..., 2024-12)
    current_date = start_date
    while current_date <= end_date:
        periods.append(current_date.strftime('%Y-%m'))  # Format as 'YYYY-MM'
        # Move to the next month
        current_date = current_date.replace(day=28) + timedelta(days=4)  # this will roll over to the next month

    return periods




# Function to fetch datasets
def fetch_data_sets():
    data_sets = []  # Initialize list to hold the datasets
    url = f"{BASE_URL}/api/dataSets.json"  # API endpoint to fetch datasets
    iteration_count = 0
    
    while url and iteration_count < 100:
        try:
            iteration_count += 1
            logger.info(f"Fetching datasets from URL: {url}")
            response = session.get(url)
            response.raise_for_status()

            data = response.json()
            
            if 'dataSets' in data:
                datasets_on_page = data['dataSets']
                logger.info(f"Fetched {len(datasets_on_page)} datasets from page {iteration_count}")
                data_sets.extend(datasets_on_page)
            else:
                logger.warning(f"No 'dataSets' found in response from page {iteration_count}.")
            
            url = data['pager'].get('nextPage', None)
            
            if not url:
                logger.info("No more pages to fetch for datasets.")
                break
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching datasets from page {iteration_count}: {e}")
            break
    
    logger.info(f"Total datasets fetched: {len(data_sets)}")
    return data_sets

# Function to fetch data value sets based on datasets, periods, and organization units
def fetch_data_value_sets_from_datasets(datasets, periods, org_units):
    data_value_sets = []  # Initialize list to hold data value sets
    url = f"{BASE_URL}/api/dataValueSets.json"  # API endpoint to fetch data value sets
    # Check if datasets, periods, and org_units are not empty
    if not datasets:
        logger.error("No datasets provided.")
        return data_value_sets
    if not periods:
        logger.error("No periods provided.")
        return data_value_sets
    if not org_units:
        logger.error("No organization units provided.")
        return data_value_sets

    for dataset in datasets:  # Loop over datasets first
        dataset_id = dataset.get('id')
        if not dataset_id:
            logger.warning("Skipping dataset with missing ID.")
            continue

        for period in periods:  # Then loop over periods
            if not period:
                logger.warning("Skipping empty period.")
                continue

            for org_unit in org_units:  # Finally, loop over organization units
                org_unit_id = org_unit.get('id')
                if not org_unit_id:
                    logger.warning("Skipping organization unit with missing ID.")
                    continue

                try:
                    logger.info(f"Fetching data value set for dataset: {dataset_id}, period: {period}, org unit: {org_unit_id}")
                    response = session.get(url, params={
                        'dataSet': dataset_id,  # Fetch data value sets for the dataset
                        'orgUnit': org_unit_id,
                        'period': period
                    })
                    response.raise_for_status()

                    data = response.json()

                    if 'dataValues' in data:
                        for data_value in data['dataValues']:
                            data_value_sets.append({
                                'dataset_id': dataset_id,  # Associating with dataset
                                'org_unit_id': org_unit_id,
                                'period': period,
                                'data_value': data_value['value']
                            })
                    else:
                        logger.warning(f"No data values found for dataset {dataset_id}, period {period}, org unit {org_unit_id}.")
                except requests.exceptions.RequestException as e:
                    logger.error(f"Error fetching data value set for dataset {dataset_id}, period {period}, org unit {org_unit_id}: {e}")

    logger.info(f"Fetched {len(data_value_sets)} data value sets.")
    return data_value_sets
# Function to fetch all metadata and print it in a structured format
def all_in_one():
    logger.info("Fetching all metadata...")

    # Fetch organization units, data elements, datasets
    org_units = fetch_org_units()
    data_elements = fetch_data_elements()
    datasets = fetch_data_sets()
    periods = fetch_periods()
    indicators = fetch_indicators()  # Fetching the indicators

    

    # Check if data was fetched successfully
    if not org_units or not data_elements or not datasets:
        logger.error("Failed to fetch necessary metadata.")
        return
    
    logger.info("Fetched metadata:")
    # Print organization units
    logger.info(f"Organization Units ({len(org_units)}):")
    for org_unit in org_units:
        logger.info(f"- ID: {org_unit['id']}, Name: {org_unit['displayName']}")

    # Print data elements
    logger.info(f"Data Elements ({len(data_elements)}):")
    for data_element in data_elements:
        logger.info(f"- ID: {data_element['id']}, Name: {data_element['displayName']}")

    # Print datasets
    logger.info(f"Datasets ({len(datasets)}):")
    for dataset in datasets:
        logger.info(f"- ID: {dataset['id']}, Name: {dataset['displayName']}")

    # Print periods
    logger.info(f"Periods ({len(periods)}):")
    for period in periods:
        logger.info(f"- {period}")
      # Print indicators
    logger.info(f"Indicators ({len(indicators)}):")
    for indicator in indicators:
        logger.info(f"- ID: {indicator['id']}, Name: {indicator['name']}")
    logger.info("All metadata fetched and printed successfully.")




# Function to create tables in PostgreSQL with Star Schema structure (without constraints)
def create_star_schema_tables(engine):
    metadata = MetaData()

    # Create the period dimension table without constraints
    dim_period = Table('dim_period', metadata,
                       Column('period_id', Integer),
                       Column('period_name', String))                                                                                                           

    # Create the organization unit dimension table without constraints
    dim_org_unit = Table('dim_organization_unit', metadata,
                         Column('org_unit_id', String),
                         Column('org_unit_name', String))

    # Create the dataset dimension table without constraints
    dim_dataset = Table('dim_dataset', metadata,
                        Column('dataset_id', String),
                        Column('dataset_name', String))

    # Create the fact data table without primary and foreign key constraints
    fact_data = Table('fact_data', metadata,
                  Column('fact_id', Integer),
                  Column('data_value', Float),
                  Column('period_id', String),
                  Column('org_unit_id', String),
                  Column('dataset_id', String))

    # Create all tables in the database
    try:
        metadata.create_all(engine)
        logger.info("Star schema tables created successfully.")
    except Exception as e:
        logger.error(f"Error creating star schema tables: {e}")


# Modified load_to_database function without constraints
# Modified load_to_database function with corrected query and improved handling of foreign keys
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
                    datasets_to_insert.append((data_value_set['dataset_id'],))

                    # Validate and prepare data for fact table
                    try:
                        data_value = float(data_value_set['data_value'])  # Ensure it's a float
                        # Temporarily store the data for later use
                        fact_data_to_insert.append((data_value_set['period'], org_unit_id, data_value_set['dataset_id'], data_value))
                    except ValueError:
                        logger.warning(f"Invalid data value encountered: {data_value_set['data_value']}. Skipping this entry.")

                # Insert into dim_period table
                conn.execute(text("""
                    INSERT INTO dim_period (period_name) 
                    VALUES (:period_name)
                    ON CONFLICT (period_name) DO NOTHING
                    """), [{'period_name': period[0]} for period in periods_to_insert])

                # Insert into dim_organization_unit table
                conn.execute(text("""
                    INSERT INTO dim_organization_unit (org_unit_id, org_unit_name) 
                    VALUES (:org_unit_id, :org_unit_name)
                    ON CONFLICT (org_unit_id) DO NOTHING
                    """), [{'org_unit_id': org_unit[0], 'org_unit_name': org_unit[1]} for org_unit in org_units_to_insert])

                # Insert into dim_dataset table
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


######### FUNCTION TO SAVE THE DATA INTO JSON FILE ########################
def save_data_value_sets_to_json(data_value_sets, filename):
    try:
        with open(filename, 'w') as json_file:
            json.dump(data_value_sets, json_file, indent=4)  # Write data to JSON file with indentation
        logger.info(f"Data value sets saved to {filename} successfully.")
    except Exception as e:
        logger.error(f"Error saving data value sets to JSON file: {e}")

################# MAIN FUNCION######################
def main(db_host, db_user, db_password, db_name, db_port):
    logger.info("Starting the data extraction process")
    
    # Only proceed if data is successfully fetched
    org_units = fetch_org_units()
    datasets = fetch_data_sets()
    periods = fetch_periods()
    
    if not org_units or not datasets:
        logger.error("Failed to fetch necessary data from API.")
        return

    logger.info("Metadata fetched successfully. Proceeding with database operations.")
    engine = create_engine(f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}")
    create_star_schema_tables(engine)

    # Fetch data value sets and process them
    data_value_sets = fetch_data_value_sets_from_datasets(datasets, periods, org_units)
    save_data_value_sets_to_json(data_value_sets, 'data_value_sets.json')
    load_to_database(data_value_sets, org_units, engine)


if __name__ == "__main__":
    db_host = 'localhost'
    db_user = 'postgres'
    db_password = 'newpassword'
    db_name = "dhis2"
    db_port = 5433
    all_in_one()
    main(db_host, db_user, db_password, db_name, db_port)
   
