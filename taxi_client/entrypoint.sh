#!/bin/sh

chmod 755 events/start_consumers.sh

./events/start_consumers.sh &

exec python manage.py runserver 0.0.0.0:8001