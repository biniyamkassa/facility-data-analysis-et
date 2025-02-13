import requests
import logging
from requests.auth import HTTPBasicAuth
from datetime import datetime
from dateutil.relativedelta import relativedelta
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import json
# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Define API credentials and endpoints
BASE_URL = "https://hmis-staging.moh.gov.et"
USERNAME = "publicdb"  # Set your username here
PASSWORD = "Ba6i@Jr5"  # Set your password here

# Initialize the session object
session = requests.Session()

# Function to fetch datasets using the API with authentication
def fetch_data_sets():
    # Build the URL for fetching data
    url = f"{BASE_URL}/api/dataSets.json?fields=id,name,periodType,dataInputPeriods,dataSetElements(dataElement(id,name))"
    data_sets = []
    filter_names = ["Reproductive and Maternal Health", "Child Health"]  # Names to filter by

    while url:
        try:
            # Make a GET request to the API with basic authentication
            print(f"Fetching URL: {url}")  # Debugging line
            response = session.get(url, auth=HTTPBasicAuth(USERNAME, PASSWORD))
            response.raise_for_status()  # Raise an HTTPError for bad responses (4xx, 5xx)
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching data from {url}: {e}")
            break  # Exit the loop if there's an error

        # Get the JSON response from the API
        page_data = response.json()

        # Extract relevant fields and filter datasets
        for data_set in page_data.get('dataSets', []):
            data_set_name = data_set.get('name', "")  # Get the name of the dataset
            
            # Filter datasets by name
            if any(name in data_set_name for name in filter_names):
                data_set_info = {
                    'periodType': data_set.get('periodType'),
                    'dataInputPeriods': [
                        {
                            'id': period['period']['id'] if 'period' in period else None,
                            'name': period['period']['name'] if 'period' in period else None
                        }
                        for period in data_set.get('dataInputPeriods', [])
                    ],
                    'dataElements': [
                        {
                            'id': element['dataElement']['id'],
                            'name': element['dataElement']['name']
                        }
                        for element in data_set.get('dataSetElements', [])
                    ]
                }
                data_sets.append(data_set_info)

        # Update the URL to the next page if available
        url = page_data.get('pager', {}).get('nextPage')

    logger.info(f"Fetched a total of {len(data_sets)} filtered data sets.")
    return data_sets
def fetch_period_types():
    # Build the URL for fetching period types
    url = f"{BASE_URL}/api/periodTypes.json"
    period_types = []

    try:
        # Make a GET request to the API with basic authentication
        logger.info(f"Fetching URL: {url}")  # Debugging line
        response = session.get(url, auth=HTTPBasicAuth(USERNAME, PASSWORD))
        response.raise_for_status()  # Raise an HTTPError for bad responses (4xx, 5xx)
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching data from {url}: {e}")
        return period_types  # Return an empty list if there's an error

    # Get the JSON response from the API
    page_data = response.json()

    # Extract all period types
    for period_type in page_data.get('periodTypes', []):
        period_type_info = {
            'name': period_type.get('name'),
            'isoDuration': period_type.get('isoDuration'),
            'isoFormat': period_type.get('isoFormat'),
            'frequencyOrder': period_type.get('frequencyOrder')
        }
        period_types.append(period_type_info)

    logger.info(f"Fetched a total of {len(period_types)} period types.")
    return period_types
def fetch_period_types():
    """Fetch period types from the provided URL."""
    url = f"{BASE_URL}/api/periodTypes.json"
    period_types = []
    try:
        # Make a GET request to the API with basic authentication
        logger.info(f"Fetching URL: {url}")  # Debugging line
        response = session.get(url, auth=HTTPBasicAuth(USERNAME, PASSWORD))
        response.raise_for_status()  # Raise an HTTPError for bad responses (4xx, 5xx)
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching data from {url}: {e}")
        return period_types  # Return an empty list if there's an error

    # Get the JSON response from the API
    page_data = response.json()

    # Extract all period types
    for period_type in page_data.get('periodTypes', []):
        period_type_info = {
            'name': period_type.get('name'),
            'isoDuration': period_type.get('isoDuration'),
            'isoFormat': period_type.get('isoFormat'),
            'frequencyOrder': period_type.get('frequencyOrder')
        }
        period_types.append(period_type_info)

    logger.info(f"Fetched a total of {len(period_types)} period types.")
    return period_types

