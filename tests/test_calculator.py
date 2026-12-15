import unittest
from athena.calculator import calculate,explicit_expression
from athena import commands

class CalculatorTests(unittest.TestCase):
    def test_values(self):
        for expr,value in [("math.sqrt(16)",4),("(12+3)*4",60),("2^3",8),("3×4",12),("20/5",4)]:
            self.assertEqual(calculate(expr)["result"],value)
    def test_rejects_code_and_large_powers(self):
        for expr in ("__import__('os')","[x for x in range(100)]","(1).__class__","2**1000000","1/0"):
            with self.assertRaises(ValueError):calculate(expr)
    def test_direct_route(self):
        self.assertEqual(commands.match("calculate sqrt(16)"),[("calculate",{"expression":"sqrt(16)"})])
        self.assertIsNone(explicit_expression("explain 2+2"))
        self.assertIsNone(explicit_expression("open 2 games"))
