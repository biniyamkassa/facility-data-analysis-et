import requests
import logging
import psycopg2
from psycopg2 import sql
import pandas as pd
from sqlalchemy import create_engine, Table, MetaData, Column, Integer, String, Float, ForeignKey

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
    """
    Function to fetch organization units from the DHIS2 API with pagination support.
    It will handle fetching data in multiple pages until all organization units are retrieved.

    Returns:
        list: A list of organization units fetched from the DHIS2 system.
    """
    org_units = []  # Initialize list to hold organization units
    url = f"{BASE_URL}/api/organisationUnits.json"  # API endpoint to fetch organization units
    iteration_count = 0  # Counter to track pagination
    
    # Loop to handle pagination (up to a maximum of 100 pages)
    while url and iteration_count < 100:
        try:
            iteration_count += 1
            logger.info(f"Fetching organization units from URL: {url}")  # Log the request URL
            response = session.get(url, timeout=30)  # Use session to make the request with a timeout
            response.raise_for_status()  # Check for HTTP errors

            # Parse the JSON response
            data = response.json()
            
            # Ensure 'organisationUnits' key is present in the response
            if 'organisationUnits' in data:
                org_units_on_page = data['organisationUnits']
                logger.info(f"Fetched {len(org_units_on_page)} organization units from page {iteration_count}")
                org_units.extend(org_units_on_page)  # Add organization units from this page to the list
            else:
                logger.warning(f"No 'organisationUnits' found in response from page {iteration_count}.")
            
            # Check if there is a next page, if not break the loop
            url = data['pager'].get('nextPage', None)
            
            # If no more pages, exit the loop
            if not url:
                logger.info("No more pages to fetch for organization units.")
                break
        
        except requests.exceptions.RequestException as e:
            # Handle request exceptions and log the error
            logger.error(f"Error fetching organization units from page {iteration_count}: {e}")
            break
    
    # After fetching organization units, log the total number of units
    logger.info(f"Total organization units fetched: {len(org_units)}")
    
    # Return the list of organization units fetched
    return org_units


# Function to fetch all data elements with pagination
def fetch_data_elements():
    """
    Function to fetch data elements from the DHIS2 API with pagination support.
    It will handle fetching data in multiple pages until all data elements are retrieved.

    Returns:
        list: A list of data elements fetched from the DHIS2 system.
    """
    data_elements = []  # Initialize list to hold the data elements
    url = f"{BASE_URL}/api/dataElements.json"  # API endpoint to fetch data elements
    iteration_count = 0  # Counter to track pagination
    
    # Loop to handle pagination (up to a maximum of 100 pages)
    while url and iteration_count < 100:
        try:
            iteration_count += 1
            logger.info(f"Fetching data elements from URL: {url}")  # Log the request URL
            response = session.get(url)  # Use session to make the request
            response.raise_for_status()  # Check for HTTP errors

            # Parse the JSON response
            data = response.json()
            
            # Ensure 'dataElements' key is present in the response
            if 'dataElements' in data:
                data_elements_on_page = data['dataElements']
                logger.info(f"Fetched {len(data_elements_on_page)} data elements from page {iteration_count}")
                data_elements.extend(data_elements_on_page)  # Add data elements from this page to the list
            else:
                logger.warning(f"No 'dataElements' found in response from page {iteration_count}.")
            
            # Check if there is a next page, if not break the loop
            url = data['pager'].get('nextPage', None)
            
            # If no more pages, exit the loop
            if not url:
                logger.info("No more pages to fetch for data elements.")
                break
        
        except requests.exceptions.RequestException as e:
            # Handle request exceptions and log the error
            logger.error(f"Error fetching data elements from page {iteration_count}: {e}")
            break
    
    # After fetching data elements, log the total number of elements
    logger.info(f"Total data elements fetched: {len(data_elements)}")
    
    # Return the list of data elements fetched
    return data_elements


# Function to fetch data value sets
# Function to fetch data value sets for specific data elements, org units, and periods
def fetch_data_value_sets(data_elements, org_units, periods):
    """
    Function to fetch data value sets for each data element, organization unit, and period.
    It fetches the data values from the DHIS2 API for each combination of these parameters.

    Returns:
        list: A list of dictionaries containing data values for the requested data elements, org units, and periods.
    """
    data_value_sets = []  # Initialize list to hold data value sets
    url = f"{BASE_URL}/api/dataValueSets.json"  # API endpoint to fetch data value sets
    
    for org_unit in org_units:
        for data_element in data_elements:
            for period in periods:
                try:
                    logger.info(f"Fetching data value set for data element: {data_element['id']}, org unit: {org_unit['id']}, period: {period}")
                    response = session.get(url, params={
                        'dataElement': data_element['id'],
                        'orgUnit': org_unit['id'],
                        'period': period
                    })
                    response.raise_for_status()  # Check for HTTP errors

                    # Parse the JSON response
                    data = response.json()

                    # If data values exist for the given combination, add them to the list
                    if 'dataValues' in data:
                        for data_value in data['dataValues']:
                            data_value_sets.append({
                                'data_element_id': data_element['id'],
                                'org_unit_id': org_unit['id'],
                                'period': period,
                                'data_value': data_value['value']
                            })
                    else:
                        logger.warning(f"No data values found for data element {data_element['id']}, org unit {org_unit['id']}, period {period}.")
                except requests.exceptions.RequestException as e:
                    logger.error(f"Error fetching data value set for data element {data_element['id']}, org unit {org_unit['id']}, period {period}: {e}")

    # Return the list of data value sets
    logger.info(f"Fetched {len(data_value_sets)} data value sets.")
    return data_value_sets
 
