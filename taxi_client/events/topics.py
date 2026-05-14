from collections import defaultdict
from typing import Mapping

TOPICS: Mapping[str, str] = defaultdict(lambda: 'backlog.default', {
    "trip-search": "TRIP.SEARCH",
    "trip-canceled": "TRIP.CANCELED",
})
