#!/bin/sh
set -eu

kafka_topics() {
    timeout 10 /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 "$@"
}

topics='github.events swipes recommendations.served'

case "$1" in
    create)
        # Compose can invoke this hook before the broker accepts requests.
        attempts=0
        until kafka_topics --list >/dev/null; do
            attempts=$((attempts + 1))
            if [ "$attempts" -ge 10 ]; then
                echo 'Kafka did not become ready for topic creation.' >&2
                exit 1
            fi
            sleep 2
        done
        for topic in $topics; do
            kafka_topics --create --if-not-exists --topic "$topic" \
                --partitions 3 --replication-factor 1 --config retention.ms=604800000
        done
        ;;
    check)
        for topic in $topics; do
            description=$(kafka_topics --describe --topic "$topic")
            printf '%s\n' "$description" | grep -Eq "PartitionCount: ?3([[:space:]]|$)"
            printf '%s\n' "$description" | grep -Eq "retention\.ms[=:]604800000([,[:space:]]|$)"
        done
        ;;
    *) exit 2 ;;
esac
