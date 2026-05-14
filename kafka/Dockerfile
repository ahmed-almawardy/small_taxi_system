FROM confluentinc/cp-kafka:7.7.8

WORKDIR /appbroker/

COPY --chmod=755 kafka_topics_init.sh .
COPY --chmod=755 docker-entrypoint.sh .

ENTRYPOINT ["./docker-entrypoint.sh"]

