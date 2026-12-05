import pytest
from mathx import is_even, is_odd

class TestIsEven:
    def test_zero(self):
        assert is_even(0) == True
    
    def test_one(self):
        assert is_even(1) == False
    
    def test_negative_two(self):
        assert is_even(-2) == True
    
    def test_seven(self):
        assert is_even(7) == False

class TestIsOdd:
    def test_zero(self):
        assert is_odd(0) == False
    
    def test_one(self):
        assert is_odd(1) == True
    
    def test_negative_two(self):
        assert is_odd(-2) == False
    
    def test_seven(self):
        assert is_odd(7) == True