import pytest
import sys
import os

try:
    from nav_msgs.msg import OccupancyGrid, MapMetaData
except ImportError:
    class Position:
        def __init__(self):
            self.x = 0.0
            self.y = 0.0
    class Origin:
        def __init__(self):
            self.position = Position()
    class MapMetaData:
        def __init__(self):
            self.width = 0
            self.height = 0
            self.resolution = 0.1
            self.origin = Origin()
    class OccupancyGrid:
        def __init__(self):
            self.info = MapMetaData()
            self.data = []

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../livar_bot')))

def test_frontier_detection():
    grid = OccupancyGrid()
    grid.info.width = 5
    grid.info.height = 5
    grid.info.resolution = 0.1
    grid.info.origin.position.x = 0.0
    grid.info.origin.position.y = 0.0
    
    grid.data = [
        -1, -1, -1, -1, -1,
        -1,  0,  0,  0, -1,
        -1,  0,  0,  0, -1,
        -1,  0,  0,  0, -1,
        -1, -1, -1, -1, -1
    ]
    
    from explorer_node import find_frontiers, cluster_frontiers
    
    frontiers = find_frontiers(grid)
    assert len(frontiers) == 9
    
    clusters = cluster_frontiers(frontiers, min_size=2)
    assert len(clusters) == 1
    assert len(clusters[0]) == 9

def test_centroid_calculation():
    cluster = [(1, 1), (1, 2), (2, 1), (2, 2)]
    from explorer_node import calculate_centroid
    cx, cy = calculate_centroid(cluster)
    assert cx == 1.5
    assert cy == 1.5
