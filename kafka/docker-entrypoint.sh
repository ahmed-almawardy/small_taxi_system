#!/bin/bash

#Start Kafka in background
/etc/confluent/docker/run &

#Wait and create topics
./kafka_topics_init.sh

#with no arguments waits for all background jobs (&) started by the current shell
wait