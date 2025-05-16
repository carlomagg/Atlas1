# Location API Documentation

This module provides geographical hierarchy data (Countries, States, and Local Governments) with APIs for cascading location selection.

## API Endpoints

### 1. List all countries

- **Endpoint**: `/api/locations/countries/`
- **Method**: GET
- **Description**: Returns a list of all countries
- **Response Example**:
  ```json
  [
    {
      "code": "NG",
      "name": "Nigeria",
      "phone_code": "234",
      "flag": "https://flagcdn.com/ng.svg"
    },
    {
      "code": "US",
      "name": "United States of America",
      "phone_code": "+1",
      "flag": "https://flagcdn.com/us.svg"
    }
  ]
  ```

### 2. Get states for a specific country

- **Endpoint**: `/api/locations/states/by-country/{country_code}/`
- **Method**: GET
- **Description**: Returns all states/regions for the specified country code
- **Parameters**:
  - `country_code`: Two-letter country code (ISO 3166-1 alpha-2)
- **Example**: `/api/locations/states/by-country/NG/` (for Nigeria)
- **Response Example**:
  ```json
  [
    {
      "id": 1,
      "name": "Abia",
      "code": "AB",
      "country": "NG",
      "country_name": "Nigeria"
    },
    {
      "id": 2,
      "name": "Adamawa",
      "code": "AD",
      "country": "NG",
      "country_name": "Nigeria"
    }
  ]
  ```

### 3. Get local governments for a specific state

- **Endpoint**: `/api/locations/local-governments/by-state/{state_id}/`
- **Method**: GET
- **Description**: Returns all local government areas for the specified state ID
- **Parameters**:
  - `state_id`: Database ID of the state
- **Example**: `/api/locations/local-governments/by-state/1/` (for Abia state)
- **Response Example**:
  ```json
  [
    {
      "id": 1,
      "name": "Aba North",
      "code": null,
      "state": 1,
      "state_name": "Abia, Nigeria"
    },
    {
      "id": 2,
      "name": "Aba South",
      "code": null,
      "state": 1,
      "state_name": "Abia, Nigeria"
    }
  ]
  ```

## Frontend Implementation

To implement cascading selection in your frontend:

1. Load the list of countries when the page loads
2. When a user selects a country, fetch the states for that country
3. When a user selects a state, fetch the local governments for that state

Example (using JavaScript fetch API):

```javascript
// Fetch countries
fetch('/api/locations/countries/')
  .then(response => response.json())
  .then(countries => {
    // Populate country dropdown
  });

// When country is selected
countryDropdown.addEventListener('change', (e) => {
  const countryCode = e.target.value;
  fetch(`/api/locations/states/by-country/${countryCode}/`)
    .then(response => response.json())
    .then(states => {
      // Populate state dropdown
    });
});

// When state is selected
stateDropdown.addEventListener('change', (e) => {
  const stateId = e.target.value;
  fetch(`/api/locations/local-governments/by-state/${stateId}/`)
    .then(response => response.json())
    .then(localGovernments => {
      // Populate local government dropdown
    });
});
```

## Data Loading Commands

The following management commands are available to load location data:

### Load Nigeria Data

This command loads Nigeria's states and local government areas:

```bash
python manage.py load_nigeria_data
```

### Load Country Data

This command loads all countries from the django-countries package:

```bash
python manage.py load_countries
```

### Loading All Location Data

To load complete geographical hierarchy data, run both commands in this order:

```bash
python manage.py load_nigeria_data
python manage.py load_countries
```

## Models

The app uses the following models:

1. **Country**: Represents a country with code, name, phone_code, and flag
2. **State**: Represents a state/region within a country
3. **LocalGovernment**: Represents a local government area within a state

All models include `is_active` flags for easy management of available options. 