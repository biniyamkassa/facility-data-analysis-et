import requests
import json
import pandas as pd
import logging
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
    org_units = []
    url = f"{BASE_URL}/api/organisationUnits.json"
    iteration_count = 0  # Added counter to prevent infinite loop

    while url and iteration_count < 100:  # Check the iteration limit
        try:
            iteration_count += 1
            logger.info(f"Fetching from URL: {url}")  # Log the URL
            response = session.get(url, timeout=30)  # 30 seconds timeout
            response.raise_for_status()  # Raise an exception for HTTP errors
            data = response.json()
            org_units.extend(data.get('organisationUnits', []))
            url = data['pager'].get('nextPage')
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching organization units: {e}")
            break
    
    if iteration_count >= 100:
        logger.warning("Reached maximum iteration limit for organization units.")
    return org_units

# Function to fetch all data elements with pagination
def fetch_data_elements():
    data_elements = []
    url = f"{BASE_URL}/api/dataElements.json"
    iteration_count = 0

    while url and iteration_count < 100:
        try:
            iteration_count += 1
            response = session.get(url)
            response.raise_for_status()  # Check for HTTP errors
            data = response.json()
            
            logger.info(f"Fetched {len(data.get('dataElements', []))} data elements from page {iteration_count}")
            
            if 'dataElements' not in data:
                logger.warning(f"Expected 'dataElements' key not found in response: {data}")
                break
            
            data_elements.extend(data['dataElements'])
            url = data['pager'].get('nextPage')
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching data elements: {e}")
            break

    logger.info(f"Total data elements fetched: {len(data_elements)}")
    return data_elements


# Function to fetch datasets
def fetch_data_sets():
    data_sets = []
    url = f"{BASE_URL}/api/dataSets.json"
    iteration_count = 0  # Added counter to prevent infinite loop
    
    while url and iteration_count < 100:  # Check the iteration limit
        try:
            iteration_count += 1
            logger.info(f"Fetching datasets from URL: {url}")  # Log the request URL
            response = session.get(url)  # Use session to make the request
            response.raise_for_status()  # Check for HTTP errors
            data = response.json()            
            if 'dataSets' in data:
                datasets_on_page = data['dataSets']
                logger.info(f"Fetched {len(datasets_on_page)} datasets from page {iteration_count}")
                data_sets.extend(datasets_on_page)  # Add datasets from this page
            else:
                logger.warning("No 'dataSets' found in response.")
            
            # Check if there is a next page
            url = data['pager'].get('nextPage', None)
            
            if not url:
                logger.info("No more pages to fetch.")
                break
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching datasets: {e}")
            break
    
    if iteration_count >= 100:
        logger.warning("Reached maximum iteration limit for datasets.")
    
    logger.info(f"Total datasets fetched: {len(data_sets)}")
    return data_sets
# Function to construct the API URL for analytics data

def construct_url(data_element_id, period, org_unit_id):
    url = f"{BASE_URL}/api/analytics.json?" \
          f"dimension=dx:{data_element_id}&" \
          f"dimension=pe:{period}&" \
          f"dimension=ou:{org_unit_id}&" \
          f"displayProperty=NAME"
    logger.debug(f"Constructed URL: {url}")
    return url 


# Function to fetch data from the constructed URL

def fetch_data(url):
    try:
        logger.info(f"Fetching data from URL: {url}")
        response = session.get(url, timeout=30)  # Set a timeout for the request
        response.raise_for_status()  # Will raise an exception for HTTP errors
        data = response.json()
        
        # Check if data is empty or malformed
        if 'rows' not in data:
            logger.warning(f"Response does not contain expected 'rows' key: {data}")
            return {}
        return data
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching data from {url}: {e}")
        return {}