def fetch_datasets():
    """Fetch all datasets from DHIS2."""
    url = f"{BASE_URL}/dataSets.json?fields=id,name,periodType&paging=false"
    try:
        response = session.get(url, auth=HTTPBasicAuth(USERNAME, PASSWORD))
        response.raise_for_status()
        return response.json().get("dataSets", [])
    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching datasets: {e}")
        return []

def filter_datasets_by_period_type(datasets, period_types):
    """Filter datasets based on similarities in periodType."""
    # Create a mapping of periodType names from the period types
    period_type_names = {pt['name'] for pt in period_types}

    # Filter datasets whose periodType matches any of the fetched period types
    filtered_datasets = [dataset for dataset in datasets if dataset.get('periodType') in period_type_names]
    return filtered_datasets
# Function to fetch indicator groups
def fetch_indicator_groups():
    url = f"{BASE_URL}/api/indicatorGroups.json"
    indicator_groups = []
    
    while url:
        try:
            # Make a GET request to the API with basic authentication
            response = requests.get(url, auth=HTTPBasicAuth(USERNAME, PASSWORD))
            response.raise_for_status()  # Raise an HTTPError for bad responses (4xx, 5xx)
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching data from {url}: {e}")
            break  # Exit the loop if there's an error

        # Get the indicator group data from the current page
        page_data = response.json()

        # Add all indicator groups from the current page
        indicator_groups.extend(page_data.get('indicatorGroups', []))

        # Update the URL to the next page if available
        url = page_data.get('pager', {}).get('nextPage')
    
    logger.info(f"Fetched a total of {len(indicator_groups)} indicator groups.")
    return indicator_groups

# Function to fetch details of the specific indicators based on their IDs
def fetch_indicator_details(indicator_ids):
    indicators = []
    for indicator_id in indicator_ids:
        url = f"{BASE_URL}/api/indicators/{indicator_id}.json"
        try:
            # Make a GET request to the API for the indicator
            response = session.get(url, auth=HTTPBasicAuth(USERNAME, PASSWORD))
            response.raise_for_status()  # Raise an HTTPError for bad responses (4xx, 5xx)
            indicator_data = response.json()
            indicators.append(indicator_data)
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching indicator {indicator_id}: {e}")
    
    return indicators

# Function to fetch and filter maternal and child health indicators using the Analytics API
# Function to fetch and filter maternal and child health indicators using the Analytics API
def fetch_indicators_in_group(group_name="01 - Reproductive and Maternal Health"):
    # Step 1: Fetch all indicator groups
    indicator_groups = fetch_indicator_groups()

    # Step 2: Find the ID for "Reproductive and Maternal Health" group
    target_group_id = None
    for group in indicator_groups:
        if group.get('displayName') == group_name:
            target_group_id = group.get('id')
            break

    if not target_group_id:
        logger.error(f"Indicator group '{group_name}' not found.")
        return []

    # Step 3: Fetch the indicator group details using the group ID
    url = f"{BASE_URL}/api/indicatorGroups/{target_group_id}.json"
    try:
        response = session.get(url, auth=HTTPBasicAuth(USERNAME, PASSWORD))
        response.raise_for_status()  # Raise an HTTPError for bad responses (4xx, 5xx)
        group_data = response.json()

        # Extract only the indicator IDs
        indicator_ids = [indicator['id'] for indicator in group_data.get('indicators', [])]

        # Step 4: Fetch indicator details (names) using the indicator IDs
        indicators_details = fetch_indicator_details(indicator_ids)

        # Step 5: Combine the indicator IDs with their names
        indicators_with_names = []
        for indicator in indicators_details:
            indicator_info = {
                'id': indicator.get('id'),
                'name': indicator.get('name')  # Assuming 'name' is the key for the indicator's name
            }
            indicators_with_names.append(indicator_info)

        logger.info(f"Fetched a total of {len(indicators_with_names)} indicators for '{group_name}'.")
        return indicators_with_names

    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching indicator group data for '{group_name}': {e}")
        return []
