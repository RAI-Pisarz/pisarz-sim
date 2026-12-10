# Simulators

This repository contains a number of simulators, designed to emulate machine control panels. 
These are python GUI programs with all functions described on screen. These scripts are located in "simulators" folder. 
To launch one simply run `python [simulator name]`. These scripts require tkinter library to run. 

These simulators have an http server running in the background. These can be interacted with http requests to retrieve information or send commands.

To retrieve information you may send request to `http://127.0.0.1:PORT/status`, which will return a list of all internal states of the simulator.

To send a command you may send a POST request to `http://127.0.0.1:PORT/keypress`, containing a JSON file. Below is an example request JSON file.

`{ key = "q", duration_ms = 750}`