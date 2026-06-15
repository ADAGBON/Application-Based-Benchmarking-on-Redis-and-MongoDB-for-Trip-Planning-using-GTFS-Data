from flask import Flask, request, jsonify
from db import db, setup_indexes

app = Flask(__name__)


@app.route('/')
def index():
    return jsonify({
        'message': 'GTFS Trip Planner API',
        'endpoints': {
            'GET /plan': 'Find trips connecting two stops',
            'GET /stops/nearby': 'Find stops near a location',
            'GET /stops/<stop_id>': 'Get details for a single stop',
            'GET /routes': 'List all routes'
        }
    })


@app.route('/plan', methods=['GET'])
def plan_trip():
    """
    Find trips that connect an origin stop to a destination stop.

    Query params:
      origin_stop  (required) - stop_id of the departure stop
      dest_stop    (required) - stop_id of the destination stop
      time         (optional) - earliest departure time, format HH:MM:SS (default 00:00:00)

    Example:
      GET /plan?origin_stop=1234&dest_stop=5678&time=08:30:00
    """
    origin   = request.args.get('origin_stop')
    dest     = request.args.get('dest_stop')
    dep_time = request.args.get('time', '00:00:00')

    if not origin or not dest:
        return jsonify({'error': 'origin_stop and dest_stop are required'}), 400

    # Find all trips departing from origin at or after dep_time
    origin_records = db.stop_times.find(
        {'stop_id': origin, 'departure_time': {'$gte': dep_time}},
        {'trip_id': 1, 'departure_time': 1, '_id': 0}
    ).sort('departure_time', 1)

    origin_trip_ids = [r['trip_id'] for r in origin_records]

    if not origin_trip_ids:
        return jsonify({'connections': [], 'message': 'No departures found from origin stop after the given time'})

    # Of those trips, find the ones that also stop at the destination
    connecting = db.stop_times.find(
        {'trip_id': {'$in': origin_trip_ids}, 'stop_id': dest},
        {'trip_id': 1, 'arrival_time': 1, '_id': 0}
    )

    results = []
    for rec in connecting:
        trip = db.trips.find_one({'trip_id': rec['trip_id']}, {'route_id': 1, 'trip_headsign': 1, '_id': 0})
        route = None
        if trip and trip.get('route_id'):
            route = db.routes.find_one({'route_id': trip['route_id']}, {'route_short_name': 1, 'route_long_name': 1, '_id': 0})

        results.append({
            'trip_id':         rec['trip_id'],
            'headsign':        trip.get('trip_headsign', '') if trip else '',
            'route_id':        trip.get('route_id', '') if trip else '',
            'route_name':      route.get('route_short_name', '') if route else '',
            'arrives_at_dest': rec['arrival_time']
        })

    return jsonify({'connections': results[:10], 'total_found': len(results)})


@app.route('/stops/nearby', methods=['GET'])
def nearby_stops():
    """
    Find stops within a given radius of a location.

    Query params:
      lat    (required) - latitude
      lon    (required) - longitude
      radius (optional) - search radius in metres (default 500)

    Example:
      GET /stops/nearby?lat=40.7128&lon=-74.0060&radius=300
    """
    try:
        lat    = float(request.args.get('lat'))
        lon    = float(request.args.get('lon'))
        radius = int(request.args.get('radius', 500))
    except (TypeError, ValueError):
        return jsonify({'error': 'lat and lon must be valid numbers'}), 400

    stops = db.stops.find({
        'location': {
            '$near': {
                '$geometry': {'type': 'Point', 'coordinates': [lon, lat]},
                '$maxDistance': radius
            }
        }
    }, {'stop_id': 1, 'stop_name': 1, 'location': 1, '_id': 0}).limit(20)

    results = []
    for s in stops:
        results.append({
            'stop_id':   s['stop_id'],
            'stop_name': s['stop_name'],
            'lon':       s['location']['coordinates'][0],
            'lat':       s['location']['coordinates'][1]
        })

    return jsonify({'stops': results, 'count': len(results)})


@app.route('/stops/<stop_id>', methods=['GET'])
def get_stop(stop_id):
    """
    Get details for a single stop by stop_id.

    Example:
      GET /stops/1234
    """
    stop = db.stops.find_one({'stop_id': stop_id}, {'_id': 0})
    if not stop:
        return jsonify({'error': f'Stop {stop_id} not found'}), 404
    return jsonify(stop)


@app.route('/routes', methods=['GET'])
def list_routes():
    """
    List all routes in the database.

    Example:
      GET /routes
    """
    routes = db.routes.find({}, {'_id': 0}).limit(100)
    return jsonify({'routes': list(routes)})


if __name__ == '__main__':
    setup_indexes()
    app.run(debug=True)