# Function to fetch organization units by their target ID
# Function to fetch organization units by their target ID
def fetch_org_units(target_org_unit_id):
    url = f"{BASE_URL}/api/organisationUnits.json"
    org_units = []    
    page_counter = 0  # To track the number of pages fetched

    while url:
        try:
            # Make the API request
            response = session.get(url)
            response.raise_for_status()  # Raise error for any bad status codes
            
            logger.debug(f"Fetching page {page_counter + 1}: {url}")  # Debugging line to track the page
            page_counter += 1

            # Get the full response for debugging
            page_data = response.json()
            logger.debug(f"Full API response for page {page_counter}: {page_data}")

            # Look for the specific organization unit in the current page
            target_unit = next((unit for unit in page_data.get('organisationUnits', []) if unit['id'] == target_org_unit_id), None)
            
            if target_unit:
                # If the target unit is found, add it to the list and stop fetching further pages
                org_units.append(target_unit)
                logger.info(f"Found the target organization unit: {target_unit}")
                break  # Stop fetching more pages once the target unit is found
            else:
                logger.debug(f"Target organization unit with ID {target_org_unit_id} not found on this page.")
            
            # Update the URL to the next page if available
            url = page_data.get('pager', {}).get('nextPage')

            if not url:
                logger.info("No next page found. Finished fetching all pages.")
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed: {e}")
            break  # Stop the loop if a request error occurs

    if org_units:
        logger.info(f"Found the organization unit with ID: {target_org_unit_id}")
    else:
        logger.warning(f"Organization unit with ID {target_org_unit_id} not found.")
    
    return org_units  # Return the list of organization units, which will contain only the target unit if found
 # Return the list of organization units, which will contain only the target unit if found




# Function to check data availability for specific parameters (indicator, orgunit, period)
def check_specific_indicator_availability(indicator_id, org_unit_id, period):
    analytics_url = f"{BASE_URL}/api/40/analytics"  # Define the analytics URL here

    # Construct the dimensions string
    dimensions = [
        f'dx:{indicator_id}',  # Indicator ID
        f'pe:{period}',         # Period ID
        f'ou:{org_unit_id}'     # Organization unit ID
    ]

    params = {
        'dimension': ','.join(dimensions),  # Join dimensions with commas
        'outputType': 'json'                # Output in JSON format
    }

    try:
        response = session.get(analytics_url, params=params)
        logger.debug(f"Request URL: {analytics_url}")
        logger.debug(f"Request Params: {params}")
        
        if response.status_code == 200:
            data = response.json()
            logger.debug(f"Response Data: {data}")
            if 'rows' in data and data['rows']:
                logger.info(f"Data exists for indicator {indicator_id}, org unit {org_unit_id}, period {period}.")
                return True  # Data exists
            else:
                logger.warning(f"No data found for indicator {indicator_id}, org unit {org_unit_id}, period {period}.")
                return False  # No data
        else:
            logger.error(f"Failed to check data availability: {response.status_code} - {response.content}")
            return False  # Request failed
    except requests.exceptions.RequestException as e:
        logger.error(f"Error checking data availability for indicator {indicator_id}, org unit {org_unit_id}, period {period}: {e}")
        return False  # Exception during request


# Function to fetch data value sets when data is available
def fetch_indicator_value_sets(indicators, org_units, periods):
    indicator_value_sets = []
    
    # Assuming you have implemented the logic to fetch indicator value sets
    for indicator in indicators:
        for org_unit in org_units:
            for period in periods:
                # Fetch the data using your method (this is an example)
                analytics_url = f"{BASE_URL}/api/40/analytics"
                dimensions = [
                    f'dx:{indicator["id"]}',  # Indicator ID
                    f'pe:{period}',           # Period ID
                    f'ou:{org_unit["id"]}'    # Organization unit ID
                ]
                params = {
                    'dimension': ','.join(dimensions),
                    'outputType': 'json'
                }
                try:
                    response = session.get(analytics_url, params=params)
                    if response.status_code == 200:
                        data = response.json()
                        if 'rows' in data and data['rows']:
                            indicator_value_sets.extend(data['rows'])
                    else:
                        logger.error(f"Failed to fetch indicator value sets: {response.status_code} - {response.content}")
                except requests.exceptions.RequestException as e:
                    logger.error(f"Error fetching indicator value sets: {e}")
    
    return indicator_value_sets


