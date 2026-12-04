import geohash2 as geohash
import math

# Function to check if a point is within the circle
def in_circle_check(latitude, longitude, centre_lat, centre_lon, radius):
    x_diff = longitude - centre_lon
    y_diff = latitude - centre_lat
    return (x_diff ** 2 + y_diff ** 2) <= radius ** 2

# Convert geohash grid (step sizes) to lat, lon
def convert_to_latlon(y, x, latitude, longitude):
    pi = 3.14
    r_earth = 6061000 

    lat_diff = (y / r_earth) * (180 / pi)
    lon_diff = (x / r_earth) * (180 / pi) / math.cos(latitude * pi / 180)

    final_lat = latitude + lat_diff
    final_lon = longitude + lon_diff

    return final_lat, final_lon

# Get centroid of a given grid
def get_centroid(latitude, longitude, height, width):
    y_cen = latitude + (height / 2)
    x_cen = longitude + (width / 2)
    return x_cen, y_cen

# Create geohashes for proximity search
def create_geohashes(latitude, longitude, radius, precision=9, minlevel=1, maxlevel=12, georaptor_flag=False, approx_hash_count=False):
    grid_width = [5009400.0, 1252300.0, 156500.0, 39100.0, 4900.0, 1200.0, 152.9, 38.2, 4.8, 1.2, 0.149, 0.0370]
    grid_height = [4992600.0, 624100.0, 156000.0, 19500.0, 4900.0, 609.4, 152.4, 19.0, 4.8, 0.595, 0.149, 0.0199]

    # Step size based on precision
    height = grid_height[precision - 1] / 2
    width = grid_width[precision - 1] / 2

    # Number of steps required in each direction
    lat_moves = int(math.ceil(radius / height))
    lon_moves = int(math.ceil(radius / width))

    # Initializing list to store geohashes
    points = []

    # Loop through the grid and find the geohashes
    for i in range(lat_moves):
        temp_lat = latitude + height * i
        for j in range(lon_moves):
            temp_lon = longitude + width * j

            # Check if this point lies within the circle
            if in_circle_check(temp_lat, temp_lon, latitude, longitude, radius):
                # Get the centroid for this point
                centroid = get_centroid(temp_lat, temp_lon, height, width)
                
                # Convert to lat/lon and get geohashes for all corners of the cell
                points.append(geohash.encode(*convert_to_latlon(centroid[1], centroid[0], latitude, longitude), precision))
                points.append(geohash.encode(*convert_to_latlon(-centroid[1], centroid[0], latitude, longitude), precision))
                points.append(geohash.encode(*convert_to_latlon(centroid[1], -centroid[0], latitude, longitude), precision))
                points.append(geohash.encode(*convert_to_latlon(-centroid[1], -centroid[0], latitude, longitude), precision))

    # If Georaptor compression flag is true, implement it (could be a placeholder for now)
    if georaptor_flag:
        # Implement georaptor compression (this part can use an existing compression library)
        # For now, just return the raw geohashes
        return points  # Placeholder for georaptor compression
    else:
        return points

# Proximity function for getting geohashes within radius
def geoproximity(lat, lon, radius, precision):
    geohashes = create_geohashes(lat, lon, radius, precision, georaptor_flag=True)
    return geohashes