# Function to fetch periods from DHIS2 API (you will need this for your data value set query)
def fetch_periods():
    # Placeholder function to fetch periods from DHIS2 API. You need to implement it.
    return ['2024Q1']

# Function to fetch datasets
def fetch_data_sets():
    """
    Function to fetch datasets from the DHIS2 API with pagination support.
    It will handle fetching data in multiple pages until all datasets are retrieved.

    Returns:
        list: A list of datasets fetched from the DHIS2 system.
    """
    data_sets = []  # Initialize list to hold the datasets
    url = f"{BASE_URL}/api/dataSets.json"  # API endpoint to fetch datasets
    iteration_count = 0  # Counter to track pagination
    
    
    # Loop to handle pagination (up to a maximum of 100 pages)
    while url and iteration_count < 100:
        try:
            iteration_count += 1
            logger.info(f"Fetching datasets from URL: {url}")  # Log the request URL
            response = session.get(url)  # Use session to make the request
            response.raise_for_status()  # Check for HTTP errors

            # Parse the JSON response
            data = response.json()
            
            # Ensure 'dataSets' key is present in the response
            if 'dataSets' in data:
                datasets_on_page = data['dataSets']
                logger.info(f"Fetched {len(datasets_on_page)} datasets from page {iteration_count}")
                data_sets.extend(datasets_on_page)  # Add datasets from this page to the list
            else:
                logger.warning(f"No 'dataSets' found in response from page {iteration_count}.")
            
            # Check if there is a next page, if not break the loop
            url = data['pager'].get('nextPage', None)
            
            # If no more pages, exit the loop
            if not url:
                logger.info("No more pages to fetch for datasets.")
                break
        
        except requests.exceptions.RequestException as e:
            # Handle request exceptions and log the error
            logger.error(f"Error fetching datasets from page {iteration_count}: {e}")
            break
    
    # After fetching datasets, log the total number of datasets
    logger.info(f"Total datasets fetched: {len(data_sets)}")
    
    # Return the list of datasets fetched
    return data_sets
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

    return indicators

# All-in-One function to fetch and print datasets, data elements, org units, and periods
def all_in_one():
    # Fetch the data
    data_sets = fetch_data_sets()
    data_elements = fetch_data_elements()
    org_units = fetch_org_units()
    periods = fetch_periods()  # Fetch the periods you need for the data value sets
   # Fetch data value sets using the new function
    data_value_sets = fetch_data_value_sets(data_elements, org_units, periods)
    # Print the fetched data
    if data_sets:
        print("Data Sets:")
        for dataset in data_sets:
            print(f"Data Set ID: {dataset['id']}")
            print(f"Name: {dataset['displayName']}")
            print(f"Short Name: {dataset.get('shortName', 'N/A')}")
            print(f"Description: {dataset.get('description', 'N/A')}")
            print("="*50)
    else:
        print("No data sets found.")

    if data_elements:
        print("\nData Elements:")
        for data_element in data_elements:
            print(f"Data Element ID: {data_element['id']}")
            print(f"Name: {data_element['displayName']}")
            print(f"Short Name: {data_element.get('shortName', 'N/A')}")
            print("="*50)
    else:
        print("No data elements found.")
    
    if org_units:
        print("\nOrganization Units:")
        for org_unit in org_units:
            print(f"Org Unit ID: {org_unit['id']}")
            print(f"Name: {org_unit['displayName']}")
            print("="*50)
    else:
        print("No organization units found.")

    if data_value_sets:
        print("\nData Value Sets:")
        for data_value_set in data_value_sets:
            print(f"Data Element ID: {data_value_set['data_element_id']}")
            print(f"Org Unit ID: {data_value_set['org_unit_id']}")
            print(f"Period: {data_value_set['period']}")
            print(f"Data Value: {data_value_set['data_value']}")
            print("="*50)
    
   
