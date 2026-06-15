from pymongo import MongoClient, GEOSPHERE, ASCENDING

client = MongoClient('mongodb://localhost:27017/')
db = client['gtfs_planner']


def setup_indexes():
    db.stops.create_index([('location', GEOSPHERE)])
    db.stops.create_index('stop_id', unique=True)
    db.stop_times.create_index([('stop_id', ASCENDING), ('departure_time', ASCENDING)])
    db.stop_times.create_index('trip_id')
    db.trips.create_index('trip_id', unique=True)
    db.calendar.create_index('service_id')
    db.routes.create_index('route_id', unique=True)
    print("Indexes created successfully.")
