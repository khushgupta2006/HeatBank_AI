# HEATBANK AI

The seven-page PDF is the competition entry. Fill the college, team, officially nominated mentor, member names, roles and streams on page 1. Save a copy as TeamName_CollegeName.pdf using your registered names. The PowerPoint has editable text and tables. Its schematic and plot images preserve the PDF figures. Replace the bracketed details and remove unused rows before exporting.

## Run locally

Extract this directory first. Use Python 3.12 with NumPy. From this directory run

    python -m pip install -r requirements.txt
    python heatbank.py
    python rate_test.py
    python test_model.py
    python dashboard.py

Open http://127.0.0.1:8765/ in a browser and change the inputs. Press Ctrl+C in the terminal to stop. The included fitted models allow the dashboard to run without retraining. Demo.html is a static first-day view. Its Run button needs the local server. The simulator does not communicate with hardware.

## Reproduce the case

Use default inputs and 19 days for the comparison. For a single afternoon choose one day and 16.25 as the decimal hour. The inlet traces use 0 when the hot line is off and 25 when the clean line is idle. The first row of a day starts at midnight. Thermal state fields refer to the end of each interval. Capacity multiplier scales the active mass at constant conductance. Adjusted parameters change the simulated plant and inputs while the fitted coefficients remain fixed.

## Files and units

- heatbank.py builds synthetic.csv, fits the forecasts, writes models.json, forecast_scores.csv, summary.json, results.csv and one interval CSV per strategy. Running it again overwrites those outputs. It uses NumPy with purpose-built tree regression, bootstrap forests and gradient boosting. No network or paid API is required after installation.
- synthetic.csv holds 100 days of scheduled, actual and sensor values. Flows are in kg/s, temperatures in degrees Celsius and time in decimal hours.
- Direct, Water, PCM and Predictive are the four primary strategies. Schedule uses a schedule-only forecast with 92.5% expected source availability. No reserve reproduces the first forecast rule. Available, demand, direct, charge, discharge, loss and useful are thermal kWh per quarter hour. Pump, controls and backup are electrical kWh. Inventory is the signed state above 35 degrees Celsius. Forecast and actual supply and demand fields sum the following six hours.
- forecast_scores.csv reports validation and test errors. results.csv and summary.json contain all 19 cases for six strategies. CO2 is kg using the historical CEA factor. Shutdown and interrupted cases leave original production plans in place. Dispatch uses simulated physical signals without sensor error. Forecasts receive noisy observations. All profiles and outcomes are synthetic.
- rate_test.py isolates constant inputs for charge and release timing. constant_cycle.csv is a controlled numerical test. Its forecast columns are irrelevant because the test uses simple control.
- test_model.py checks enthalpy inversion, balances, state and temperature limits, a zero-source case, leakage from future observations and dashboard recalculation. The main simulator additionally checks per-step energy constraints.
- Prototype_Budget.xlsx contains changeable cost allowances. The engineering report includes the design basis, case definitions, model limitations, reference links and supervised validation plan.

Treat the bench plan as a concept requiring laboratory engineering review. The plant comparison assumes a resistance heater. Do not apply the grid result to a fuel-fired boiler.