# Modify the data loading function to provide better feedback on what data is being processed
def load_to_database(df, engine):
    # Convert DataFrame to the respective dimension and fact tables
    with engine.connect() as conn:
        for _, row in df.iterrows():
            try:
                # Insert into dimension tables
                conn.execute("INSERT INTO dim_period (period_name) VALUES (%s) ON CONFLICT DO NOTHING", (row['period'],))
                conn.execute("INSERT INTO dim_organization_unit (org_unit_name) VALUES (%s) ON CONFLICT DO NOTHING", (row['org_unit_name'],))
                conn.execute("INSERT INTO dim_data_element (data_element_name) VALUES (%s) ON CONFLICT DO NOTHING", (row['data_element_name'],))

                # Insert into fact table
                conn.execute("INSERT INTO fact_data (data_value, period_id, org_unit_id, data_element_id) VALUES (%s, "
                             "(SELECT period_id FROM dim_period WHERE period_name = %s), "
                             "(SELECT org_unit_id FROM dim_organization_unit WHERE org_unit_name = %s), "
                             "(SELECT data_element_id FROM dim_data_element WHERE data_element_name = %s))",
                             (row['data_value'], row['period'], row['org_unit_name'], row['data_element_name']))
                
                logger.debug(f"Loaded data for {row['org_unit_name']}, {row['period']}, {row['data_element_name']}")
            except Exception as e:
                logger.error(f"Error loading data for {row['org_unit_name']}, {row['period']}, {row['data_element_name']}: {e}")

        logger.info(f"Data successfully loaded into the database.")


# Function to process the fetched data into a list of dictionaries
def process_data(data):
    data_values = []
    if 'rows' in data:
        for row in data['rows']:
            period = row[0]
            org_unit_name = row[1]
            data_value = row[2]
            data_values.append({'period': period, 'org_unit_name': org_unit_name, 'data_value': data_value})
    return data_values

# Function to create a pandas DataFrame from the processed data
def create_dataframe(data_values):
    return pd.DataFrame(data_values)

# Function to create tables in PostgreSQL with Star Schema structure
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
def load_to_database(df, engine):
    # Convert DataFrame to the respective dimension and fact tables
    with engine.connect() as conn:
        for _, row in df.iterrows():
            # Insert into dimension tables
            conn.execute("INSERT INTO dim_period (period_name) VALUES (%s) ON CONFLICT DO NOTHING", (row['period'],))
            conn.execute("INSERT INTO dim_organization_unit (org_unit_name) VALUES (%s) ON CONFLICT DO NOTHING", (row['org_unit_name'],))
            conn.execute("INSERT INTO dim_data_element (data_element_name) VALUES (%s) ON CONFLICT DO NOTHING", (row['data_element_name'],))

            # Insert into fact table
            conn.execute("INSERT INTO fact_data (data_value, period_id, org_unit_id, data_element_id) VALUES (%s, "
                         "(SELECT period_id FROM dim_period WHERE period_name = %s), "
                         "(SELECT org_unit_id FROM dim_organization_unit WHERE org_unit_name = %s), "
                         "(SELECT data_element_id FROM dim_data_element WHERE data_element_name = %s))",
                         (row['data_value'], row['period'], row['org_unit_name'], row['data_element_name']))
        logger.info(f"Data successfully loaded into the database.")

# Main function to orchestrate the process
def main(db_host, db_user, db_password, db_name):
    logger.info("Starting the data extraction process")
    
    # Fetch organization units, data elements, and datasets
    org_units = fetch_org_units()
    data_elements = fetch_data_elements()
    data_sets = fetch_data_sets()

    if not org_units or not data_elements:
        logger.error("Failed to fetch necessary data from API.")
        return

    # Set up SQLAlchemy engine for PostgreSQL connection
    engine = create_engine(f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}")
    
    # Create tables if they don't exist
    create_star_schema_tables(engine)
    
    # Iterate over the fetched data to get analytics data
    for org_unit in org_units:
        org_unit_id = org_unit['id']
        org_unit_name = org_unit['displayName']
        
        for data_element in data_elements:
            data_element_id = data_element['id']
            data_element_name = data_element['displayName']
            # Construct the URL for the analytics data
            url = construct_url(data_element_id, '2024Q1', org_unit_id)  # Example period '2024Q1'            
            # Fetch data from DHIS2 API
            data = fetch_data(url)
            
            if data:
                # Process the fetched data into a list of dictionaries
                data_values = process_data(data)                
                # If data is present, create a DataFrame
                if data_values:
                    df = create_dataframe(data_values)                    
                    # Load the DataFrame into the database
                    load_to_database(df, engine)

# Example usage
if __name__ == "__main__":
    # Database connection parameters
    db_host = 'localhost'
    db_user = 'postgres'
    db_password = 'newpassword'
    db_name = "dhis2"
    db_port = "5433"  # Specify the new port
    main(db_host, db_user, db_password, db_name)