def fetch_indicators_if_available(indicators, org_units, periods):
    # Validate inputs
    if not indicators or not org_units or not periods:
        print("Error: Indicators, organization units, and periods must be provided.")
        return []

    indicator_value_sets = []
    
    # Step 1: Check Indicator Availability for each combination of indicators, org units, and periods
    for indicator in indicators:
        for org_unit in org_units:
            if isinstance(org_unit, dict):  # Ensure org_unit is a dictionary
                org_unit_id = org_unit['id']  # Access the 'id' field from the dictionary
            else:
                # If org_unit is a string (just an ID), use it directly
                org_unit_id = org_unit

            for period in periods:
                # Ensure period is a dictionary and has the correct key
                if isinstance(period, dict) and 'periodid' in period:
                    period_id = period['periodid']
                else:
                    logger.error(f"Invalid period format: {period}")
                    continue

                # Step 2: Check if data exists for this combination
                if check_specific_indicator_availability(indicator['id'], org_unit_id, period_id):
                    # Step 3: If data exists, fetch data using fetch_indicator_value_sets
                    logger.info(f"Fetching data for indicator {indicator['id']}, org unit {org_unit_id}, period {period_id}.")
                    fetched_data = fetch_indicator_value_sets([indicator], [org_unit], [period_id])
                    indicator_value_sets.extend(fetched_data)

    print(f"Fetched {len(indicator_value_sets)} indicator value sets.")
    return indicator_value_sets
def save_to_json(data, filename="fetched_data.json"):
    """
    Save the provided data to a JSON file.

    Args:
        data (list/dict): The data to save.
        filename (str): The name of the output JSON file. Defaults to "fetched_data.json".
    """
    try:
        with open(filename, "w") as file:
            json.dump(data, file, indent=4)  # Write data to file with pretty formatting
        logger.info(f"Data successfully saved to {filename}")
    except Exception as e:
        logger.error(f"Error saving data to {filename}: {e}")
#=============PERIOD===================+++++++=
# Constants
ETHIOPIAN_YEAR_OFFSET = 8
ETHIOPIAN_MONTHS = [
    "Meskerem", "Tikimit", "Hidar", "Tahesas", "Tir", "Yekatit", "Megabit", 
    "Miazia", "Genbot", "Sene", "Hamle", "Nehase", "Pagume"
]

def ethiopian_to_gregorian(year, month, day):
  
    return datetime(year + ETHIOPIAN_YEAR_OFFSET, month, day)

def gregorian_to_ethiopian(date):
   
    return (date.year - ETHIOPIAN_YEAR_OFFSET, date.month, date.day)

