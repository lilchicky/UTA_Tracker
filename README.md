# Simple widget to display (at present) Utah Transit Authority trip data!
Running the program opens a window that lets you select a route, then a stop from that route, to get the next departure times in each direction (if available).
Currently is only used for UTA data, but not a lot of stuff is hard coded, so you could probably pretty easily adjust it to work with most stuff. If protobuf/GTFS data
is pretty standardized, then you could maybe even just update the URLs in config and run it.

<img width="1187" height="823" alt="image" src="https://github.com/user-attachments/assets/c6631502-168e-42ec-8b73-ec2ce64e94a0" />

## Some details:
- Config file gives control over how certain words in route/stop names are formatted, as well as control over logger settings.
- Controller serves as a middle man providing logic stuff to the UI. For example, it is responsible for providing the UI with updated GTFS data. When ran, it creates
a worker on a seperate thread to gather the data, letting you interact with the window and whatnot while its loading (and also sending progress info to the UI).
    - The controller will try to retrieve live data, but if it fails for whatever reason, it will fall back to the downloaded static data. Should this ALSO fail, errors
    are printed to the status widget in the UI.
- GTFS data handler is responsible for all the heavy lifting related to HTTP requests for GTFS data, translating it, and preparing it for use in the rest of the program.
- Logger is just a logger. Lets me set up custom formatting and custom log handling in a set place.
- UI is just a PyQt UI, styled with the QSS file.
    - The search widget is responsible for the route and stop search, as well as emitting the selected stop to be used by other widgets.
    - The stop info widget takes a stop and gets next departures for that stop, then formats them on the UI.
- Transit contains 3 objects, each storing important data about trips and whatnot.
    - Routes are at the top of the chain. They contain a list of trips currently associated with that route, which is populated by the controller on refresh. They also contain
    basically dummy stops that represent every unique stop found within the trips associated with that route.
    - Trips represent every unique trip out there. A trip might represent something like a vehicle following a certain route. Trips contain a list of stops planned for that trip, with arrival and departure times.
    - Stops represent an individual instance of a stop, with each one having a name, arrival time, departure time, etc. Stops are the lowest on the chain, and are where you get all the updated information about next departures and stuff.

In the future, I would love to fill the empty little spot with a live map as well, or at least one that shows the location of the stop and stuff. The code is set up to save vehicle data, so it wouldn't be terribly hard.