# Create tables in PostgreSQL with Star Schema structure
def create_star_schema_tables(engine):
    metadata = MetaData()

    # Dimension tables
    dim_period = Table('dim_period', metadata,
                       Column('period_id', Integer, primary_key=True),
                       Column('period_name', String))
    
    dim_org_unit = Table('dim_organization_unit', metadata,
                         Column('org_unit_id', Integer, primary_key=True),
                         Column('org_unit_name', String))
    
    dim_data_element = Table('dim_data_element', metadata,
                             Column('data_element_id', Integer, primary_key=True),
                             Column('data_element_name', String))

    # Fact table
    fact_data = Table('fact_data', metadata,
                      Column('fact_id', Integer, primary_key=True),
                      Column('data_value', Float),
                      Column('period_id', Integer, ForeignKey('dim_period.period_id')),
                      Column('org_unit_id', Integer, ForeignKey('dim_organization_unit.org_unit_id')),
                      Column('data_element_id', Integer, ForeignKey('dim_data_element.data_element_id')))
    
    # Create all tables
    metadata.create_all(engine)

# Function to load data into the fact and dimension tables
# Function to load data into the fact and dimension tables
def load_to_database(data_value_sets, engine):
    with engine.connect() as conn:
        for data_value_set in data_value_sets:
            try:
                # Insert into dim_period if not exists
                conn.execute("""
                    INSERT INTO dim_period (period_name) 
                    VALUES (%s) 
                    ON CONFLICT (period_name) DO NOTHING
                    """, (data_value_set['period'],))

                # Insert into dim_organization_unit if not exists
                conn.execute("""
                    INSERT INTO dim_organization_unit (org_unit_name) 
                    VALUES (%s) 
                    ON CONFLICT (org_unit_name) DO NOTHING
                    """, (data_value_set['org_unit_id'],))

                # Insert into dim_data_element if not exists
                conn.execute("""
                    INSERT INTO dim_data_element (data_element_name) 
                    VALUES (%s) 
                    ON CONFLICT (data_element_name) DO NOTHING
                    """, (data_value_set['data_element_id'],))

                # Ensure foreign keys exist
                period_id = conn.execute("SELECT period_id FROM dim_period WHERE period_name = %s", (data_value_set['period'],)).fetchone()
                org_unit_id = conn.execute("SELECT org_unit_id FROM dim_organization_unit WHERE org_unit_name = %s", (data_value_set['org_unit_id'],)).fetchone()
                data_element_id = conn.execute("SELECT data_element_id FROM dim_data_element WHERE data_element_name = %s", (data_value_set['data_element_id'],)).fetchone()

                if not period_id or not org_unit_id or not data_element_id:
                    raise ValueError(f"Foreign key not found for {data_value_set['period']}, {data_value_set['org_unit_id']}, {data_value_set['data_element_id']}")

                # Insert into fact table with foreign keys
                conn.execute("""
                    INSERT INTO fact_data (data_value, period_id, org_unit_id, data_element_id) 
                    VALUES (%s, %s, %s, %s)
                    """, (data_value_set['data_value'], period_id[0], org_unit_id[0], data_element_id[0]))

                logger.debug(f"Successfully inserted data for {data_value_set['org_unit_id']}, {data_value_set['period']}, {data_value_set['data_element_id']}")
            except Exception as e:
                logger.error(f"Error loading data for {data_value_set['org_unit_id']}, {data_value_set['period']}, {data_value_set['data_element_id']}: {e}")

        logger.info(f"Data successfully loaded into the database.")
# Main function to orchestrate the process
def main(db_host, db_user, db_password, db_name, db_port):
    logger.info("Starting the data extraction process")
    
    # Fetch organization units, data elements, and datasets
    org_units = fetch_org_units()
    data_elements = fetch_data_elements()
    data_sets = fetch_data_sets()

    if not org_units or not data_elements:
        logger.error("Failed to fetch necessary data from API.")
        return
    # Set up SQLAlchemy engine for PostgreSQL connection with db_port included
    engine = create_engine(f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}")
     # Create tables if they don't exist
    create_star_schema_tables(engine)
    ## Fetch organization units, data elements, and datasets
    org_units = fetch_org_units()
    data_elements = fetch_data_elements()
    periods = ['2024Q1']  # Example periods, you can replace it with your actual periods.

    if not org_units or not data_elements:
        logger.error("Failed to fetch necessary data from API.")
        return
   # Fetch data value sets
    data_value_sets = fetch_data_value_sets(data_elements, org_units, periods)
    # Create DataFrame
    df = pd.DataFrame(data_value_sets)    
    # Load data into the database
    load_to_database(df, engine)

# Example usage
if __name__ == "__main__":
    # Database connection parameters
    db_host = 'localhost'
    db_user = 'postgres'
    db_password = 'newpassword'
    db_name = "dhis2"
    # Specify the database port
    db_port = 5433
    all_in_one()
    

    main(db_host, db_user, db_password, db_name, db_port)