def generate_periods(periodtype, year=None, start_date=None, end_date=None, period_group=['fixed']):
    """
    Generate periods based on the period type and additional parameters (Ethiopian calendar only).
    Supports both Fixed Periods and Relative Periods.
    Returns a list of dictionaries with 'periodname' and 'periodid'.
    """
    today = datetime.today()
    current_ethiopian_year = today.year - ETHIOPIAN_YEAR_OFFSET
    year = year if year else current_ethiopian_year  # Use default year if not specified

    all_periods = []

    # Iterate over each period group (relative, fixed, etc.)
    for group in period_group:
        periods = []

        if group == 'fixed':
            # Fixed Periods
            if periodtype == 'daily':
                start_date = ethiopian_to_gregorian(year, 1, 1) if not start_date else start_date
                end_date = ethiopian_to_gregorian(year, 13, 6) if not end_date else end_date

                current_date = start_date
                while current_date <= end_date:
                    eth_year, eth_month, eth_day = gregorian_to_ethiopian(current_date)
                    periodname = f"{eth_year}-{eth_month:02d}-{eth_day:02d}"
                    periodid = f"{eth_year}{eth_month:02d}{eth_day:02d}"
                    periods.append({"periodname": periodname, "periodid": periodid})
                    current_date += timedelta(days=1)

            elif periodtype == 'Weekly':
                start_date = ethiopian_to_gregorian(year, 1, 1) if not start_date else start_date
                end_date = ethiopian_to_gregorian(year, 13, 6) if not end_date else end_date

                current_date = start_date
                while current_date <= end_date:
                    end_week = current_date + timedelta(days=6)  # 7 days = 1 week
                    eth_start = gregorian_to_ethiopian(current_date)
                    eth_end = gregorian_to_ethiopian(end_week)
                    periodname = f"{eth_start[0]}-{eth_start[1]:02d}-{eth_start[2]:02d} to {eth_end[0]}-{eth_end[1]:02d}-{eth_end[2]:02d}"
                    periodid = f"{eth_start[0]}{eth_start[1]:02d}{eth_start[2]:02d}"
                    periods.append({"periodname": periodname, "periodid": periodid})
                    current_date += timedelta(days=7)

            elif periodtype == 'BiWeekly':
                start_date = ethiopian_to_gregorian(year, 1, 1) if not start_date else start_date
                end_date = ethiopian_to_gregorian(year, 13, 6) if not end_date else end_date

                current_date = start_date
                while current_date <= end_date:
                    end_biweek = current_date + timedelta(days=13)  # 14 days = 2 weeks
                    eth_start = gregorian_to_ethiopian(current_date)
                    eth_end = gregorian_to_ethiopian(end_biweek)
                    periodname = f"{eth_start[0]}-{eth_start[1]:02d}-{eth_start[2]:02d} to {eth_end[0]}-{eth_end[1]:02d}-{eth_end[2]:02d}"
                    periodid = f"{eth_start[0]}{eth_start[1]:02d}{eth_start[2]:02d}"
                    periods.append({"periodname": periodname, "periodid": periodid})
                    current_date += timedelta(days=14)

            elif periodtype == 'Monthly':
                # Generate periods for the last 10 years
                for year_offset in range(10):
                    target_year = current_ethiopian_year - year_offset
                    for month_index, month in enumerate(ETHIOPIAN_MONTHS, start=1):
                        periodname = f"{month} {target_year}"
                        periodid = f"{target_year}{month_index:02d}"  # e.g., 201501 for Meskerem 2015
                        periods.append({"periodname": periodname, "periodid": periodid})

            elif periodtype == 'bi-monthly':
                for year_offset in range(10):
                    target_year = current_ethiopian_year - year_offset
                    for i in range(0, len(ETHIOPIAN_MONTHS), 2):
                        periodname = f"{ETHIOPIAN_MONTHS[i]}-{ETHIOPIAN_MONTHS[i+1]} {target_year}"
                        periodid = f"{target_year}{(i+1):02d}"  # e.g., 201501 for Meskerem-Tikimit 2015
                        periods.append({"periodname": periodname, "periodid": periodid})

            elif periodtype == 'quarterly':
                # Generate periods for the last 10 years
                for year_offset in range(10):
                    target_year = current_ethiopian_year - year_offset
                    quarters = [
                        ("Q1", ethiopian_to_gregorian(target_year, 1, 1), ethiopian_to_gregorian(target_year, 3, 30)),
                        ("Q2", ethiopian_to_gregorian(target_year, 4, 1), ethiopian_to_gregorian(target_year, 6, 30)),
                        ("Q3", ethiopian_to_gregorian(target_year, 7, 1), ethiopian_to_gregorian(target_year, 9, 30)),
                        ("Q4", ethiopian_to_gregorian(target_year, 10, 1), ethiopian_to_gregorian(target_year, 12, 30))
                    ]
                    
                    for quarter_index, quarter in enumerate(quarters, start=1):
                        periodname = f"{quarter[0]} {target_year}: {quarter[1].strftime('%B')}-{quarter[2].strftime('%B')}"
                        periodid = f"{target_year}{quarter_index:02d}"  # e.g., 201501 for Q1 2015
                        periods.append({"periodname": periodname, "periodid": periodid})

            elif periodtype == 'SixMonthly':
                # Generate periods for the last 10 years
                for year_offset in range(10):
                    target_year = current_ethiopian_year - year_offset
                    six_monthly_periods = [
                        ("H1", ethiopian_to_gregorian(target_year, 4, 1), ethiopian_to_gregorian(target_year, 9, 30)),
                        ("H2", ethiopian_to_gregorian(target_year, 10, 1), ethiopian_to_gregorian(target_year, 13, 6))  # Pagume
                    ]

                    for period_index, period in enumerate(six_monthly_periods, start=1):
                        periodname = f"{period[0]} {target_year}: {period[1].strftime('%B')}-{period[2].strftime('%B')}"
                        periodid = f"{target_year}{period_index:02d}"  # e.g., 201501 for H1 2015
                        periods.append({"periodname": periodname, "periodid": periodid})

            elif periodtype == 'yearly':
                # Generate periods for the last 10 years
                for year_offset in range(10):
                    target_year = current_ethiopian_year - year_offset
                    periodname = f"{target_year}"
                    periodid = f"{target_year}"  # e.g., 2015 for the year 2015
                    periods.append({"periodname": periodname, "periodid": periodid})

        elif group == 'relative': 
            # Relative Periods
            if periodtype == 'Monthly':
                # Last Month
                periods.append({
                    "periodname": "LAST_MONTH",
                    "periodid": "LAST_MONTH"
                })

                # This Month
                periods.append({
                    "periodname": "THIS_MONTH",
                    "periodid": "THIS_MONTH"
                })

                # This Month
                periods.append({
                    "periodname": "THIS_3_MONTHS",
                    "periodid": "LAST_3_MONTHS"
                })

                # Last 6 Months
                periods.append({
                    "periodname": "LAST_6_MONTHS",
                    "periodid": "LAST_6_MONTHS"
                })

                # Last 12 Months
                periods.append({
                    "periodname": "LAST_12_MONTHS",
                    "periodid": "LAST_12_MONTHS"
                })

        else:
            print(f"Unsupported period group: {group}")

        all_periods.extend(periods)  # Collect all periods for both 'relative' and 'fixed'

    return all_periods


