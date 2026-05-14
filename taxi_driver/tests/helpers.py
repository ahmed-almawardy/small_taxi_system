# Deprecated

from datetime import datetime

from phonenumbers import (
    format_number,
    example_number_for_type,
)


def create_mobile_number(region, number_type, number_format):
    number = example_number_for_type(region, number_type)
    return format_number(number, number_format)


def prepare_notification_data(driverdb, no=1):
    if no > 1:
        return [
            {
                "driver_id": driverdb.id,
                "title": f"Notification No#{i}",
                "body": f"Notification body No#{i}",
                "sent_at": datetime.now(),
            }
            for i in range(no)
        ]
    return {
        "driver_id": 1,
        "title": "Notification No#1",
        "body": "Notification body No#1",
        "sent_at": datetime.now(),
    }
