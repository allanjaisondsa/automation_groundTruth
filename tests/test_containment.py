from containment_checker import is_point_inside_polygon

def test_point_inside_square():
    # Define a simple 10x10 square polygon
    square = [(0, 0), (10, 0), (10, 10), (0, 10)]
    
    # Test point strictly inside
    assert is_point_inside_polygon(square, 5, 5) is True
    
    # Test point strictly outside
    assert is_point_inside_polygon(square, 12, 5) is False
    assert is_point_inside_polygon(square, -1, 5) is False
    assert is_point_inside_polygon(square, 5, 12) is False

def test_point_inside_triangle():
    # Define a simple triangle
    triangle = [(0, 0), (5, 5), (5, 0)]
    
    # Inside triangle
    assert is_point_inside_polygon(triangle, 4, 1) is True
    
    # Outside triangle
    assert is_point_inside_polygon(triangle, 6, 1) is False