if __name__ == "__main__":
    print("Starting data fetching...")  
    data_sets = fetch_data_sets()
    logger.info(f"Filtered Data sets fetched: {data_sets[:5]}")  
    print("Fetching completed.") 
    periods = generate_periods('Monthly', period_group=['fixed', 'relative'])
    # print(generate_periods('Monthly', period_group='relative'))
    # Fetch indicator groups
    indicator_groups = fetch_indicator_groups()
    logger.info(f"Indicator groups fetched: {indicator_groups[:5]}")  # Just print the first 5 filtered indicator groups as an example
    # Fetch indicators specifically for "Reproductive and Maternal Health" group
    indicators_in_group = fetch_indicators_in_group("01 - Reproductive and Maternal Health")
    logger.info(f"Filtered Indicators for 'Reproductive and Maternal Health' fetched: {indicators_in_group[:5]}")  # Just print the first 5 indicators as an example
    # Step 4: Fetch periods
     # Example usage for quarterly and six-monthly periods
 


    logger.info(f"Periods fetched: {periods}")
    
    # Step 5: Fetch organization units (example organization unit ID)
    target_org_unit_id = "QeomUYeJijB"  # Replace with the actual org unit ID
    org_units = fetch_org_units(target_org_unit_id)
    logger.info(f"Organization units fetched: {org_units}")
    
      # Step 6: Fetch data values for the indicators and organization unit
    # Step 6: Fetch data values for the indicators and organization unit
    indicator_ids = indicators_in_group  # Pass the entire list of dictionaries
    ind_data_values = fetch_indicators_if_available(indicator_ids, org_units, periods)
    # Step 7: Save the fetched data to a JSON file
    save_to_json(ind_data_values, "fetched_data.json")  # Save data to JSON file

    logger.info(f"Fetched {len(ind_data_values)} data values.")  # Print the count of fetched data values
    
    period_types = fetch_period_types()
    # Filter datasets based on periodType similarities
    filtered_datasets = filter_datasets_by_period_type(data_sets, period_types)
    print("Fetching completed.")  # Added for debugging
