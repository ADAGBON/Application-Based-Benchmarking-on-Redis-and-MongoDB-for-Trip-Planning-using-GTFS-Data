import csv
import os
import zipfile
from pymongo import MongoClient, GEOSPHERE, ASCENDING

client = MongoClient('mongodb://localhost:27017/')
db = client['gtfs_planner']

GTFS_DIR = 'gtfs_data'


def extract_gtfs(zip_path):
    os.makedirs(GTFS_DIR, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'r') as z:
        z.extractall(GTFS_DIR)
    print(f"Extracted GTFS files to '{GTFS_DIR}/'")


def read_csv(filename):
    path = os.path.join(GTFS_DIR, filename)
    if not os.path.exists(path):
        print(f"  Skipping {filename} (not found)")
        return []
    with open(path, encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def ingest_agency():
    rows = read_csv('agency.txt')
    if not rows:
        return
    db.agency.drop()
    db.agency.insert_many(rows)
    print(f"  Inserted {len(rows)} agency records.")


def ingest_stops():
    rows = read_csv('stops.txt')
    if not rows:
        return
    docs = []
    for row in rows:
        try:
            doc = {
                'stop_id':   row['stop_id'].strip(),
                'stop_name': row.get('stop_name', ''),
                'stop_desc': row.get('stop_desc', ''),
                'location': {
                    'type': 'Point',
                    'coordinates': [
                        float(row['stop_lon']),
                        float(row['stop_lat'])
                    ]
                }
            }
            docs.append(doc)
        except (ValueError, KeyError):
            continue
    db.stops.drop()
    db.stops.insert_many(docs)
    db.stops.create_index([('location', GEOSPHERE)])
    db.stops.create_index('stop_id', unique=True)
    print(f"  Inserted {len(docs)} stops.")


def ingest_routes():
    rows = read_csv('routes.txt')
    if not rows:
        return
    db.routes.drop()
    db.routes.insert_many(rows)
    db.routes.create_index('route_id', unique=True)
    print(f"  Inserted {len(rows)} routes.")


def ingest_trips():
    rows = read_csv('trips.txt')
    if not rows:
        return
    db.trips.drop()
    db.trips.insert_many(rows)
    db.trips.create_index('trip_id', unique=True)
    db.trips.create_index('route_id')
    db.trips.create_index('service_id')
    print(f"  Inserted {len(rows)} trips.")


def ingest_stop_times():
    rows = read_csv('stop_times.txt')
    if not rows:
        return
    docs = []
    for row in rows:
        docs.append({
            'trip_id':        row['trip_id'].strip(),
            'stop_id':        row['stop_id'].strip(),
            'arrival_time':   row.get('arrival_time', ''),
            'departure_time': row.get('departure_time', ''),
            'stop_sequence':  int(row.get('stop_sequence', 0))
        })
    db.stop_times.drop()
    # Insert in batches to handle large files
    batch_size = 10000
    for i in range(0, len(docs), batch_size):
        db.stop_times.insert_many(docs[i:i + batch_size])
        print(f"  Inserted stop_times batch {i // batch_size + 1} ({min(i + batch_size, len(docs))}/{len(docs)})")
    db.stop_times.create_index([('stop_id', ASCENDING), ('departure_time', ASCENDING)])
    db.stop_times.create_index('trip_id')
    print(f"  Finished inserting {len(docs)} stop_times.")


def ingest_calendar():
    rows = read_csv('calendar.txt')
    if not rows:
        return
    db.calendar.drop()
    db.calendar.insert_many(rows)
    db.calendar.create_index('service_id', unique=True)
    print(f"  Inserted {len(rows)} calendar records.")


def ingest_calendar_dates():
    rows = read_csv('calendar_dates.txt')
    if not rows:
        return
    db.calendar_dates.drop()
    db.calendar_dates.insert_many(rows)
    db.calendar_dates.create_index([('service_id', ASCENDING), ('date', ASCENDING)])
    print(f"  Inserted {len(rows)} calendar_dates records.")


def run(zip_path=None):
    if zip_path:
        print(f"Extracting {zip_path}...")
        extract_gtfs(zip_path)

    print("Ingesting GTFS data into MongoDB...")
    ingest_agency()
    ingest_stops()
    ingest_routes()
    ingest_trips()
    ingest_stop_times()
    ingest_calendar()
    ingest_calendar_dates()
    print("Ingestion complete.")


if __name__ == '__main__':
    import sys
    zip_path = sys.argv[1] if len(sys.argv) > 1 else None
    run(zip_path)
