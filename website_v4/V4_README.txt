GPS Explorer V4 is a GNSS research project for visualizing GPS satellites, terrain, and possible signal obstructions.

How to Run the Project

1. Extract the ZIP File

Download and extract the ZIP file to your computer.

Make sure Python and Jupyter Lab are installed.

2. Open Jupyter Lab

Open PowerShell in the extracted project folder and run:

jupyter lab

Jupyter Lab will open in your browser.

3. Open a Terminal in Jupyter Lab

Click File → New → Terminal.

Make sure you are in the main project folder (gps-source-code).

4. Create and Activate the Environment

For the first run, create the environment:

python -m venv gpsenv

Activate it:

.\gpsenv\Scripts\Activate.ps1

If the Jupyter terminal uses CMD instead of PowerShell:

gpsenv\Scripts\activate.bat

Install the required libraries (first run only):

python -m pip install -r requirements.txt

5. Start the Website

cd website_v4
python -m uvicorn v4_server:app --host 127.0.0.1 --port 8004

6. Open GPS Explorer V4

Open this address in your browser:

http://127.0.0.1:8004/

Keep the terminal running while using the website.

To stop the server, press Ctrl + C.

Project Features

Interactive GPS satellite visualization
Satellite positions and orbital trajectories
Terrain and DEM horizon analysis
3D Horizon Cone

Purdue University Northwest campus map and building analysis

Note: Internet access and local terrain data may be required for some features. 