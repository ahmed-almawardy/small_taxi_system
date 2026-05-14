#!/bin/bash


echo  "wait to kafka to be ready"
until kafka-topics --bootstrap-server localhost:9092 --list > /dev/null 2>&1; do
  echo  "wait to kafka to be ready, sleeping for 5 seconds"
  sleep 5
done

echo  "kafka ready.."
echo  "creating topics if not exists"
kafka-topics \
        --create \
        --if-not-exists \
        --partitions 3 \
        --topic TRIP.SEARCH \
        --replication-factor 1 \
        --bootstrap-server localhost:9092


kafka-topics \
        --create \
        --if-not-exists \
        --partitions 3 \
        --topic DRIVERS.TRIP.SEARCH \
        --replication-factor 1 \
        --bootstrap-server localhost:9092


kafka-topics \
        --create \
        --if-not-exists \
        --partitions 3 \
        --topic TRIP.CANCELED \
        --replication-factor 1 \
        --bootstrap-server localhost:9092


echo "Topics created successfully."
