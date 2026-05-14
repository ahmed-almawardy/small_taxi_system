#!/bin/sh

# start consumers in the background
python manage.py start_consume DRIVERS.TRIP.SEARCH
